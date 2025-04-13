import os
import scrapy
from scrapy.crawler import CrawlerRunner
import pandas as pd
from scrapy import signals
from scrapy.signalmanager import dispatcher
import logging
import json
from twisted.internet import defer, reactor


BASE_URL: str = "https://www.procyclingstats.com/{args}"
TEAM_INFO_BASE_URL: str = BASE_URL.format(args="{team_link}")
RIDER_INFO_BASE_URL: str = BASE_URL.format(args="{rider_link}")
TEAMS_BY_YEAR_URL: str = BASE_URL.format(args="teams.php?year={year}")

def write_object(name: str, obj: any):
    with open(f'{name}.json', 'w') as f:
        json.dump(obj, f)


@defer.inlineCallbacks
def scrap_team_list_by_year(year: int, log_level='ERROR'):
    results = []

    logging.getLogger('scrapy').setLevel(getattr(logging, log_level))

    def collect_items(item, response, spider):
        if isinstance(item, dict):
            results.append(item)

    class AllTeamsSpider(scrapy.Spider):
        name = 'teams_spider'

        def __init__(self, start_url, *args, **kwargs):
            super(AllTeamsSpider, self).__init__(*args, **kwargs)
            self.start_urls = [start_url]

        def parse(self, response):
            all_categories_and_teams = response.xpath("//ul[contains(@class, 'list') and contains(@class, 'fs14') and "
                                                      "contains(@class, 'columns2') and contains(@class, 'mob_columns1')]")
            self.logger.info(f"Found {len(all_categories_and_teams)} categories")

            for uci_category in all_categories_and_teams:
                for team_element in uci_category.xpath(".//a"):
                    team = dict()
                    team['link'] = team_element.xpath('./@href').get()
                    team['name'] = ' '.join(team_element.css('*::text').getall()).strip()
                    results.append(team)
                    yield team

    runner = CrawlerRunner({
        'USER_AGENT': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'LOG_LEVEL': log_level,
    })

    dispatcher.connect(collect_items, signal=signals.item_scraped)
    yield runner.crawl(AllTeamsSpider, start_url=TEAMS_BY_YEAR_URL.format(year=year))
    return results


@defer.inlineCallbacks
def scrap_team_info(team_info: dict, log_level='ERROR'):
    result = {}

    logging.getLogger('scrapy').setLevel(getattr(logging, log_level))

    def collect_items(item, response, spider):
        if isinstance(item, dict):
            result.update(item)

    class TeamInfoSpider(scrapy.Spider):
        name = 'team_info_spider'

        def __init__(self, start_url, *args, **kwargs):
            super(TeamInfoSpider, self).__init__(*args, **kwargs)
            self.start_urls = [start_url]

        def parse(self, response):
            hydrated_team_info = dict() | team_info
            hydrated_team_info['riders'] = []
            team_img = response.xpath("//div[contains(@class, 'mt20') and .//ul[contains(@class, 'infolist')]]")
            hydrated_team_info['img'] = team_img.xpath('//img/@src').get()

            rider_links = response.xpath("//div[contains(@class, 'ridersTab') and @data-code='name']").xpath(".//a")
            for rider_link in rider_links:
                rider = dict()
                rider['link'] = rider_link.xpath("./@href").get()
                rider['preferred_name'] = ' '.join(rider_link.css('*::text').getall()).strip()
                hydrated_team_info['riders'].append(rider)

            yield hydrated_team_info

    runner = CrawlerRunner({
        'USER_AGENT': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'LOG_LEVEL': log_level,
    })

    dispatcher.connect(collect_items, signal=signals.item_scraped)
    yield runner.crawl(TeamInfoSpider, start_url=TEAM_INFO_BASE_URL.format(team_link=team_info['link']))
    return result


@defer.inlineCallbacks
def scrap_rider_info(rider_info: dict, log_level='ERROR'):
    result = {}

    logging.getLogger('scrapy').setLevel(getattr(logging, log_level))

    def collect_items(item, response, spider):
        if isinstance(item, dict):
            result.update(item)

    class RiderInfoSpider(scrapy.Spider):
        name = 'rider_info_spider'

        def __init__(self, start_url, *args, **kwargs):
            super(RiderInfoSpider, self).__init__(*args, **kwargs)
            self.start_urls = [start_url]

        def parse(self, response):
            hydrated_rider_info = dict() | rider_info
            # rider['img'] = driver.find_element(By.XPATH, "//div[contains(@class, 'rdr-img-cont')]") \
            #            .find_element(By.XPATH, ".//img").get_attribute('src')
            try:
                hydrated_rider_info['img'] = response.xpath("//div[contains(@class, 'rdr-img-cont')]/a/img/@src").get()
            except Exception as e:
                self.logger.error(f"Error while scraping rider ({rider_info['link']}) image: {e}")
                hydrated_rider_info['img'] = None        
            try:
                rider_country = response.xpath("//div[contains(@class, 'rdr-info-cont')]/a[contains(@class, 'black')]")
                hydrated_rider_info['country'] = ' '.join(rider_country.css('*::text').getall()).strip()
            except Exception as e:
                self.logger.error(f"Error while scraping rider ({rider_info['link']}) country: {e}")
            yield hydrated_rider_info

    runner = CrawlerRunner({
        'USER_AGENT': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'LOG_LEVEL': log_level,
    })

    dispatcher.connect(collect_items, signal=signals.item_scraped)
    yield runner.crawl(RiderInfoSpider, start_url=RIDER_INFO_BASE_URL.format(rider_link=rider_info['link']))
    return result


@defer.inlineCallbacks
def scrap_teams_by_year(year: int):
    team_list = yield scrap_team_list_by_year(year)
    teams_final = []
    for team in team_list:
        team_info = yield scrap_team_info(team)
        riders_info = []
        for rider in team_info['riders']:
            rider_info = yield scrap_rider_info(rider)
            riders_info.append(rider_info)
        team_info['riders'] = riders_info
        teams_final.append(team_info)
    return teams_final


if __name__ == "__main__":
    year = 2025
    runner = CrawlerRunner()

    @defer.inlineCallbacks
    def main():
        try:
            scraped_teams = yield scrap_teams_by_year(year)
            print(json.dumps(scraped_teams, indent=4))
            with open(f'teams/teams_{year}.json', 'w') as f:
                json.dump(scraped_teams, f)
        except Exception as e:
            logging.error(f"Error during scraping: {e}")
        finally:
            reactor.stop()

    main()
    reactor.run()
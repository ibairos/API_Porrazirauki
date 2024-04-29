import json
import os
from pyvirtualdisplay import Display
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException

from selenium import webdriver

BASE_URL: str = "https://www.procyclingstats.com/teams.php?{args}"
TEAMS_BY_YEAR_URL: str = BASE_URL.format(args="year={year}")

def write_object(name: str, obj: any):
    with open(f'{name}.json', 'w') as f:
        json.dump(obj, f)

def scrap_teams_by_year(year: int) -> list:
    driver: webdriver = init_driver()

    url = TEAMS_BY_YEAR_URL.format(year=year)
    driver.get(url)

    elements = driver.find_elements(By.XPATH, "//ul[contains(@class, 'list') and contains(@class, 'fs14') and "
                                              "contains(@class, 'columns2') and contains(@class, 'mob_columns1')]")

    if (os.path.exists('teams_all.json')):
        with open('teams_all.json', 'r') as json_file:
            teams = json.load(json_file)
    else:
        # Get the teams from each category
        teams = list()
        for uci_category in elements:
            for team_element in uci_category.find_elements(By.XPATH, ".//a"):
                team = dict()
                team['link'] = team_element.get_attribute('href')
                team['name'] = team_element.get_attribute('innerHTML')
                team['riders'] = list()
                teams.append(team)

        # Get the img and the riders from each team
        for team in teams:
            print(f'Scraping {team["name"]}:{team["link"]} info')
            driver.get(team['link'])
            team_img_candidates = driver.find_elements(By.XPATH, "//ul[contains(@class, 'infolist')]")
            if len(team_img_candidates) == 1:
                team['img'] = team_img_candidates[0].find_element(By.XPATH, ".//img").get_attribute('src')
            else:
                for infolist_element in team_img_candidates:
                    if 'Shirt:' in infolist_element.text:
                        team['img'] = infolist_element.find_element(By.XPATH, ".//img").get_attribute('src')

            rider_links = driver.find_element(By.XPATH, "//div[contains(@class, 'ridersTab') and @data-code='name']") \
                .find_elements(By.XPATH, ".//a")
            for rider_link in rider_links:
                rider = dict()
                rider['link'] = rider_link.get_attribute('href')
                rider['preferred_name'] = rider_link.get_attribute('innerHTML')
                team['riders'].append(rider)
        write_object("teams_all", teams)

    # Get the information of each rider
    for team in teams:
        if (os.path.exists(f'{team["name"]}.json')):
            print(f'Reading {team["name"]} rider info from memory')
            with open(f'{team["name"]}.json', 'r') as json_file:
                team_info = json.load(json_file)
                team['riders'] = team_info['riders']
        else:
            print(f'Scraping {team["name"]} rider info')
            for rider in team['riders']:
                print(f'-> Scraping {rider["link"]}')
                driver.get(rider['link'])
                try:
                    rider['img'] = driver.find_element(By.XPATH, "//div[contains(@class, 'rdr-img-cont')]") \
                        .find_element(By.XPATH, ".//img").get_attribute('src')
                except NoSuchElementException:
                    print("Could not find img for '" + rider["preferred_name"] + "' in '" + rider["link"] + "'")
                try:
                    rider['country'] = driver.find_element(By.XPATH, "//div[contains(@class, 'rdr-info-cont')]") \
                    .find_element(By.XPATH, ".//a[contains(@class, 'black')]").get_attribute('innerHTML')
                except NoSuchElementException:
                    print("Could not find country for '" + rider["preferred_name"] + "' in '" + rider["link"] + "'")
            write_object(team['name'], team)

    # Close the driver
    driver.close()

    return teams

def init_driver() -> webdriver:
    if 'MAC' not in os.environ:
        print("Initializing display")
        display = Display(visible=False, size=(1200, 1200))
        display.start()
        print("Display initialized")

    # Create a new Chrome session
    chrome_options = webdriver.ChromeOptions()
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--headless')
    chrome_options.add_argument('--disable-dev-shm-usage')
    prefs = {"profile.managed_default_content_settings.images": 2}
    chrome_options.add_experimental_option("prefs", prefs)
    service = webdriver.ChromeService(executable_path="/usr/bin/chromedriver")
    print("Initializing Chromedriver")
    driver = webdriver.Chrome(options=chrome_options, service=service)
    driver.implicitly_wait(30)
    driver.maximize_window()
    print("Chromedriver initialized")

    return driver

def fetch_and_write_teams():
    year = 2024
    scraped_teams = scrap_teams_by_year(year)
    with open(f'teams_{year}.json', 'w') as f:
        json.dump(scraped_teams, f)

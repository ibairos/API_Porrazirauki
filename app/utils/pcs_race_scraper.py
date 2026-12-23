import scrapy
from scrapy import signals
from scrapy.signalmanager import dispatcher
from scrapy.crawler import CrawlerRunner
from crochet import setup, wait_for

from app.utils.logger import Logger


BASE_URL = 'https://www.procyclingstats.com/race/'
logger = Logger(__name__)

def scrape_race_result(url: str, mandatoryField='Rider', isTTT=False):
    # Start crochet's reactor thread on first use rather than at import, so
    # importing this module (tests, the gunicorn master) starts no threads.
    # setup() is idempotent and thread-safe.
    setup()
    results = []

    # Connect to the item_scraped signal to collect results
    def collect_items(item, response, spider):
        # Make sure we're only adding dictionaries to our results
        if isinstance(item, dict) and item.get(mandatoryField) is not None:
            results.append(item)
    
    class ResultsTableSpider(scrapy.Spider):
        name = 'results_table_spider'
        
        def __init__(self, start_url, *args, **kwargs):
            super(ResultsTableSpider, self).__init__(*args, **kwargs)
            self.start_urls = [start_url]
        
        def parse(self, response):
            # Find all divs that contain tables (at any level)
            table_query = '//div[(contains(@class, "resTab") and .//table)]'
            all_divs_with_tables = response.xpath(table_query)
            logger.info(f"Found {len(all_divs_with_tables)} divs containing tables with query: {table_query}")
            
            # Filter to keep only the visible ones
            truly_visible_divs = []
            for div in all_divs_with_tables:
                # Check if this div is hidden with display:none
                is_hidden = (
                    (div.xpath('@style').get('') and 'display:none' in div.xpath('@style').get('')) or
                    'hide' in div.xpath('@class').get('')
                )

                # Check if any parent div has display:none
                has_hidden_parent = div.xpath('ancestor::div[contains(@style, "display:none")]')
                
                if not is_hidden and not has_hidden_parent:
                    truly_visible_divs.append(div)
            
            logger.info(f"Found {len(truly_visible_divs)} visible divs with tables")
            
            table_counter = 0
            for div_index, div in enumerate(truly_visible_divs):
                # Find all tables within this div at any level
                tables = div.xpath('.//table')
                
                for table_index, table in enumerate(tables):
                    table_data = []
                    
                    # Extract headers
                    headers = []
                    for th in table.css('th'):
                        header_text = ' '.join(th.css('*::text').getall()).strip()
                        headers.append(header_text if header_text else f"Column_{len(headers)}")
                    
                    # If no headers found, try first row or create dummy headers
                    if not headers and table.css('tr'):
                        first_row = table.css('tr')[0]
                        cell_count = len(first_row.css('td'))
                        headers = [f"Column_{i}" for i in range(cell_count)] if cell_count else []
                    
                    # Extract rows
                    for row in table.css('tr'):
                        cells = row.css('td')
                        if not cells:  # Skip header rows
                            continue
                        
                        row_data = {}
                        for i, cell in enumerate(cells):
                            # Use header if available, otherwise use column index
                            header = headers[i] if i < len(headers) else f"Column_{i}"
                            # Extract text content
                            # Get all text nodes in the cell
                            all_texts = cell.css('*::text').getall()
                            # Get all text nodes inside elements with class "showIfMobile" or "hide"
                            show_if_mobile_texts = cell.xpath('.//*[contains(@class, "showIfMobile")]/text()').getall()
                            hide_class_texts = cell.xpath('.//*[contains(@class, "hide")]/text()').getall()
                            # Get all elements with class "uppercase" and their text
                            uppercase_texts = []
                            for el in cell.xpath('.//*[contains(@class, "uppercase")]'):
                                uppercase_texts.extend([t.upper() for t in el.xpath('.//text()').getall()])
                            # Compose the cell text, making "uppercase" class text uppercase
                            cell_text_parts = []
                            for t in all_texts:
                                if t in show_if_mobile_texts or t in hide_class_texts:
                                    continue
                                if any(t.lower() == ut.lower() for ut in [u.lower() for u in uppercase_texts]):
                                    cell_text_parts.append(t.upper())
                                else:
                                    cell_text_parts.append(t)
                            cell_text = ' '.join(cell_text_parts).strip().split('    ')[0].replace('  ', ' ')
                            row_data[header] = cell_text
                            # Extract link (if present) in the cell
                            link = cell.xpath('.//a/@href').get()
                            if link:
                                row_data[f"{header}_link"] = link
                        
                        if row_data:  # Only add non-empty rows
                            row_data['table_id'] = f"table_{table_counter}"
                            table_data.append(row_data)
                    
                    if table_data:
                        logger.info(f"Extracted data from table {table_counter} with {len(table_data)} rows")
                        table_counter += 1
                        # Yield each row as a separate item
                        for row in table_data:
                            if row.get("Rnk") != "":
                                yield row 
    
    class TTTTableSpider(scrapy.Spider):
        name = 'ttt_table_spider'
        
        def __init__(self, start_url, *args, **kwargs):
            super(TTTTableSpider, self).__init__(*args, **kwargs)
            self.start_urls = [start_url]
        
        def parse(self, response):
            # Find all divs that contain the ttt results
            table_query = '//div[(contains(@class, "resTab") and .//ul[contains(@class, "ttt-results")])]'
            all_divs_with_results = response.xpath(table_query)
            logger.info(f"Found {len(all_divs_with_results)} divs containing ttt results")
            
            for div_index, div in enumerate(all_divs_with_results):
                # Find all tables within this div at any level
                team_results = div.xpath('.//ul[contains(@class, "ttt-results")]/li')
                
                for result_index, team_result in enumerate(team_results):
                    if "hideIfMobile" in team_result.xpath('@class').get(''):
                        continue
                    # Extract team position, name, and link
                    team_pos = team_result.xpath('.//div[contains(@class, "w10")]/text()').get('').strip()
                    team_link = team_result.xpath('.//div[contains(@class, "w90")]/a/@href').get('')

                    # Find the table with riders
                    table = team_result.xpath('.//table')

                    for row in table.xpath('.//tr'):
                        cells = row.xpath('./td')
                        if not cells:
                            continue
                        rider_cell = cells[0]
                        # Get all text nodes inside <span class="uppercase"> and make them uppercase
                        rider_name_parts = rider_cell.xpath('.//a/span[@class="uppercase"]/text()').getall()
                        rider_name_upper = ' '.join([part.upper() for part in rider_name_parts]).strip()
                        # Get the rest of the rider name (outside <span class="uppercase">)
                        rider_firstname = rider_cell.xpath('.//a/text()').get('').strip()
                        rider_fullname = f"{rider_name_upper} {rider_firstname}".strip()
                        rider_link = rider_cell.xpath('.//a/@href').get('')
                        rider_team = rider_cell.xpath('.//div[contains(@class, "showIfMobile")]/text()').get('')

                        row_data = {
                            'Team': rider_team,
                            'Team_link': team_link,
                            'Rider': rider_fullname,
                            'Rider_link': rider_link,
                            'Rnk': team_pos,
                        }
                        logger.info(f"Yielding row_data: {row_data}") 
                        yield row_data
    
    @wait_for(180)  # Wait up to 180 seconds for the crawl to finish
    def _crawl():
        runner = CrawlerRunner({
            'USER_AGENT': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'LOG_LEVEL': 'ERROR',
            'DOWNLOAD_DELAY': 1,  # Add delay between requests
            # Use the reactor that crochet started. Since 2.13 Scrapy asks for
            # an asyncio one by default and refuses to run on any other.
            'TWISTED_REACTOR': None,
        })
        
        dispatcher.connect(collect_items, signal=signals.item_scraped)

        full_url = BASE_URL + url.lstrip('/')  # Ensure proper URL formatting
        logger.info(f"Crawling URL: {full_url} with isTTT={isTTT}")  # Debug print
        
        return runner.crawl(TTTTableSpider if isTTT else ResultsTableSpider, start_url=full_url)

    # Just call _crawl() directly - crochet handles the reactor
    _crawl()

    logger.info(f"Final results count: {len(results)}")

    return results
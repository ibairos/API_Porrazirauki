import scrapy
from scrapy.crawler import CrawlerProcess
import pandas as pd
from scrapy import signals
from scrapy.signalmanager import dispatcher
import logging
import json

from app.utils.logger import Logger

BASE_URL = 'https://www.procyclingstats.com/'
logger = Logger(__name__)

def scrape_race_result(url, log_level='ERROR'):
    results = []
    
    # Configure logging
    logging.getLogger('scrapy').setLevel(getattr(logging, log_level))
    
    # Connect to the item_scraped signal to collect results
    def collect_items(item, response, spider):
        # Make sure we're only adding dictionaries to our results
        if isinstance(item, dict):
            results.append(item)
    
    class VisibleTableSpider(scrapy.Spider):
        name = 'visible_table_spider'
        
        def __init__(self, start_url, *args, **kwargs):
            super(VisibleTableSpider, self).__init__(*args, **kwargs)
            self.start_urls = [start_url]
        
        def parse(self, response):
            # Find all divs that contain tables (at any level)
            all_divs_with_tables = response.xpath('//div[contains(@class, "result-cont") and .//table]')
            self.logger.info(f"Found {len(all_divs_with_tables)} divs containing tables")
            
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
            
            self.logger.info(f"Found {len(truly_visible_divs)} visible divs with tables")
            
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
                            # Extract text content, excluding elements with the 'showIfMobile' class
                            #cell_text = ' '.join(
                            #    cell.xpath('.//*[not(contains(@class, "showIfMobile"))]/text()').getall()
                            #).strip()
                            cell_text = ' '.join(cell.css('*::text').getall()).strip().split('    ')[0]
                            row_data[header] = cell_text
                            # Extract link (if present) in the cell
                            link = cell.xpath('.//a/@href').get()
                            if link:
                                row_data[f"{header}_link"] = link
                        
                        if row_data:  # Only add non-empty rows
                            row_data['table_id'] = f"table_{table_counter}"
                            table_data.append(row_data)
                    
                    if table_data:
                        self.logger.info(f"Extracted data from table {table_counter} with {len(table_data)} rows")
                        table_counter += 1
                        # Yield each row as a separate item
                        for row in table_data:
                            yield row
    
    # Set up the crawler process
    process = CrawlerProcess({
        'USER_AGENT': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'LOG_LEVEL': log_level,
    })
    
    # Connect the signal using the dispatcher
    dispatcher.connect(collect_items, signal=signals.item_scraped)
    
    # Start the crawling process
    process.crawl(VisibleTableSpider, start_url=BASE_URL+url)
    process.start()
    
    # Convert results to JSON
    json_output = json.dumps(results, indent=4)
    return json_output

# Example usage
if __name__ == "__main__":
    # You can call this function with any URL
    url = "https://www.procyclingstats.com/race/tour-de-france/2024/stage-21"
    json_tables = scrape_race_result(url, log_level='INFO')
    
    # Print the JSON output
    logger.info(json_tables)
from pyvirtualdisplay import Display
from selenium import webdriver

from .logger import Logger


def get_points_scraper(logger: Logger, url: str, prev_index: int) -> list:
    logger.info("URL: %s, Prev. index: %s" % (url, prev_index))
    new_url = url.replace("{{index}}", str(prev_index + 1))

    # Create a display
    display = Display(visible=0, size=(1200, 1200))
    display.start()

    # Create a new Firefox session
    chrome_options = webdriver.ChromeOptions()
    chrome_options.add_argument('--no-sandbox')
    chrome_options.add_argument('--headless')
    chrome_options.add_argument('--disable-dev-shm-usage')
    prefs = {"profile.managed_default_content_settings.images": 2}
    chrome_options.add_experimental_option("prefs", prefs)
    driver = webdriver.Chrome(chrome_options=chrome_options)
    driver.implicitly_wait(30)
    driver.maximize_window()

    logger.info("Chrome driver started")

    # Navigate to the application home page
    driver.get(new_url)

    table = driver.find_element_by_class_name("table-sm")

    html_code = table.get_attribute('innerHTML')

    driver.close()

    riders_and_points = [{"name": name_split[1].strip() + " " + name_split[0].strip(), "points": points}
                         for (name_split, points) in
                         [(item.split("</label>")[0].split(", "), int(item.split("<samp>")[1].split("</samp>")[0]))
                          for item in [row.split('class="m-0">')[1]
                                       for row in str(html_code).split("<tr")[1:]]]]

    logger.info("Closed driver...")

    return riders_and_points

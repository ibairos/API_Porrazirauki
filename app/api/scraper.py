from pyvirtualdisplay import Display
from selenium import webdriver

from app.logger import Logger


class Scraper(object):
    def __init__(self):
        self.__logger = Logger()
        self.__logger.info("Initialized scraper")

    def get_points(self, url: str, prev_index: int) -> list:
        self.__logger.info("URL: %s, Prev. index: %s" % (url, prev_index))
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

        self.__logger.info("Chrome driver started")

        # Navigate to the application home page
        driver.get(new_url)

        table = driver.find_element_by_class_name("table-sm")

        # self.__logger.info("{}".format(table.get_attribute('innerHTML')))

        riders_and_points = list()

        for child in table.find_elements_by_xpath(".//tr"):
            item = dict()
            surname_name = child.find_element_by_class_name("m-0").text.split(",")
            item['name'] = surname_name[1].strip() + " " + surname_name[0].strip()
            item['points'] = int(child.find_element_by_class_name("text-nowrap").find_element_by_xpath(".//samp").text)
            riders_and_points.append(item)
            self.__logger.debug("{}".format(item))

        driver.close()

        self.__logger.info("Closed driver...")

        return riders_and_points

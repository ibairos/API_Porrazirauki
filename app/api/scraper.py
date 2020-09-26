import json

from pyvirtualdisplay import Display
from selenium import webdriver

from app.logger import Logger


class Scraper(object):
    def __init__(self):
        self.__logger = Logger()
        self.__logger.info("Initialized scraper")

    def get_points(self, url: str, prev_index: int) -> list:
        self.__logger.info("URL: %s" % url)
        self.__logger.info("Prev. index: %s" % prev_index)
        new_url = url.replace("{{index}}", str(prev_index + 1))

        # Create a display
        display = Display(visible=0, size=(1200, 1200))
        display.start()

        # Create a new Firefox session
        chrome_options = webdriver.ChromeOptions()
        prefs = {"profile.managed_default_content_settings.images": 2}
        chrome_options.add_experimental_option("prefs", prefs)
        driver = webdriver.Chrome(chrome_options=chrome_options)
        # driver = webdriver.Chrome()
        driver.implicitly_wait(30)
        driver.maximize_window()

        # Navigate to the application home page
        driver.get(new_url)

        table = driver.find_element_by_class_name("table-sm")

        riders_and_points = list()

        for child in table.find_elements_by_xpath(".//tr"):
            item = dict()
            surname_name = child.find_element_by_class_name("m-0").text.split(",")
            item['name'] = surname_name[1].strip() + " " + surname_name[0].strip()
            item['points'] = int(child.find_element_by_class_name("text-nowrap").find_element_by_xpath(".//samp").text)
            riders_and_points.append(item)
            print(json.dumps(item))

        driver.close()

        self.__logger.info("Closed driver...")

        return riders_and_points

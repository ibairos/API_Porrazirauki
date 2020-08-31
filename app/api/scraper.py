import json

from pyvirtualdisplay import Display
from selenium import webdriver

from app.logger import Logger


class Scraper(object):
    def __init__(self):
        self.__logger = Logger()
        self.__logger.info("Initialized scraper")

    def get_points(self, competition, last_index, year):
        self.__logger.info("Competition: " + competition + ", Last index: " + str(last_index) + ", Year: " + str(year))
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
        driver.get("http://www.tropela.eus/eu/" + str(year))

        elements = driver.find_elements_by_class_name('mb-0')

        # xpath = str("//*[contains(text(), '%s')]" % competition)
        # elements = class_elements.find_elements_by_xpath(xpath)

        competition_link = None
        for element in elements:
            if element.text == competition:
                competition_link = element
                break

        if competition_link is None:
            self.__logger.error("No " + competition + " link")
            return None

        previous_title = driver.title
        competition_link.click()

        if driver.title == previous_title:
            self.__logger.error("No page navigation occurred")
            return None

        points_link = driver.find_element_by_link_text("Txirrindularien puntuak")
        if points_link is None:
            self.__logger.error("No points' link")

        points_link.click()
        driver.find_element_by_xpath("//*[contains(text(), 'Etapakoa')]").click()

        table = driver.find_element_by_class_name("table-sm")

        riders_and_points = list()

        for child in table.find_elements_by_xpath(".//tr"):
            item = dict()
            surname_name = child.find_element_by_class_name("m-0").text.split(",")
            item['name'] = surname_name[1].strip() + " " + surname_name[0].strip()
            item['points'] = int(child.find_element_by_class_name("text-nowrap").find_element_by_xpath(".//samp").text)
            riders_and_points.append(item)
            print(json.dumps(item))

        index = int(str(driver.current_url).split("txirrindularien-puntuak/")[1].split("/0/")[0])
        driver.close()

        self.__logger.info("Closed driver...")

        if index == last_index + 1 or last_index == 0:
            return index, riders_and_points
        else:
            self.__logger.error("Wrong index. OLD: " + str(last_index) + ", NEW: " + str(index))
            return None

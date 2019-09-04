import logging
import sys
from contextlib import redirect_stdout


class Logger(object):

    def __init__(self):
        logging.basicConfig(filename='PZ.log',
                            filemode='a',
                            format='%(asctime)s - %(levelname)s - %(message)s',
                            level=logging.DEBUG)
        # create logger
        self.__logger = logging.getLogger('PorraZirauki')
        self.__logger.setLevel(logging.DEBUG)

        # create console handler and add to logger (STDOUT)
        ch1 = logging.StreamHandler(sys.stdout)
        ch1.setLevel(logging.DEBUG)
        ch1.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        self.__logger.addHandler(ch1)

        # create console handler and add to logger (STDERR)
        ch2 = logging.StreamHandler(sys.stderr)
        ch2.setLevel(logging.ERROR)
        ch2.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        self.__logger.addHandler(ch2)

        self.__logger.info("**** STARTED EXECUTION ****\n")

    def info(self, msg, *args, **kwargs):
        self.__logger.info(msg, *args, **kwargs)

    def debug(self, msg, *args, **kwargs):
        self.__logger.debug(msg, *args, **kwargs)

    def warning(self, msg, *args, **kwargs):
        self.__logger.warning(msg, *args, **kwargs)

    def error(self, msg, *args, **kwargs):
        self.__logger.error(msg, *args, **kwargs)

    def critical(self, msg, *args, **kwargs):
        self.__logger.critical(msg, *args, **kwargs)

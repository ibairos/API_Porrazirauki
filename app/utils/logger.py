import logging
import sys
from flask import g, has_request_context

class RequestIDFilter(logging.Filter):
    def filter(self, record):
        if has_request_context():
            record.request_id = g.request_id
        else:
            record.request_id = 'no-request-id'
        return True

class Logger:
    def __init__(self, name=__name__):
        self._logger = logging.getLogger(name)
        self._logger.setLevel(logging.INFO) # Set default level

        # Prevent duplicate handlers if the class is instantiated multiple times
        if not self._logger.handlers:
            formatter = logging.Formatter(
                '[%(asctime)s] [%(levelname)s] [%(request_id)s] %(message)s'
            )
            # Console Handler (which Gunicorn and Supervisor will capture)
            # You can direct this to sys.stderr if you want app logs in pz.err.log
            # For most application logs, sys.stdout (and thus pz.log) is common.
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setFormatter(formatter)
            console_handler.addFilter(RequestIDFilter())
            self._logger.addHandler(console_handler)

    def info(self, message, *args, **kwargs):
        self._logger.info(message, *args, **kwargs)

    def warning(self, message, *args, **kwargs):
        self._logger.warning(message, *args, **kwargs)

    def error(self, message, *args, exc_info=False, **kwargs):
        self._logger.error(message, *args, exc_info=exc_info, **kwargs)

    def exception(self, message, *args, **kwargs):
        self._logger.exception(message, *args, **kwargs)

    def debug(self, message, *args, **kwargs):
        self._logger.debug(message, *args, **kwargs)

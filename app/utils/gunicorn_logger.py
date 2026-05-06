import logging
from gunicorn.glogging import Logger as GunicornLogger
from flask import g, has_request_context

class RequestIDFilter(logging.Filter):
    def filter(self, record):
        if has_request_context():
            record.request_id = g.request_id
        else:
            record.request_id = 'no-request'
        return True

class CustomGunicornLogger(GunicornLogger):
    def __init__(self, cfg):
        super().__init__(cfg)
        self.access_log.addFilter(RequestIDFilter())
        self.error_log.addFilter(RequestIDFilter())
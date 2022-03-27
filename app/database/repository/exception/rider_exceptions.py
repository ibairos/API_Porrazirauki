import json

from flask import Response, make_response


class RiderNotFoundException(Exception):
    def __init__(self):
        self.status_code = 428

    def to_api_output(self) -> Response:
        return make_response(json.dumps({
            "description": "Rider not found"
        }), self.status_code)

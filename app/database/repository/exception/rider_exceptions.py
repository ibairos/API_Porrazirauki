import json

from flask import Response, make_response


class RiderNotFoundException(Exception):
    def __init__(self, message: str = None):
        self.status_code = 428
        self.message = message

    def to_api_output(self) -> Response:
        print(self.message)
        return make_response(json.dumps({
            "description": "Rider not found"
        }), self.status_code)


class RiderInscriptionNotFoundException(Exception):
    def __init__(self, message: str = None):
        self.status_code = 400
        self.message = message

    def to_api_output(self) -> Response:
        print(self.message)
        return make_response(json.dumps({
            "description": "Rider inscription not found"
        }), self.status_code) 

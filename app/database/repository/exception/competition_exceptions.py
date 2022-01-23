import json

from flask import Response, make_response


class CompetitionExistsException(Exception):
    def __init__(self):
        self.status_code = 409

    def to_api_output(self) -> Response:
        return make_response(json.dumps({
            "description": "Competition already exists"
        }), self.status_code)


class CompetitionDoesNotExistException(Exception):
    def __init__(self):
        self.status_code = 400

    def to_api_output(self) -> Response:
        return make_response(json.dumps({
            "description": "Competition does not exist"
        }), self.status_code)


class CompetitionNotStartedException(Exception):
    def __init__(self):
        self.status_code = 400

    def to_api_output(self) -> Response:
        return make_response(json.dumps({
            "description": "Competition has not started!"
        }), self.status_code)


class CompetitionStartedException(Exception):
    def __init__(self):
        self.status_code = 400

    def to_api_output(self) -> Response:
        return make_response(json.dumps({
            "description": "Competition has already started!"
        }), self.status_code)

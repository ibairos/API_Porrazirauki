import json

from flask import Response, make_response


class UserExistsException(Exception):
    def __init__(self):
        self.status_code = 409

    def to_api_output(self) -> Response:
        return make_response(json.dumps({
            "description": "User already exists"
        }), self.status_code)


class UserNotLoggedInException(Exception):
    def __init__(self):
        self.status_code = 403

    def to_api_output(self) -> Response:
        return make_response(json.dumps({
            "description": "Unauthorized"
        }), self.status_code)


class UserNotAdminException(Exception):
    def __init__(self):
        self.status_code = 403

    def to_api_output(self) -> Response:
        return make_response(json.dumps({
            "description": "Unauthorized"
        }), self.status_code)

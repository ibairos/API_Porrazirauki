import json

from flask import Response, make_response


class UserAlreadyInLeagueException(Exception):
    def __init__(self):
        self.status_code = 409

    def to_api_output(self) -> Response:
        return make_response(json.dumps({
            "description": "User already in league"
        }), self.status_code)


class UserNotInLeagueException(Exception):
    def __init__(self):
        self.status_code = 403

    def to_api_output(self) -> Response:
        return make_response(json.dumps({
            "description": "User not in league"
        }), self.status_code)


class LeagueNotFoundException(Exception):
    def __init__(self):
        self.status_code = 400

    def to_api_output(self) -> Response:
        return make_response(json.dumps({
            "description": "League does not exist"
        }), self.status_code)


class LeagueAlreadyExistsException(Exception):
    def __init__(self):
        self.status_code = 409

    def to_api_output(self) -> Response:
        return make_response(json.dumps({
            "description": "League already exists"
        }), self.status_code)

class WrongPasswordException(Exception):
    def __init__(self):
        self.status_code = 401

    def to_api_output(self) -> Response:
        return make_response(json.dumps({
            "description": "Wrong password"
        }), self.status_code)


class MissingPasswordException(Exception):
    def __init__(self):
        self.status_code = 400

    def to_api_output(self) -> Response:
        return make_response(json.dumps({
            "description": "Password is required for private leagues"
        }), self.status_code)

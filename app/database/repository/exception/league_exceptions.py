import json


class UserAlreadyInLeagueException(Exception):
    def __init__(self):
        self.status_code = 409

    def to_api_output(self) -> tuple[str, int]:
        return json.dumps({
            "description": "User already in league"
        }), self.status_code


class UserNotInLeagueException(Exception):
    def __init__(self):
        self.status_code = 403

    def to_api_output(self) -> tuple[str, int]:
        return json.dumps({
            "description": "User not in league"
        }), self.status_code


class LeagueNotFoundException(Exception):
    def __init__(self):
        self.status_code = 400

    def to_api_output(self) -> tuple[str, int]:
        return json.dumps({
            "description": "League does not exist"
        }), self.status_code

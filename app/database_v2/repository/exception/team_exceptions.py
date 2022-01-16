import json


class TeamNotFoundException(Exception):
    def __init__(self):
        self.status_code = 400

    def to_api_output(self) -> tuple[str, int]:
        return json.dumps({
            "description": "Team not found"
        }), self.status_code


class RiderMembershipNotFoundException(Exception):
    def __init__(self):
        self.status_code = 400

    def to_api_output(self) -> tuple[str, int]:
        return json.dumps({
            "description": "Rider membership not found"
        }), self.status_code

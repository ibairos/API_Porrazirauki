import json


class UserExistsException(Exception):
    def __init__(self):
        self.status_code = 409

    def to_api_output(self) -> tuple[str, int]:
        return json.dumps({
            "description": "User already exists"
        }), self.status_code


class UserNotLoggedInException(Exception):
    def __init__(self):
        self.status_code = 403

    def to_api_output(self) -> tuple[str, int]:
        return json.dumps({
            "description": "Unauthorized"
        }), self.status_code


class UserNotAdminException(Exception):
    def __init__(self):
        self.status_code = 403

    def to_api_output(self) -> tuple[str, int]:
        return json.dumps({
            "description": "Unauthorized"
        }), self.status_code

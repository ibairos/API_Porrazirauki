import json


class RiderNotFoundException(Exception):
    def __init__(self):
        self.status_code = 400

    def to_api_output(self) -> tuple[str, int]:
        return json.dumps({
            "description": "Rider not found"
        }), self.status_code

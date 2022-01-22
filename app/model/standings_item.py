from __future__ import annotations


class StandingsItem(object):
    def __init__(self, position: int, user: str, points: int, value: int):
        self.position = position
        self.user = user
        self.points = points
        self.value = value

    def get_external_model(self) -> dict:
        return {
            "position": self.position,
            "user": self.user,
            "points": self.points,
            "value": self.value
        }

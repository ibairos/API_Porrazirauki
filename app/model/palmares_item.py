from __future__ import annotations


class PalmaresItem(object):
    def __init__(self, position: int, user: str, points: int):
        self.position = position
        self.user = user
        self.points = points

    def get_external_model(self) -> dict:
        return {
            "position": self.position,
            "user": self.user,
            "points": self.points
        }

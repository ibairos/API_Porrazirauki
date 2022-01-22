from __future__ import annotations

from app.model import Rider


class AllLineupsItem(object):
    def __init__(self, user_id: int, username: str, riders: list[Rider], points: int):
        self.user_id = user_id
        self.username = username
        self.riders = riders
        self.points = points

    def get_external_model(self) -> dict:
        return {
            "username": self.username,
            "riders": list(map(lambda r: r.get_external_model(), self.riders)),
            "points": self.points
        }

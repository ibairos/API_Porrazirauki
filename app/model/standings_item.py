from __future__ import annotations

from app.model.standings_points_item import StandingsPointsItem


class StandingsItem(object):
    def __init__(self, position: int, user: str, points: int, value: int, point_item: StandingsPointsItem):
        self.position = position
        self.user = user
        self.points = points
        self.value = value
        self.point_item = point_item

    def get_external_model(self) -> dict:
        return {
            "position": self.position,
            "user": self.user,
            "points": self.points,
            "value": self.value,
            "points_item": self.point_item.get_external_model()
        }

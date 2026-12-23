from __future__ import annotations


class PalmaresResult(object):
    def __init__(self, competition_code: str, position: int, points: int):
        self.competition_code = competition_code
        self.position = position
        self.points = points

    def get_external_model(self) -> dict:
        return {
            "competitionCode": self.competition_code,
            "position": self.position,
            "points": self.points
        }


class PalmaresItem(object):
    def __init__(self, position: int, user: str, points: int, results: list[PalmaresResult]):
        self.position = position
        self.user = user
        self.points = points
        self.results = results

    def get_external_model(self) -> dict:
        return {
            "position": self.position,
            "user": self.user,
            "points": self.points,
            "results": [result.get_external_model() for result in self.results]
        }

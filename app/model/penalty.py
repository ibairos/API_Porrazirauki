from __future__ import annotations


class Penalty(object):
    def __init__(self, user_id: int, league_id: int, competition_id: int, points: int):
        self.user_id = user_id
        self.competition_id = competition_id
        self.league_id = league_id
        self.points = points

    def get_external_model(self) -> dict:
        return {
            "userId": self.user_id,
            "competitionId": self.competition_id,
            "leagueId": self.league_id,
            "points": self.points
        }

    @staticmethod
    def from_db_object(db_object: dict) -> Penalty:
        return Penalty(db_object.get("user_id"), db_object.get("league_id"), db_object.get("competition_id"), db_object.get("points"))

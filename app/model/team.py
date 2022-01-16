from __future__ import annotations


class Team(object):
    def __init__(self, team_id: int, name: str):
        self.team_id = team_id
        self.name = name

    def get_external_model(self) -> dict:
        return {
            "teamId": self.team_id,
            "name": self.name
        }

    @staticmethod
    def from_db_object(db_object: dict) -> Team:
        return Team(db_object.get("id"), db_object.get("name"))

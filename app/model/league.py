from __future__ import annotations


class League(object):
    def __init__(self, league_id: int, name: str, members: str, private: bool):
        self.league_id = league_id
        self.name = name
        self.members = members
        self.private = private

    def get_external_model(self) -> dict:
        return {
            "leagueId": self.league_id,
            "name": self.name,
            "members": self.members,
            "isPrivate": self.private
        }

    @staticmethod
    def from_db_object(db_object: dict) -> League:
        return League(db_object.get("id"), db_object.get("name"), db_object.get("members"), db_object.get("private"))

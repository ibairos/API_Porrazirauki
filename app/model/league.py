from __future__ import annotations

import hashlib


class League(object):
    def __init__(self, league_id: int, name: str, members: str, private: bool, password: str = None):
        self.league_id = league_id
        self.name = name
        self.members = members
        self.private = private
        self.password = password

    def get_external_model(self) -> dict:
        return {
            "leagueId": self.league_id,
            "name": self.name,
            "members": self.members,
            "isPrivate": self.private
        }

    @staticmethod
    def from_db_object(db_object: dict) -> League:
        return League(db_object.get("id"), db_object.get("name"), db_object.get("members"), db_object.get("private"), db_object.get("password"))

    @staticmethod
    def from_external_model(external_model: dict) -> League:
        league = League(external_model.get("leagueId"), external_model.get("name"), external_model.get("members"),
                        external_model.get("isPrivate"), external_model.get("password"))
        league.password = hashlib.sha256(league.password.encode('utf-8')).hexdigest() if league.private else None
        return league

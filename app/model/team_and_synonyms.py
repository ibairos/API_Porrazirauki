from __future__ import annotations

from app.model import TeamSynonym


class TeamAndSynonyms(object):
    def __init__(self, team_name: str, synonyms: list[TeamSynonym]):
        self.rider_name = team_name
        self.synonyms = synonyms

    def get_external_model(self) -> dict:
        return {
            "teamName": self.rider_name,
            "synonyms": [synonym.get_external_model() for synonym in self.synonyms]
        }

from __future__ import annotations

from app.model import RiderSynonym


class RiderAndSynonyms(object):
    def __init__(self, rider_name: str, synonyms: list[RiderSynonym]):
        self.rider_name = rider_name
        self.synonyms = synonyms

    def get_external_model(self) -> dict:
        return {
            "rider_name": self.rider_name,
            "synonyms": [synonym.get_external_model() for synonym in self.synonyms]
        }

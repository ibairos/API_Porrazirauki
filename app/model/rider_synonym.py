from __future__ import annotations


class RiderSynonym(object):
    def __init__(self, preferred_name_id: int, synonym: str):
        self.preferred_name_id = preferred_name_id
        self.synonym = synonym
        self.distance = 0

    def get_external_model(self) -> dict:
        return {
            "preferredNameId": self.preferred_name_id,
            "synonym": self.synonym,
            "distance": self.distance
        }

    @staticmethod
    def from_external_model(db_object: dict) -> RiderSynonym:
        return RiderSynonym(db_object.get("preferredNameId"), db_object.get("synonym"))

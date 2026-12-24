from __future__ import annotations


class Competition(object):
    def __init__(self, name: str, year: int, state: str, code: str, number_of_stages: int, short_name: str,
                 logo_url: str, last_stage=-1, updating=False):
        self.name = name
        self.year = year
        self.state = state
        self.code = code
        self.number_of_stages = number_of_stages
        self.short_name = short_name
        self.last_stage = last_stage
        self.updating = updating
        self.logo_url = logo_url

    def get_external_model(self) -> dict:
        return {
            "name": self.name,
            "year": self.year,
            "state": self.state,
            "code": self.code,
            "numberOfStages": self.number_of_stages,
            "shortName": self.short_name,
            "lastStage": self.last_stage,
            "updating": self.updating,
            "logoUrl": self.logo_url
        }

    @property
    def race(self) -> str:
        """The code without the year: "tour_de_france"."""
        return self.code.replace("_{}".format(self.year), "")

    @staticmethod
    def from_db_object(db_object: dict) -> Competition:
        return Competition(db_object.get("name"), db_object.get("year"), db_object.get("state"), db_object.get("code"),
                           db_object.get("number_of_stages"), db_object.get("short_name"), db_object.get("logo_url"),
                           db_object.get("last_stage"), db_object.get("updating"))

    @staticmethod
    def from_external_model(external: dict) -> Competition:
        return Competition(
            external.get("name"),
            external.get("year"),
            external.get("state"),
            external.get("code"),
            external.get("numberOfStages"),
            external.get("shortName"),
            external.get("logoUrl"),
            external.get("lastStage", -1),
            external.get("updating", False),
        )

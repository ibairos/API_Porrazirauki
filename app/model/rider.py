from __future__ import annotations


class Rider(object):
    def __init__(self, rider_id: int, name: str, team: str, value: float, points: int, inscription_id: int,
                 country: str, img: str, link: str, selected=False, ideal=False):
        self.rider_id = rider_id
        self.name = name
        self.team = team
        self.value = value
        self.points = points
        self.inscription_id = inscription_id
        self.country = country
        self.img = img
        self.link = link
        self.selected = selected
        self.ideal = ideal

    def get_external_model(self) -> dict:
        return {
            "riderId": self.rider_id,
            "name": self.name,
            "team": self.team,
            "value": self.value,
            "points": self.points,
            "country": self.country,
            "img": self.img,
            "link": self.link,
            "selected": self.selected,
            "ideal": self.ideal
        }

    @staticmethod
    def from_db_object(db_object: dict) -> Rider:
        return Rider(db_object.get("rider_id"), db_object.get("name"), db_object.get("team"), db_object.get("value"),
                     db_object.get("points"), db_object.get("inscription_id"), db_object.get("country"),
                     db_object.get("img"), db_object.get("link"), db_object.get("selected"), db_object.get("ideal"))

    @staticmethod
    def from_external_model(external: dict) -> Rider:
        return Rider(external.get("riderId"), external.get("name"), external.get("team"), external.get("value"),
                     external.get("points"), -1, external.get("country"), external.get("img"), external.get("link"),
                     external.get("selected"), external.get("ideal"))

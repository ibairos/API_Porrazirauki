from __future__ import annotations

from app.model.pcs_rider import PCSRider


class PCSTeam(object):
    def __init__(self, name: str, link: str, img: str, riders: list[PCSRider]):
        self.name = name
        self.link = link
        self.img = img
        self.riders = riders

    @staticmethod
    def from_external_model(external: dict) -> PCSTeam:
        return PCSTeam(
            external.get("name"),
            external.get("link"),
            external.get("img"),
            list(map(lambda r: PCSRider.from_external_model(r), external.get("riders"))),
        )

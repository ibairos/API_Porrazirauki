from __future__ import annotations


class PCSRaceResult(object):
    def __init__(self, name: str, link: str, position: int):
        self.name = name
        self.link = link
        self.position = position

    @staticmethod
    def from_external_model(external: dict) -> PCSRaceResult:
        return PCSRaceResult(external.get("name"), external.get("link"), external.get("position"))

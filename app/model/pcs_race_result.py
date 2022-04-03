from __future__ import annotations


class PCSRaceResult(object):
    def __init__(self, name: str, link: str, position: int):
        self.name = name
        self.link = link
        self.position = position

    @staticmethod
    def from_external_model(external: dict) -> PCSRaceResult:
        return PCSRaceResult(
            PCSRaceResult.transpose_name(external.get("name")),
            external.get("link"),
            external.get("position"))

    @staticmethod
    def transpose_name(name: str) -> str:
        words = name.split(" ")
        for index, word in enumerate(words):
            if not word.isupper():
                x = index
                return " ".join([*words[x:], *words[:x]])

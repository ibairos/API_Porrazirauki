from __future__ import annotations


class PCSRaceResult(object):
    def __init__(self, name: str, link: str, position: int):
        self.name = name
        self.link = link
        self.position = position

    @staticmethod
    def from_external_model(external: dict, transpose_name: bool = True) -> PCSRaceResult:
        return PCSRaceResult(
            PCSRaceResult.transpose_name(external.get("name")) if transpose_name else external.get("name"),
            external.get("link"),
            external.get("position"))

    @staticmethod
    def transpose_name(name: str) -> str:
        words = name.split(" ")
        for index, word in enumerate(words):
            if not PCSRaceResult.word_is_upper(word):
                x = index
                return " ".join([*words[x:], *words[:x]])

    @staticmethod
    def word_is_upper(word: str) -> bool:
        upper = 0
        lower = 0
        for char in word:
            if char.isupper():
                upper += 1
            else:
                lower += 1
        return upper > lower

from __future__ import annotations


class PCSRaceResult(object):
    def __init__(self, name: str, link: str, position: int):
        self.name = name
        self.link = link
        self.position = position

    def get_external_model(self) -> dict:
        return {
            "name": self.name,
            "link": self.link,
            "position": self.position
        }

    @staticmethod
    def from_pcs_scraper_model(external: dict, transpose_name: bool = True) -> PCSRaceResult:
        rider_name = external.get("rider_name")
        team_name = external.get("team_name")
        name = rider_name.strip() if rider_name is not None else team_name.strip()
        return PCSRaceResult(
            PCSRaceResult.transpose_name(name) if transpose_name else name,
            external.get("rider_url"),
            external.get("rank") if external.get("rank") is not None else 999)

    @staticmethod
    def from_custom_scraper_model(external: dict, transpose_name: bool = True) -> PCSRaceResult:
        rider_name = external.get("Rider")
        team_name = external.get("Team")
        name = rider_name.strip() if rider_name is not None else team_name.strip()
        position = external.get("Rnk")
        if position is None or (type(position) is str and not position.isnumeric()):
            position = 999
        else:
            position = int(position)
        return PCSRaceResult(
            PCSRaceResult.transpose_name(name) if transpose_name else name,
            external.get("Rider_link"),
            position)

    @staticmethod
    def transpose_name(name: str) -> str:
        words = name.split(" ")
        for index, word in enumerate(words):
            if not PCSRaceResult.word_is_upper(word):
                return " ".join([*words[index:], *words[:index]])
        return name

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

from __future__ import annotations

import re
import unicodedata

from app.database.repository.exception import RiderNotFoundException
from app.model import Rider

# Letters that aren't a plain letter plus an accent.
SPECIAL_LETTERS = str.maketrans({"ø": "o", "ł": "l", "đ": "d", "ð": "d", "ı": "i",
                                 "ß": "ss", "æ": "ae", "œ": "oe", "þ": "th"})


def words(name: str) -> frozenset[str]:
    """The words of a name without order, case, accents or punctuation."""
    plain = unicodedata.normalize("NFKD", name.lower().translate(SPECIAL_LETTERS))
    plain = "".join(letter for letter in plain if not unicodedata.combining(letter))
    plain = plain.replace("aa", "a")  # CQ Ranking writes å that way
    return frozenset(re.sub(r"[^a-z0-9]+", " ", plain).split())


def alike(one: frozenset[str], other: frozenset[str]) -> bool:
    """The same name but for a second surname or a middle name that only one has."""
    return len(one & other) >= 2 and (one <= other or other <= one)


class RiderFinder(object):
    """Finds the riders of a competition by the name a results site gives them.

    Every site writes names its own way: "DEL TORO ROMERO Isaac", "Isaac DEL
    TORO". When a name could be two riders, or none, it raises: the way out
    is to add that name as a synonym of the right rider.

    A race can have riders that the game doesn't, like a last-minute
    replacement. Nobody could pick them, so they don't score. They are only
    recognized by their exact name, or a synonym: anything less could be a
    rider of the competition, who would lose the points.
    """

    def __init__(self, riders: list[Rider], synonyms: dict[int, list[str]], everyone: list[Rider] | None = None):
        self.riders = riders
        self.ids = {rider.rider_id for rider in riders}
        others = [rider for rider in everyone or [] if rider.rider_id not in self.ids]

        def synonyms_of(some: list[Rider]) -> list[tuple[Rider, frozenset[str]]]:
            return [(rider, words(name)) for rider in some for name in synonyms.get(rider.rider_name_id, [])]

        self.names = [(rider, words(rider.name)) for rider in riders]
        self.synonyms = synonyms_of(riders)
        self.other_names = [(rider, words(rider.name)) for rider in others]
        self.other_synonyms = synonyms_of(others)

    def find(self, name: str) -> Rider | None:
        """The rider, or None if it's one that isn't in the competition."""
        wanted = words(name)
        for names in (self.names, self.other_names, self.synonyms, self.other_synonyms):
            found = self._matching(names, lambda known: known == wanted)
            if found:
                break
        else:
            found = self._matching(self.names + self.synonyms, lambda known: alike(known, wanted))
        if not found:
            raise RiderNotFoundException("Rider not found by name: {}. Add it as a synonym.".format(name))
        if found[0].rider_id not in self.ids:
            return None
        if len(found) > 1:
            raise RiderNotFoundException("{} can be {}. Add it as a synonym of the right one.".format(
                name, " or ".join(rider.name for rider in found)))
        return found[0]

    @staticmethod
    def _matching(names: list[tuple[Rider, frozenset[str]]], matches) -> list[Rider]:
        return list({rider.rider_id: rider for rider, known in names if matches(known)}.values())

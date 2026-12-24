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


class RiderFinder(object):
    """Finds the riders of a competition by the name a results site gives them.

    Every site writes names its own way: "DEL TORO ROMERO Isaac", "Isaac DEL
    TORO". Only the riders registered in the competition count, as nobody
    else can score. When a name could be two riders, or none, it raises: the
    way out is to add that name as a synonym of the right rider.
    """

    def __init__(self, riders: list[Rider], synonyms: dict[int, list[str]]):
        self.riders = riders
        self.names = [(rider, words(name)) for rider in riders
                      for name in (rider.name, *synonyms.get(rider.rider_name_id, []))]

    def find(self, name: str) -> Rider:
        wanted = words(name)
        found = self._with_name(lambda known: known == wanted)
        if not found:
            # A second surname or a middle name that only one of them has.
            found = self._with_name(lambda known: len(known & wanted) >= 2 and (known <= wanted or wanted <= known))
        if len(found) == 1:
            return found[0]
        if found:
            raise RiderNotFoundException("{} can be {}. Add it as a synonym of the right one.".format(
                name, " or ".join(rider.name for rider in found)))
        raise RiderNotFoundException("Rider not found by name: {}. Add it as a synonym.".format(name))

    def _with_name(self, matches) -> list[Rider]:
        return list({rider.rider_id: rider for rider, known in self.names if matches(known)}.values())

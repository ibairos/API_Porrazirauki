from __future__ import annotations

from copy import copy

from selectolax.lexbor import LexborHTMLParser

from app.database.repository.exception import IncompleteResultsException
from app.model import Competition, RaceResult
from app.results.giro import table_rows
from app.results.independent import IndependentResults
from app.results.riders import words
from app.results.web import read


class RcsOneDayResults(IndependentResults):
    """Milano-Sanremo and Il Lombardia, from the pages of the organizer of the Giro.

    They don't say which year they are from, so before this year's result is
    there they could have last year's, which looks perfectly valid. CQ Ranking
    has that one too: the first places have to be different.
    """

    def __init__(self, competition: Competition, address: str, table: str, finishers: int):
        super().__init__(competition)
        self.address = address
        self.table = table
        # The page doesn't say how many riders are left on the road either. With
        # fewer than these, it's likely that the race isn't over.
        self.finishers = finishers

    def stage(self, stage: int) -> list[RaceResult]:
        finished = table_rows(LexborHTMLParser(read(self.address).text), self.table)
        if len(finished) < self.finishers:
            raise IncompleteResultsException(
                "{} has {} riders and at least {} should finish: the race isn't over yet. "
                "Nothing was written, try again in some minutes.".format(
                    self.address, len(finished), self.finishers))
        if self._same_race(finished, self._last_year()):
            raise IncompleteResultsException(
                "{} still has the result of {}. Nothing was written, try again in some minutes.".format(
                    self.address, self.competition.year - 1))
        return finished

    def _last_year(self) -> list[RaceResult]:
        competition = copy(self.competition)
        competition.year -= 1
        competition.code = "{}_{}".format(self.competition.race, competition.year)
        return IndependentResults(competition).stage(1)

    @staticmethod
    def _same_race(one: list[RaceResult], other: list[RaceResult]) -> bool:
        """Half of the top 10 is enough: the two sites write some names in a different way."""
        return sum(len(words(rider.name) & words(same.name)) > 1 for rider, same in zip(one[:10], other[:10])) >= 5

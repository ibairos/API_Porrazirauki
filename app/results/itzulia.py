from __future__ import annotations

import re
from typing import Optional

from app.database.repository.exception import IncompleteResultsException
from app.model import Competition, RaceResult
from app.results.source import ResultsSource
from app.results.web import read

SITE = "https://tracker.helmuga.cloud/"

# The numbers of the classifications that the game uses.
STAGE = 0
OVERALL = 1
POINTS = 2
MOUNTAINS = 3
YOUTH = 4
TEAMS = 5
COMBATIVE = 6


class ItzuliaResults(ResultsSource):
    """The Itzulia, from the files behind the standings of its own site.

    Each stage has a number there, and a file per classification that shows up
    when it's official, half an hour to an hour and a half after the finish.
    """

    def __init__(self, competition: Competition):
        super().__init__(competition)
        self.numbers = None
        self.files = {}

    def stage(self, stage: int) -> list[RaceResult]:
        return self._file(stage, STAGE)

    def overall(self, stage: int) -> list[RaceResult]:
        overall, finished = self._file(stage, OVERALL), self.stage(stage)
        if len(overall) < len(finished):
            raise IncompleteResultsException(
                "The Itzulia's overall classification has {} of the {} riders. "
                "Nothing was written, try again in some minutes.".format(len(overall), len(finished)))
        return overall

    def team_time_trial(self, stage: int) -> list[RaceResult]:
        raise IncompleteResultsException("Team time trials of the Itzulia aren't supported. Nothing was written.")

    def final_overall(self) -> list[RaceResult]:
        return self.overall(self.competition.number_of_stages)

    def final_points(self) -> list[RaceResult]:
        return self._file(self.competition.number_of_stages, POINTS)

    def final_mountains(self) -> list[RaceResult]:
        return self._file(self.competition.number_of_stages, MOUNTAINS)

    def final_youth(self) -> list[RaceResult]:
        return self._file(self.competition.number_of_stages, YOUTH)

    def final_team(self) -> list[RaceResult]:
        winner = self._file(self.competition.number_of_stages, TEAMS)[0].name
        return [rider for rider in self.final_overall() if rider.team == winner]

    def combative(self, stage: int) -> Optional[RaceResult]:
        try:
            return self._file(stage, COMBATIVE)[0]
        except IncompleteResultsException:
            return super().combative(stage)

    def _file(self, stage: int, classification: int) -> list[RaceResult]:
        if (stage, classification) not in self.files:
            rows = read("{}resources/livetracker/{}/official-{}.json".format(
                SITE, self._number(stage), classification)).json()["results"]
            if not rows:
                raise IncompleteResultsException(
                    "The Itzulia's site has no results for stage {} yet. Nothing was written.".format(stage))
            self.files[stage, classification] = [
                RaceResult(row["nom"], row.get("tea", ""), int(row["pos"]) if str(row["pos"]).isdigit() else 999)
                for row in rows]
        return self.files[stage, classification]

    def _number(self, stage: int) -> str:
        """Of the stage, among the ones of all the years."""
        if self.numbers is None:
            self.numbers = {(year, number): found for number, year, found in re.findall(
                r'case "stage-(\d+)-(\d{4})":[^}]*?raceiditem = (\d+);', read(SITE + "widget/config/itzulia.js").text)}
        try:
            return self.numbers[str(self.competition.year), str(stage)]
        except KeyError:
            raise IncompleteResultsException(
                "The Itzulia's site doesn't have stage {} of {}. Nothing was written.".format(
                    stage, self.competition.year)) from None

from __future__ import annotations

from abc import ABC, abstractmethod
from functools import cached_property
from typing import Optional

from app.model import Competition, RaceResult
from app.results.wikipedia import Wikipedia


class ResultsSource(ABC):
    """Where the results of one race come from.

    Every method returns whole classifications, best first, with the names
    exactly as the source writes them (``RiderFinder`` matches them with the
    game's riders). They raise ``IncompleteResultsException`` when the source
    can't be read or the race isn't over yet.

    A one-day race only has ``stage(1)``.
    """

    def __init__(self, competition: Competition):
        self.competition = competition

    @cached_property
    def wikipedia(self) -> Wikipedia:
        return Wikipedia(self.competition)

    @abstractmethod
    def stage(self, stage: int) -> list[RaceResult]:
        """The stage itself."""

    @abstractmethod
    def overall(self, stage: int) -> list[RaceResult]:
        """The overall classification after that stage. Can be just the top 10."""

    @abstractmethod
    def team_time_trial(self, stage: int) -> list[RaceResult]:
        """Every rider, with the position of their team."""

    @abstractmethod
    def final_overall(self) -> list[RaceResult]:
        """Down to the last rider, who scores too."""

    @abstractmethod
    def final_points(self) -> list[RaceResult]:
        pass

    @abstractmethod
    def final_mountains(self) -> list[RaceResult]:
        pass

    @abstractmethod
    def final_youth(self) -> list[RaceResult]:
        pass

    @abstractmethod
    def final_team(self) -> list[RaceResult]:
        """Riders of the team that won the teams classification.

        Riders and not the team's name, which every site writes its own way.
        """

    def combative(self, stage: int) -> Optional[RaceResult]:
        """The most combative rider of the stage, or None if it has no award, like most time trials.

        Raises while nobody tells: a jury chooses the rider, and it can take
        until the next day to be published.
        """
        return self.wikipedia.combative(stage)

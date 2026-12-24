from __future__ import annotations

import re

from selectolax.lexbor import LexborHTMLParser

from app.database.repository.exception import IncompleteResultsException
from app.model import Competition, RaceResult
from app.results.source import ResultsSource
from app.results.web import read
from app.results.wikipedia import Wikipedia

CQ_RANKING = "https://cqranking.com/men/asp/gen/"
# How each race is called there, and the months in which it can start.
RACES = {
    "giro_d_italia": ("Giro d.?Italia", (5, 4)),
    "tour_de_france": ("Tour de France", (7, 6)),
    "vuelta_a_espana": ("Vuelta a España", (8, 9)),
}


class IndependentResults(ResultsSource):
    """The same results from sites that aren't the organizer's.

    CQ Ranking has the stages and most of the final classifications, and
    Wikipedia the rest. For when the official site is down, or to check it.
    """

    def __init__(self, competition: Competition):
        super().__init__(competition)
        self.wikipedia = Wikipedia(competition)
        self.links = None

    def stage(self, stage: int) -> list[RaceResult]:
        return self._results(r"Stage {} :".format(stage))

    def overall(self, stage: int) -> list[RaceResult]:
        return self.wikipedia.overall(stage)

    def team_time_trial(self, stage: int) -> list[RaceResult]:
        raise IncompleteResultsException(
            "The alternate source has no riders for team time trials. Nothing was written.")

    def final_overall(self) -> list[RaceResult]:
        return self._results("General classification")

    def final_points(self) -> list[RaceResult]:
        return self._results("Points classification")

    def final_mountains(self) -> list[RaceResult]:
        return self._results("Mountains classification")

    def final_youth(self) -> list[RaceResult]:
        return self.wikipedia.winner("Young rider")

    def final_team(self) -> list[RaceResult]:
        return self.wikipedia.winning_team()

    def _results(self, title: str) -> list[RaceResult]:
        if self.links is None:
            self.links = self._race_links()
        for text, link in self.links:
            if re.match(title, text):
                return self._rows(self._page(link))
        raise IncompleteResultsException(
            'CQ Ranking doesn\'t have "{}" yet. Nothing was written.'.format(title))

    def _race_links(self) -> list[tuple[str, str]]:
        """(title, link) of every stage and final classification of the race."""
        name, months = RACES[self.competition.race]
        for month in months:
            calendar = self._page("RaceCal.asp?year={}&month={}".format(self.competition.year, month))
            for row in calendar.css("tr"):
                race, stages = row.css_first('a[href*="race.asp"]'), row.css_first('a[href*="tour.asp"]')
                if race and stages and re.fullmatch(name, race.text(strip=True)):
                    page = self._page(stages.attributes["href"])
                    return [(link.text(strip=True), link.attributes["href"])
                            for link in page.css('a[href*="race.asp"]')]
        raise IncompleteResultsException(
            "CQ Ranking doesn't have {} {}. Nothing was written.".format(
                self.competition.name, self.competition.year))

    @staticmethod
    def _rows(page: LexborHTMLParser) -> list[RaceResult]:
        rows = []
        for line in page.css("tr"):
            rider, cells = line.css_first('a[href*="rider.asp"]'), line.css("td")
            # "1." and so on. The first row is the race leader, with no number.
            position = re.fullmatch(r"(\d+)\.", cells[1].text(strip=True)) if len(cells) > 1 else None
            # A stage that hasn't been run, or was cancelled, has "no result" first.
            if rider and position and rider.text(strip=True) != "no result":
                team = line.css_first('a[href*="team.asp"]')
                rows.append(RaceResult(rider.text(strip=True), team.text(strip=True) if team else "",
                                       int(position[1])))
        return rows

    @staticmethod
    def _page(link: str) -> LexborHTMLParser:
        response = read(CQ_RANKING + link)
        response.encoding = "cp1252"  # what it is; it says iso-8859-1
        return LexborHTMLParser(response.text)

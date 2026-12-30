from __future__ import annotations

import re

from selectolax.lexbor import LexborHTMLParser, LexborNode

from app.database.repository.exception import IncompleteResultsException
from app.model import Competition, RaceResult
from app.results.cq_ranking import cq_page
from app.results.source import ResultsSource

# How each race is called there, and the months in which it can start. The whole
# name: the under-23 races only add a word to it.
RACES = {
    "giro_d_italia": ("Giro d.?Italia", (5, 4)),
    "tour_de_france": ("Tour de France", (7, 6)),
    "vuelta_a_espana": ("Vuelta a España", (8, 9)),
    "itzulia": ("Itzulia Basque Country", (4, 3)),
    "milano_sanremo": ("Milano ?- ?Sanremo", (3,)),
    "ronde_van_vlaanderen": ("Ronde van Vlaanderen", (4, 3)),
    "paris_roubaix": ("Paris ?- ?Roubaix", (4,)),
    "liege_bastogne_liege": ("Liège ?- ?Bastogne ?- ?Liège", (4,)),
    "il_lombardia": ("Il Lombardia", (10,)),
}


class IndependentResults(ResultsSource):
    """The same results from sites that aren't the organizer's.

    CQ Ranking has the stages and most of the final classifications, and
    Wikipedia the rest. For when the official site is down, or to check it.
    """

    def __init__(self, competition: Competition):
        super().__init__(competition)
        self.links = None

    def stage(self, stage: int) -> list[RaceResult]:
        if self.competition.one_day:
            return self._rows(cq_page(self._race().attributes["href"]))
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
                return self._rows(cq_page(link))
        raise IncompleteResultsException(
            'CQ Ranking doesn\'t have "{}" yet. Nothing was written.'.format(title))

    def _race_links(self) -> list[tuple[str, str]]:
        """(title, link) of every stage and final classification of the race."""
        row = self._race()
        while row.tag != "tr":
            row = row.parent
        page = cq_page(row.css_first('a[href*="tour.asp"]').attributes["href"])
        return [(link.text(strip=True), link.attributes["href"]) for link in page.css('a[href*="race.asp"]')]

    def _race(self) -> LexborNode:
        """The race in the calendar: a link to its result, in the same row as the one to its stages."""
        name, months = RACES[self.competition.race]
        for month in months:
            calendar = cq_page("RaceCal.asp?year={}&month={}".format(self.competition.year, month))
            for race in calendar.css('a[href*="race.asp"]'):
                if re.fullmatch(name, race.text(strip=True)):
                    return race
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

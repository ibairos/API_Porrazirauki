from __future__ import annotations

import re
from typing import Optional

from selectolax.lexbor import LexborHTMLParser

from app.database.repository.exception import IncompleteResultsException
from app.model import Competition, RaceResult
from app.results.source import ResultsSource
from app.results.web import read

SITE = "https://www.giroditalia.it/en/classifiche/"
# Nothing on the first stage's page says how many riders started. Grand Tours
# have had at least 22 teams of 8 since 2018.
FIRST_STAGE_RIDERS = 170

# The names of the tables in the page.
STAGE = "ORARR"
OVERALL = "CLGEN"
POINTS = "CLPUNGEN"
MOUNTAINS = "CLGPMGEN"
YOUTH = "CLGENGIO"
TEAMS = "CLSQAGEN"
COMBATIVE = "CLCOM"


class GiroResults(ResultsSource):
    """The Giro, from its own standings pages.

    There is a page per stage, but only one with the general classifications,
    always the latest ones. During a time trial that one already shows the
    riders who have finished, so nothing is returned until everyone who
    started the stage has finished or abandoned.
    """

    def __init__(self, competition: Competition):
        super().__init__(competition)
        self.pages = {}

    def stage(self, stage: int) -> list[RaceResult]:
        page = self._stage_page(stage)
        self._check_edition(page, stage)
        finished = table_rows(page, STAGE)
        done = len(finished) + len(page.css(".js-tab-ritirati-tappa .line-table"))
        expected = self._riders_before(stage)
        if not finished or done < expected:
            raise IncompleteResultsException(
                "The Giro's page has {} of the {} riders in stage {}: it isn't over yet, or it was cancelled. "
                "Nothing was written, try again in some minutes.".format(done, expected, stage))
        return finished

    def overall(self, stage: int) -> list[RaceResult]:
        finished = self.stage(stage)
        page = self._page(SITE)
        if self._latest_stage(page) != stage:
            # Scored late: the page has moved on to another stage.
            return self.wikipedia.overall(stage)
        overall = table_rows(page, OVERALL)
        if len(overall) < len(finished):
            raise IncompleteResultsException(
                "The Giro's overall classification has {} of the {} riders. "
                "Nothing was written, try again in some minutes.".format(len(overall), len(finished)))
        return overall

    def team_time_trial(self, stage: int) -> list[RaceResult]:
        raise IncompleteResultsException("Team time trials of the Giro aren't supported. Nothing was written.")

    def final_overall(self) -> list[RaceResult]:
        self._check_final()
        return self.overall(self.competition.number_of_stages)

    def final_points(self) -> list[RaceResult]:
        return self._final(POINTS)

    def final_mountains(self) -> list[RaceResult]:
        return self._final(MOUNTAINS)

    def final_youth(self) -> list[RaceResult]:
        return self._final(YOUTH)

    def final_team(self) -> list[RaceResult]:
        winner = self._final(TEAMS)[:1]
        return [rider for rider in self.final_overall() if winner and rider.team == winner[0].team]

    def combative(self, stage: int) -> Optional[RaceResult]:
        page = self._stage_page(stage)
        self._check_edition(page, stage)
        riders = table_rows(page, COMBATIVE)
        return riders[0] if riders else super().combative(stage)

    def _final(self, table: str) -> list[RaceResult]:
        self._check_final()
        return table_rows(self._page(SITE), table)

    def _check_final(self) -> None:
        last = self.competition.number_of_stages
        self.stage(last)
        latest = self._latest_stage(self._page(SITE))
        if latest != last:
            raise IncompleteResultsException(
                "The Giro's page has the classifications after stage {} and not the final ones. "
                "Nothing was written, try again in some minutes.".format(latest))

    def _check_edition(self, page: LexborHTMLParser, stage: int) -> None:
        """The address has no year, and before the race it still has the last one."""
        for item in page.css(".stage-data"):
            found = re.match(r"\D*(\d+)\D+\d+/\d+/(\d{4})", item.text())  # Stage5 13/05/2026
            if found and int(found[1]) == stage:
                if int(found[2]) == self.competition.year:
                    return
                break
        raise IncompleteResultsException(
            "The Giro's page doesn't have stage {} of {}. Nothing was written.".format(
                stage, self.competition.year))

    def _riders_before(self, stage: int) -> int:
        for previous in range(stage - 1, 0, -1):
            riders = len(table_rows(self._stage_page(previous), STAGE))
            if riders:
                return riders
        return FIRST_STAGE_RIDERS

    def _stage_page(self, stage: int) -> LexborHTMLParser:
        return self._page("{}di-tappa/{}/".format(SITE, stage))

    def _page(self, url: str) -> LexborHTMLParser:
        if url not in self.pages:
            self.pages[url] = LexborHTMLParser(read(url).text)
        return self.pages[url]

    @staticmethod
    def _latest_stage(page: LexborHTMLParser) -> int:
        """The stage of the general classifications: the page links to it."""
        link = page.css_first('a[href*="/classifiche/di-tappa/"]')
        found = re.search(r"/di-tappa/(\d+)", link.attributes["href"]) if link else None
        return int(found[1]) if found else -1


def table_rows(page: LexborHTMLParser, table: str) -> list[RaceResult]:
    """A table of any of RCS's races: the Giro, Milano-Sanremo or Il Lombardia."""
    rows = []
    for line in page.css(".js-tab-classifica-{} .line-table".format(table)):
        def text(selector: str) -> str:
            node = line.css_first(selector)
            return node.text(strip=True) if node else ""
        # The teams classification has no numbers, only the order.
        position = text(".position") or str(len(rows) + 1)
        rows.append(RaceResult("{} {}".format(text(".name"), text(".surname")).strip(), text(".team"),
                               int(position) if position.isdigit() else 999))
    return rows

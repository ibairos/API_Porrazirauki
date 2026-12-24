from __future__ import annotations

import re

from selectolax.lexbor import LexborHTMLParser

from app.database.repository.exception import IncompleteResultsException
from app.model import Competition, RaceResult
from app.results.web import read

API = "https://en.wikipedia.org/w/api.php"
RACES = {
    "giro_d_italia": "{} Giro d'Italia",
    "tour_de_france": "{} Tour de France",
    "vuelta_a_espana": "{} Vuelta a España",
}


class Wikipedia(object):
    """What the other free sites don't keep: the overall after each stage.

    Written by hand, usually within the hour after the finish: top 10 of each
    stage and of the overall, and the winners of the classifications.
    """

    def __init__(self, competition: Competition):
        self.race = RACES[competition.race].format(competition.year)
        self.pages = {}

    def overall(self, stage: int) -> list[RaceResult]:
        title = "general classification after stage {}".format(stage)
        for caption, rows in self._stage_tables():
            if caption == title and rows:
                return rows
        raise IncompleteResultsException(
            "Wikipedia doesn't have the overall classification after stage {} yet. "
            "Nothing was written.".format(stage))

    def winner(self, classification: str) -> list[RaceResult]:
        """Of "Points", "Mountains" or "Young rider"."""
        rider, team = self._summary(classification)
        return [RaceResult(rider, team, 1)]

    def winning_team(self) -> list[RaceResult]:
        """Riders of the winning team, taken from the top 10 of every stage."""
        team, _ = self._summary("Team")
        riders = {row.name: RaceResult(row.name, row.team, 1)
                  for _, rows in self._stage_tables() for row in rows if row.team == team}
        if not riders:
            raise IncompleteResultsException(
                "No rider of {}, the winning team, in Wikipedia's results. Nothing was written.".format(team))
        return list(riders.values())

    def _summary(self, name: str) -> tuple[str, str]:
        """Who won, and their team, from the box at the top of the race's page."""
        for row in self._page(self.race).css("table.infobox tr"):
            label, winner, team = (row.css_first(".infobox-data-" + column) for column in "abc")
            if label and label.text(strip=True) == name and winner and self._name(winner):
                return self._name(winner), team.text(strip=True).strip("()") if team else ""
        raise IncompleteResultsException(
            "Wikipedia doesn't have the winner of the {} classification yet. Nothing was written.".format(
                name.lower()))

    def _stage_tables(self):
        """(caption in lowercase, rows) of every top 10 in the stage pages."""
        links = self._page(self.race).css('a[href*="_Stage_"]')
        titles = {re.sub("#.*", "", link.attributes["title"]) for link in links if link.attributes.get("title")}
        for title in sorted(titles):
            if not re.fullmatch(re.escape(self.race) + r", Stage \d+ to Stage \d+", title):
                continue
            for table in self._page(title).css("table.wikitable"):
                caption = table.css_first("caption")
                if caption:
                    # The caption ends with footnotes: "Stage 5 result[28][29]".
                    yield re.sub(r"\[.*", "", caption.text(strip=True)).lower(), self._rows(table)

    @classmethod
    def _rows(cls, table) -> list[RaceResult]:
        rows = []
        for line in table.css("tr"):
            cells = line.css("td")
            if len(cells) >= 3 and cells[0].text(strip=True).isdigit():
                rows.append(RaceResult(cls._name(cells[1]), cells[2].text(strip=True),
                                       int(cells[0].text(strip=True))))
        return rows

    @staticmethod
    def _name(cell) -> str:
        """"Olav Kooij" of "<flag> Olav Kooij (NED)"."""
        return re.sub(r"\(.*", "", cell.text().replace("\xa0", " ")).strip()

    def _page(self, title: str) -> LexborHTMLParser:
        if title not in self.pages:
            answer = read(API, {"action": "parse", "page": title, "prop": "text", "redirects": 1,
                                "format": "json", "formatversion": 2}).json()
            if "parse" not in answer:
                raise IncompleteResultsException(
                    'Wikipedia has no page "{}". Nothing was written.'.format(title))
            self.pages[title] = LexborHTMLParser(answer["parse"]["text"])
        return self.pages[title]

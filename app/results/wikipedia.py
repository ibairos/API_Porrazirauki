from __future__ import annotations

import re
from typing import Optional

from selectolax.lexbor import LexborHTMLParser

from app.database.repository.exception import IncompleteResultsException
from app.model import Competition, RaceResult
from app.results.web import read

API = "https://en.wikipedia.org/w/api.php"
RACES = {
    "giro_d_italia": "{} Giro d'Italia",
    "tour_de_france": "{} Tour de France",
    "vuelta_a_espana": "{} Vuelta a España",
    "itzulia": "{} Tour of the Basque Country",
}


class Wikipedia(object):
    """What the other free sites don't keep, like the overall after each stage.

    Written by hand, usually within the hour after the finish: top 10 of each
    stage and of the overall, and the winners of the classifications. The most
    combative rider of each stage can take until the next day.
    """

    def __init__(self, competition: Competition):
        self.race = RACES[competition.race].format(competition.year)
        self.number_of_stages = competition.number_of_stages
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

    def combative(self, stage: int) -> Optional[RaceResult]:
        """None if it says that the stage had no award."""
        for (header, *rows) in self._tables("Combativity award"):
            for row in rows:
                rider = row[header.index("Combativity award")] if row[0] == str(stage) else ""
                if "award" in rider:  # "no award", "Not awarded"
                    return None
                if re.search(r"\w", rider):
                    return RaceResult(rider, "", 1)
        raise IncompleteResultsException(
            "Wikipedia doesn't have the most combative rider of stage {} yet.".format(stage))

    def mountain_stages(self) -> list[int]:
        """The ones in the mountains, high or medium, that aren't time trials."""
        for (header, *rows) in self._tables("Type"):
            # The type has two columns with the same title: a picture and its name.
            column = len(header) - 1 - header[::-1].index("Type")
            types = {int(row[0]): row[column].lower() for row in rows if row[0].isdigit() and row[column]}
            if len(types) == self.number_of_stages:
                return [stage for stage, name in types.items() if "mountain" in name and "trial" not in name]
        raise IncompleteResultsException("Wikipedia doesn't have the type of every stage.")

    def _tables(self, title: str):
        """The tables of the race's page with that column: the text of each row's cells, titles first."""
        for table in self._page(self.race).css("table.wikitable"):
            grid = self._grid(table)
            if grid and title in grid[0]:
                yield grid

    @classmethod
    def _grid(cls, table) -> list[list[str]]:
        """A cell that takes several rows or columns, like the leader of three stages, is in all of them."""
        lines = table.css("tr")
        grid: list[dict[int, str]] = [{} for _ in lines]
        for top, line in enumerate(lines):
            left = 0
            for cell in line.css("th, td"):
                while left in grid[top]:
                    left += 1
                width, height = (int(cell.attributes.get(span) or 1) for span in ("colspan", "rowspan"))
                for row in grid[top:top + height]:
                    row.update({column: cls._name(cell) for column in range(left, left + width)})
                left += width
        columns = max((column + 1 for row in grid for column in row), default=0)
        return [[row.get(column, "") for column in range(columns)] for row in grid]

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
        """(caption in lowercase, rows) of every top 10.

        They are in pages of their own, or in the race's one if it's a short race.
        """
        links = self._page(self.race).css('a[href*="_Stage_"]')
        titles = {re.sub("#.*", "", link.attributes["title"]) for link in links if link.attributes.get("title")}
        pages = [title for title in sorted(titles)
                 if re.fullmatch(re.escape(self.race) + r", Stage \d+ to Stage \d+", title)]
        for title in pages or [self.race]:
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
        """"Olav Kooij" of "<flag> Olav Kooij (NED)[a]"."""
        return re.sub(r"[(\[].*", "", cell.text().replace("\xa0", " ").strip(), flags=re.DOTALL).strip()

    def _page(self, title: str) -> LexborHTMLParser:
        if title not in self.pages:
            try:
                self.pages[title] = self._read(title)
            except IncompleteResultsException as error:
                # Kept too: several things are looked for in the same page, and
                # a site that is down can take a minute to say so.
                self.pages[title] = error
        if isinstance(self.pages[title], IncompleteResultsException):
            raise self.pages[title]
        return self.pages[title]

    @staticmethod
    def _read(title: str) -> LexborHTMLParser:
        answer = read(API, {"action": "parse", "page": title, "prop": "text", "redirects": 1,
                            "format": "json", "formatversion": 2}).json()
        if "parse" not in answer:
            raise IncompleteResultsException(
                'Wikipedia has no page "{}". Nothing was written.'.format(title))
        return LexborHTMLParser(answer["parse"]["text"])

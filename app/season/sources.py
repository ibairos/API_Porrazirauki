"""The teams and riders of a season, from three free sites that need no account.

* CQ Ranking has the teams, and the riders of each one with their country.
* The UCI has the official name of the teams. It takes until the season starts
  to publish them all, and CQ Ranking has them months before.
* Wikidata has the accents of many names, which CQ Ranking leaves out, and
  photos that can be shown anywhere if their author is credited.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass

from app.database.repository.exception import IncompleteResultsException
from app.results.cq_ranking import CQ_RANKING, cq_page
from app.results.web import read
from app.season.countries import COUNTRIES

UCI_TEAMS = "https://www.uci.org/api/teams/ROA/{}"
DIVISIONS = ("WTT", "PRT", "PROT")  # WorldTeams and ProTeams, as each site calls them; the rest are smaller, or women's
WIKIDATA = "https://query.wikidata.org/sparql"
WIKIDATA_QUERY = """
SELECT ?cq ?photo ?es ?mul ?en WHERE {
  VALUES ?cq { %s }
  ?rider wdt:P1541 ?cq .
  OPTIONAL { ?rider wdt:P18 ?photo }
  OPTIONAL { ?rider rdfs:label ?es FILTER(LANG(?es) = "es") }
  OPTIONAL { ?rider rdfs:label ?mul FILTER(LANG(?mul) = "mul") }
  OPTIONAL { ?rider rdfs:label ?en FILTER(LANG(?en) = "en") }
}"""
BATCH = 100  # with all the riders at once Wikidata gives up
PAUSE = 1  # second between two pages of the same site: nobody is in a hurry


@dataclass
class RosterRider:
    cq_id: str
    name: str  # as in CQ Ranking: "DEL TORO ROMERO Isaac"
    country: str | None
    label: str | None = None  # as in Wikidata: "Isaac del Toro"
    photo: str | None = None

    @property
    def link(self) -> str:
        return "{}rider.asp?riderid={}".format(CQ_RANKING, self.cq_id)


@dataclass
class RosterTeam:
    names: tuple[str, ...]  # the one of CQ Ranking, and the official one, all in capitals
    link: str
    riders: list[RosterRider]
    before: tuple[str, ...] = ()  # what it was called last year in CQ Ranking


def read_teams(year: int) -> list[RosterTeam]:
    """A team that only the UCI has comes without riders."""
    official, usual, top = _uci_teams(year), *_cq_teams(year)
    if not top:
        raise IncompleteResultsException("CQ Ranking has no teams for {} yet. Nothing was written.".format(year))
    teams = []
    for code in sorted({*official, *top}):
        link = "team.asp?year={}&teamcode={}".format(year, code)
        page = cq_page(link)
        before = page.css('a[href*="team.asp?year={}&"]'.format(year - 1))  # "2026 « Soudal - Quick Step"
        teams.append(RosterTeam(tuple(names[code] for names in (usual, official) if code in names), CQ_RANKING + link,
                                _roster(page), tuple(team.text(strip=True).split("«")[-1].strip() for team in before)))
        time.sleep(PAUSE)
    return teams


def add_names_and_photos(riders: list[RosterRider]) -> None:
    by_id = {rider.cq_id: rider for rider in riders}
    ids = sorted(by_id)
    for start in range(0, len(ids), BATCH):
        query = WIKIDATA_QUERY % " ".join('"{}"'.format(cq_id) for cq_id in ids[start:start + BATCH])
        answer = read(WIKIDATA, params={"query": query, "format": "json"}).json()
        for row in answer["results"]["bindings"]:
            rider = by_id[row["cq"]["value"]]
            label = row.get("es") or row.get("mul") or row.get("en")
            rider.label = rider.label or (label["value"] if label else None)
            rider.photo = rider.photo or (_small(row["photo"]["value"]) if "photo" in row else None)
        time.sleep(PAUSE)


def _cq_teams(year: int) -> tuple[dict[str, str], set[str]]:
    """The name of every team by its code, and the codes of the two first divisions."""
    names, top = {}, set()
    for team in cq_page("searchTeams.asp", form={"listYears": year}).css('a[href*="team.asp?year={}&"]'.format(year)):
        code = team.attributes["href"].split("teamcode=")[1]
        names[code] = " ".join(team.text().split())
        if any(cell.text(strip=True) in DIVISIONS for cell in team.parent.parent.css("td")):
            top.add(code)
    return names, top


def _uci_teams(year: int) -> dict[str, str]:
    """The official names, by code."""
    teams, page = [], 1
    while True:
        answer = read(UCI_TEAMS.format(year), params={"page": page}).json()
        teams += answer["items"]
        if not answer["items"] or len(teams) >= answer["totalItems"]:
            return {team["teamCode"]: team["teamName"] for team in teams if team["categoryName"] in DIVISIONS}
        page += 1


def _roster(page) -> list[RosterRider]:
    riders = []
    for line in page.css("tr"):
        rider, flag = line.css_first('a[href*="rider.asp"]'), line.css_first('img[src*="/flags/"]')
        if rider and flag:
            riders.append(RosterRider(
                re.search(r"riderid=(\d+)", rider.attributes["href"])[1], rider.text(strip=True),
                COUNTRIES.get(flag.attributes["title"])))
    return riders


def _small(photo: str) -> str | None:
    """The same photo, 120 pixels wide: the original can be of 20 MB."""
    small = photo.replace("http://", "https://") + "?width=120"
    return small if len(small) <= 300 else None  # what fits in riders.img

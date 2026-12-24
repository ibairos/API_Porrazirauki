"""What a season adds to the database, decided before anything is written."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from itertools import takewhile

from app.model import Rider
from app.results.riders import alike, words
from app.season.sources import RosterRider, RosterTeam

# These photos don't load in other sites since 2026.
DEAD_PHOTOS = "procyclingstats.com"


@dataclass
class GameTeam:
    """A team of the database, which has one for every year."""
    year: int
    name: str
    synonyms: list[str]
    link: str | None = None

    def is_called(self, names: tuple[str, ...]) -> bool:
        return not {words(name) for name in names}.isdisjoint(words(name) for name in (self.name, *self.synonyms))


@dataclass
class SeasonPlan:
    year: int
    teams: list[GameTeam] = field(default_factory=list)
    riders: list[Rider] = field(default_factory=list)
    photos: list[tuple[Rider, str]] = field(default_factory=list)
    known_teams: int = 0
    known_riders: int = 0
    missing_teams: list[str] = field(default_factory=list)  # last year's that aren't in the list
    # What the tool can't decide. Nothing is written for these.
    checks: list[str] = field(default_factory=list)


def plan_season(year: int, rosters: list[RosterTeam], teams: list[GameTeam], riders: list[Rider],
                synonyms: dict[int, list[str]]) -> SeasonPlan:
    plan = SeasonPlan(year)
    _plan_teams(plan, rosters, teams)
    # A rider who changes teams in the middle of the season is in both.
    people = list({rider.cq_id: rider for team in rosters for rider in team.riders}.values())
    _plan_riders(plan, people, riders, synonyms)
    return plan


def game_name(person: RosterRider) -> str:
    """"DEL TORO ROMERO Isaac" -> "Isaac DEL TORO ROMERO", or as Wikidata has it, with its accents."""
    parts = person.name.split()
    surname = list(takewhile(str.isupper, parts))
    if len(surname) == len(parts):
        surname.pop()
    if person.label and alike(words(person.label), words(person.name)):
        capitals = words(" ".join(surname))
        return " ".join(part.upper() if words(part) <= capitals else part for part in person.label.split())
    return " ".join(parts[len(surname):] + surname)


def _plan_teams(plan: SeasonPlan, rosters: list[RosterTeam], teams: list[GameTeam]) -> None:
    for roster in rosters:
        if any(team.year == plan.year and team.is_called(roster.names) for team in teams):
            plan.known_teams += 1
        else:
            # The same spelling as last year, unless the sponsors changed.
            before = next((team for team in teams if team.is_called(roster.names)),
                          GameTeam(plan.year - 1, roster.names[0], []))
            plan.teams.append(GameTeam(plan.year, before.name, before.synonyms, roster.link))
        if not roster.riders:
            plan.checks.append("{}: CQ Ranking doesn't have its riders yet.".format(roster.names[0]))
    plan.missing_teams = [team.name for team in teams if team.year == plan.year - 1
                          and not any(team.is_called(roster.names) for roster in rosters)]


def _plan_riders(plan: SeasonPlan, people: list[RosterRider], riders: list[Rider],
                 synonyms: dict[int, list[str]]) -> None:
    own = [(rider, words(rider.name)) for rider in riders]
    others = [(rider, words(name)) for rider in riders for name in synonyms.get(rider.rider_name_id, [])]
    found: dict[int, RosterRider] = {}
    # The surest way first, so that nobody takes a rider who is somebody else.
    for names, matches in ((own, frozenset.__eq__), (others, frozenset.__eq__), (own + others, alike)):
        options = {person.cq_id: _best(person, names, matches, found) for person in people}
        claims = Counter(rider.rider_id for some in options.values() for rider in some)
        for person in people:
            some = options[person.cq_id]
            if len(some) == 1 and claims[some[0].rider_id] == 1 and _same_country(some[0], person):
                found[some[0].rider_id] = person
            elif some:
                plan.checks.append(_doubt(person, some))
        people = [person for person in people if not options[person.cq_id]]

    plan.known_riders = len(found)
    plan.photos = [(rider, found[rider.rider_id].photo) for rider in riders if rider.rider_id in found
                   and found[rider.rider_id].photo and (not rider.img or DEAD_PHOTOS in rider.img)]
    repeated = Counter(words(game_name(person)) for person in people)
    for person in people:
        name = game_name(person)
        similar = [rider for rider in riders if rider.rider_id not in found and _same_country(rider, person)
                   and _may_be_a_nickname(rider.name, name)]
        if similar:
            plan.checks.append(_doubt(person, similar))
        elif repeated[words(name)] > 1:
            plan.checks.append("{} ({}): two new riders have this name.".format(person.name, person.country))
        elif not person.country:
            plan.checks.append("{}: the country isn't in app/season/countries.py.".format(person.name))
        else:
            plan.riders.append(Rider(None, name, None, None, None, None, person.country, person.photo, person.link))


def _best(person: RosterRider, names: list[tuple[Rider, frozenset[str]]], matches, found: dict) -> list[Rider]:
    """The free riders with most words in common, from the same country if there are any."""
    wanted = {words(name) for name in (person.name, person.label) if name}
    common = Counter()
    some = {}
    for rider, known in names:
        for name in wanted:
            if rider.rider_id not in found and matches(known, name):
                some[rider.rider_id] = rider
                common[rider.rider_id] = max(common[rider.rider_id], len(known & name))
    some = {i: rider for i, rider in some.items() if _same_country(rider, person)} or some
    return [rider for i, rider in some.items() if common[i] == max(common[j] for j in some)]


def _same_country(rider: Rider, person: RosterRider) -> bool:
    return not rider.country or rider.country == person.country or (
        rider.country == "Basque Country" and person.country in ("Spain", "France"))


def _may_be_a_nickname(one: str, other: str) -> bool:
    """"Josh KENCH" and "Joshua KENCH": the same surname and first letter."""
    (surname, initial), (other_surname, other_initial) = _surname_and_initial(one), _surname_and_initial(other)
    return initial == other_initial and any(len(word) > 3 for word in surname & other_surname)


def _surname_and_initial(name: str) -> tuple[frozenset[str], frozenset[str]]:
    first = [part for part in name.split() if not part.isupper()]
    return words(" ".join(part for part in name.split() if part.isupper())), words(first[0][0] if first else "")


def _doubt(person: RosterRider, riders: list[Rider]) -> str:
    return "{} ({}) can be {}.".format(person.name, person.country, " or ".join(
        "{} ({})".format(rider.name, rider.country) for rider in riders))

"""What a season changes in the database, decided before anything is written.

It can be run as often as you like. Riders are recognized by their number in
CQ Ranking and teams by their code, so a name that changes doesn't bring them
in twice. A name only counts the first time, for whoever has no number yet.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field, replace
from itertools import takewhile

from app.model import Rider
from app.results.cq_ranking import CQ_RANKING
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
    link: str | None = None  # in CQ Ranking, with its code
    name_id: int | None = None

    def is_called(self, names: tuple[str, ...]) -> bool:
        return not {words(name) for name in names}.isdisjoint(words(name) for name in (self.name, *self.synonyms))


@dataclass
class SeasonPlan:
    year: int
    teams: list[GameTeam] = field(default_factory=list)
    changed_teams: list[tuple[GameTeam, GameTeam]] = field(default_factory=list)  # as they are, and as they'll be
    riders: list[Rider] = field(default_factory=list)
    recognized: list[tuple[Rider, RosterRider]] = field(default_factory=list)  # who get their number now
    photos: list[tuple[Rider, str]] = field(default_factory=list)
    countries: list[tuple[Rider, str]] = field(default_factory=list)

    # Only to tell the admin.
    known_teams: int = 0
    known_riders: int = 0
    before: dict[str, str] = field(default_factory=dict)  # last year's name of the teams that changed it, by link
    missing_teams: list[str] = field(default_factory=list)  # last year's that nobody continues
    gone_teams: list[str] = field(default_factory=list)  # brought by an earlier run, and not in the lists any more
    # What the tool can't decide. Nothing is written for these.
    checks: list[str] = field(default_factory=list)

    @property
    def changes(self) -> bool:
        return any((self.teams, self.changed_teams, self.riders, self.recognized, self.photos, self.countries))


def plan_season(year: int, rosters: list[RosterTeam], teams: list[GameTeam], riders: list[Rider],
                synonyms: dict[int, list[str]], cq_ids: dict[str, int]) -> SeasonPlan:
    """``cq_ids``: the riders.id of everybody who already has a number in CQ Ranking."""
    plan = SeasonPlan(year)
    _plan_teams(plan, rosters, teams)
    # A rider who changes teams in the middle of the season is in both.
    people = list({rider.cq_id: rider for team in rosters for rider in team.riders}.values())
    _plan_riders(plan, people, riders, synonyms, cq_ids)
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


def same_name(rider: Rider, person: RosterRider) -> bool:
    return words(rider.name) in _names(person)


def _plan_teams(plan: SeasonPlan, rosters: list[RosterTeam], teams: list[GameTeam]) -> None:
    ours, last_year = ([team for team in teams if team.year == year] for year in (plan.year, plan.year - 1))
    links = {roster.link for roster in rosters}
    found = []
    for roster in rosters:
        # The same spelling as last year, unless the sponsors changed.
        same = next((team for team in last_year if team.is_called(roster.names)), GameTeam(0, roster.names[0], []))
        team = next((team for team in ours if team.link == roster.link), None) or next(
            (team for team in ours if team.link not in links and team not in found and team.is_called(roster.names)),
            None)
        if not team:
            plan.teams.append(GameTeam(plan.year, same.name, same.synonyms, roster.link))
        else:
            found.append(team)
            after = replace(team, link=roster.link)
            if not team.is_called(roster.names):
                # The lists that say the old name have to keep working.
                synonyms = dict.fromkeys((*team.synonyms, *same.synonyms, team.name))
                after = replace(after, name=same.name, synonyms=list(synonyms))
            if after != team:
                plan.changed_teams.append((team, after))
        if not roster.riders:
            plan.checks.append("{}: CQ Ranking doesn't have its riders yet.".format(roster.names[0]))
    plan.known_teams = len(found)
    plan.gone_teams = [team.name for team in ours if team not in found and (team.link or "").startswith(CQ_RANKING)]
    for team in last_year:
        if not any(team.is_called(roster.names) for roster in rosters):
            heir = next((roster for roster in rosters if team.is_called(roster.before)), None)
            if heir:
                plan.before[heir.link] = team.name
            else:
                plan.missing_teams.append(team.name)


def _plan_riders(plan: SeasonPlan, people: list[RosterRider], riders: list[Rider],
                 synonyms: dict[int, list[str]], cq_ids: dict[str, int]) -> None:
    found = {cq_ids[person.cq_id]: person for person in people if person.cq_id in cq_ids}
    people = [person for person in people if person.cq_id not in cq_ids]

    def synonyms_of(some: list[Rider]) -> list[tuple[Rider, frozenset[str]]]:
        return [(rider, words(name)) for rider in some for name in synonyms.get(rider.rider_name_id, [])]

    named = [(rider, words(rider.name)) for rider in riders]
    # Whoever has another number is somebody else, unless a synonym says otherwise.
    numbered = set(cq_ids.values())
    own = [(rider, name) for rider, name in named if rider.rider_id not in numbered]
    free = [rider for rider, _ in own]
    # The surest way first, so that nobody takes a rider who is somebody else. The country has to be the same (True),
    # but not with a synonym, as that is how the admin settles a doubt.
    ways = ((own, frozenset.__eq__, True), (synonyms_of(riders), frozenset.__eq__, False),
            (own + synonyms_of(free), alike, True))
    while True:
        sure, doubts = _recognize(people, ways, found)
        if not sure:
            break
        # Each one found leaves fewer options for the rest. Without looking again, the next run would decide more.
        found.update((rider.rider_id, person) for rider, person in sure)
        plan.recognized += sure
        done = {person.cq_id for _, person in sure}
        people = [person for person in people if person.cq_id not in done]

    plan.checks += [_doubt(person, some) for person, some in doubts]
    people = [person for person in people if person not in [doubtful for doubtful, _ in doubts]]
    plan.known_riders = len(found)
    plan.photos = [(rider, found[rider.rider_id].photo) for rider in riders if rider.rider_id in found
                   and found[rider.rider_id].photo and (not rider.img or DEAD_PHOTOS in rider.img)]
    plan.countries = [(rider, found[rider.rider_id].country) for rider in riders if rider.rider_id in found
                      and found[rider.rider_id].country not in (None, rider.country)
                      and rider.country != "Basque Country"]
    repeated = Counter(words(game_name(person)) for person in people)
    for person in people:
        name = game_name(person)
        # Two riders can't have the same name in the game: a list of names couldn't tell them apart.
        similar = [rider for rider, known in named if known == words(name)] or [
            rider for rider in free if rider.rider_id not in found and _same_country(rider, person)
            and _may_be_a_nickname(rider.name, name)]
        if similar:
            plan.checks.append(_doubt(person, similar))
        elif repeated[words(name)] > 1:
            plan.checks.append("{} ({}): two new riders have this name.".format(person.name, person.country))
        elif not person.country:
            plan.checks.append("{}: the country isn't in app/season/countries.py.".format(person.name))
        else:
            plan.riders.append(Rider(None, name, None, None, None, None, person.country, person.photo, person.link))


def _recognize(people: list[RosterRider], ways, found: dict[int, RosterRider]) \
        -> tuple[list[tuple[Rider, RosterRider]], list[tuple[RosterRider, list[Rider]]]]:
    """Who is who for sure in the first way that finds anybody. If none does, everyone who can be somebody."""
    doubts = {}
    for names, matches, by_country in ways:
        options = [(person, some) for person in people if (some := _best(person, names, matches, found))]
        claims = Counter(rider.rider_id for person, some in options for rider in some
                         if not by_country or _same_country(rider, person))
        sure = [(some[0], person) for person, some in options if len(some) == 1 and claims[some[0].rider_id] == 1
                and (not by_country or _same_country(some[0], person))]
        if sure:
            return sure, []
        for person, some in options:
            doubts.setdefault(person.cq_id, (person, some))
    return [], list(doubts.values())


def _best(person: RosterRider, names: list[tuple[Rider, frozenset[str]]], matches, found: dict) -> list[Rider]:
    """The free riders with most words in common, from the same country if there are any."""
    common = Counter()
    some = {}
    called = _names(person)
    for rider, known in names:
        for name in called:
            if rider.rider_id not in found and matches(known, name):
                some[rider.rider_id] = rider
                common[rider.rider_id] = max(common[rider.rider_id], len(known & name))
    some = {i: rider for i, rider in some.items() if _same_country(rider, person)} or some
    return [rider for i, rider in some.items() if common[i] == max(common[j] for j in some)]


def _names(person: RosterRider) -> set[frozenset[str]]:
    return {words(name) for name in (person.name, person.label) if name}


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

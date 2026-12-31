"""The teams and riders of a new season: reading them, and above all when not to touch anything.

A rider created twice, or taken for another one, is hard to notice and to undo,
so every doubt has to end in the list for the admin. And it runs many times in
a season, so whatever it brought once can't come again under another name.
"""
from types import SimpleNamespace

import pytest

from app.database.repository.exception import IncompleteResultsException
from app.model import Rider
from app.results import cq_ranking
from app.season import __main__ as tool, sources
from app.season.plan import GameTeam, SeasonPlan, game_name, plan_season
from app.season.repository import SeasonRepository
from app.season.sources import RosterRider, RosterTeam, add_names_and_photos, read_teams
from tests.memory_db import request_db

COMMONS = "https://commons.wikimedia.org/wiki/Special:FilePath/"


# ---- reading the sites ----------------------------------------------------

@pytest.fixture
def site(monkeypatch):
    """The whole internet: address (and page) -> content. Remembers what was asked to Wikidata."""
    pages = {"asked": []}

    def read(url, params=None, form=None):
        if url == sources.WIKIDATA:
            pages["asked"].append(params["query"])
        if url.endswith("searchTeams.asp"):
            url += str(form["listYears"])
        content = pages[(url, params["page"]) if params and "page" in params else url]
        return SimpleNamespace(text=content, json=lambda: content)

    monkeypatch.setattr(sources, "read", read)
    monkeypatch.setattr(cq_ranking, "read", read)
    monkeypatch.setattr(sources, "PAUSE", 0)
    return pages


def uci(*teams, total):
    return {"totalItems": total, "items": [
        {"teamName": name, "teamCode": code, "categoryName": category} for name, code, category in teams]}


def cq_list(*teams):
    return "<table><tr><td>Teams</td></tr>{}</table>".format("".join(
        '<tr><td align="right">2027</td><td>{0}</td><td><a href="team.asp?year=2027&amp;teamcode={0}">{1}</a></td>'
        '<td align="left">{2}</td><td><a href="http://its.own/site">URL</a></td></tr>'.format(*team) for team in teams))


def cq_team(*riders, before=""):
    return "{}<table><tr><th>Name</th></tr>{}</table>".format(before and (
        '<a href="team.asp?year=2026&amp;teamcode=OLD"><font class="x">2026 « {} </font></a>'.format(before)), "".join(
            '<tr><td><img src="/common/flags/{0}.gif" title="{0}"></td><td><a href=rider.asp?riderid={1}>{2}</a></td>'
            '<td><a href="http://twitter.com/x"><img src="../../images/IconTwitter.png"></a></td></tr>'.format(*rider)
            for rider in riders))


def test_the_teams_of_the_two_first_divisions_with_their_riders(site):
    site[cq_ranking.CQ_RANKING + "searchTeams.asp2027"] = cq_list(
        ("SML", "Small Team", "CONT"), ("PRO", "Pro Team", "PROT"), ("BIG", "Big  - Team", "WTT"),
        ("UP", "Going Up", "CONT"))
    url = sources.UCI_TEAMS.format(2027)
    site[(url, 1)] = uci(("SMALL TEAM", "SML", "CTM"), ("BIG - TEAM", "BIG", "WTT"), ("GOING UP", "UP", "PRT"), total=5)
    site[(url, 2)] = uci(("ONLY HERE", "UCI", "PRT"), ("WOMEN", "WOM", "WTW"), total=5)
    link = cq_ranking.CQ_RANKING + "team.asp?year=2027&teamcode="
    site[link + "BIG"] = cq_team(("ESP", 7, "AYUSO PESQUERA Juan"), ("XXX", 8, "DOE John"), before="Big - Name")
    site[link + "PRO"] = site[link + "UCI"] = site[link + "UP"] = cq_team()

    teams = read_teams(2027)

    assert teams == [
        RosterTeam(("Big - Team", "BIG - TEAM"), link + "BIG", [
            RosterRider("7", "AYUSO PESQUERA Juan", "Spain"), RosterRider("8", "DOE John", None)], ("Big - Name",)),
        RosterTeam(("Pro Team",), link + "PRO", []),  # the UCI doesn't have it yet
        RosterTeam(("ONLY HERE",), link + "UCI", []),
        RosterTeam(("Going Up", "GOING UP"), link + "UP", [])]
    assert teams[0].riders[0].link == cq_ranking.CQ_RANKING + "rider.asp?riderid=7"


def test_a_season_without_teams_yet_is_refused(site):
    """Also when it's CQ Ranking that fails: with the official names alone, every team would change its name."""
    site[(sources.UCI_TEAMS.format(2031), 1)] = uci(("BIG - TEAM", "BIG", "WTT"), total=1)
    site[cq_ranking.CQ_RANKING + "searchTeams.asp2031"] = cq_list()
    with pytest.raises(IncompleteResultsException, match="no teams for 2031"):
        read_teams(2031)


def test_names_and_photos_are_asked_in_batches(site, monkeypatch):
    def row(cq_id, **values):
        return {key: {"value": value} for key, value in {"cq": cq_id, **values}.items()}

    monkeypatch.setattr(sources, "BATCH", 2)
    photo = "http://commons.wikimedia.org/wiki/Special:FilePath/{}.jpg"
    # The same answer for both batches, and nothing about rider 3.
    site[sources.WIKIDATA] = {"results": {"bindings": [
        row("1", mul="Juan Ayuso", en="J. Ayuso", photo=photo.format("One")), row("1", photo=photo.format("Two")),
        row("2", photo=photo.format("x" * 300))]}}
    riders = [RosterRider(cq_id, "X Y", "Spain") for cq_id in ("1", "2", "3")]

    add_names_and_photos(riders)

    assert len(site["asked"]) == 2
    assert '"1" "2"' in site["asked"][0] and '"3"' in site["asked"][1]
    assert [(rider.label, rider.photo) for rider in riders] == [
        ("Juan Ayuso", COMMONS + "One.jpg?width=120"), (None, None), (None, None)]


# ---- names ----------------------------------------------------------------

@pytest.mark.parametrize("name, label, expected", [
    ("POGACAR Tadej", "Tadej Pogačar", "Tadej POGAČAR"),
    ("DEL TORO ROMERO Isaac", "Isaac del Toro", "Isaac DEL TORO"),
    ("LAENGEN Vegard Stake", "Vegard Stake Laengen", "Vegard Stake LAENGEN"),
    ("VAN DER POEL Mathieu", None, "Mathieu VAN DER POEL"),
    ("DUNBAR Edward", "Eddie Dunbar", "Edward DUNBAR"),  # CQ Ranking wouldn't find him again
    ("LI Xiao", "李晓", "Xiao LI"),
    ("WANG J", None, "J WANG"),
])
def test_the_name_in_the_game(name, label, expected):
    assert game_name(RosterRider("1", name, "Spain", label)) == expected


# ---- riders ---------------------------------------------------------------

def person(cq_id, name, country="Spain", label=None, photo=None):
    return RosterRider(str(cq_id), name, country, label, photo)


def plan_of(*people, game=(), synonyms=None, cq_ids=None):
    """``game``: (name, country, photo) of the riders there are, with ids from 0 and names from 100."""
    riders = [Rider(i, name, None, None, None, None, country, img, "", rider_name_id=100 + i)
              for i, (name, country, img) in enumerate(game)]
    return plan_season(2027, [RosterTeam(("Team",), "link", list(people))], [], riders, synonyms or {}, cq_ids or {})


def test_a_new_rider():
    plan = plan_of(
        person(7, "AYUSO PESQUERA Juan", label="Juan Ayuso", photo="photo"), person(8, "DOE John", "Ireland"))

    assert [(r.name, r.country, r.img, r.link[-10:]) for r in plan.riders] == [
        ("Juan AYUSO", "Spain", "photo", "?riderid=7"), ("John DOE", "Ireland", None, "?riderid=8")]
    assert (plan.known_riders, plan.checks, plan.photos) == (0, [], [])


@pytest.mark.parametrize("name, country, label", [
    ("AYUSO Juan", "Spain", None),
    ("AYUSO PESQUERA Juan", "Spain", None),
    ("PESQUERA J.", "Spain", "Juan Ayuso"),     # only Wikidata has the usual name
    ("AYUSO Juanito", "Spain", None),           # a synonym
    ("AYUSO PESQUERA Juanito", "Spain", None),
])
def test_a_rider_who_is_already_there(name, country, label):
    plan = plan_of(person(7, name, country, label), game=[("Juan AYUSO", "Spain", "")],
                   synonyms={100: ["Juanito AYUSO"]})
    assert (plan.known_riders, plan.riders, plan.checks) == (1, [], [])
    assert [(rider.name, who.cq_id) for rider, who in plan.recognized] == [("Juan AYUSO", "7")]


def test_a_rider_with_a_number_is_that_one_whatever_the_name():
    plan = plan_of(person(7, "SOMETHING Else"), person(8, "AYUSO Juan", "Italy"),
                   game=[("Juan AYUSO", "Spain", ""), ("John DOE", "Italy", "")], cq_ids={"7": 0, "8": 1},
                   synonyms={101: ["Something ELSE"]})
    assert plan.known_riders == 2
    assert not plan.recognized + plan.riders + plan.checks + plan.countries


@pytest.mark.parametrize("name", ["KENCH Joshua", "KENCH RUIZ Josh"])
def test_who_has_another_number_is_another_rider(name):
    """Without a number these would be a likely nickname, and the same rider."""
    plan = plan_of(person(9, name), game=[("Josh KENCH", "Spain", "")], cq_ids={"5": 0})
    assert [rider.link[-1] for rider in plan.riders] == ["9"]
    assert not plan.recognized + plan.checks


def test_a_namesake_needs_another_name_in_the_game():
    plan = plan_of(person(5, "AYUSO Juan"), person(9, "AYUSO Juan"),
                   game=[("Juan AYUSO", "Spain", "")], cq_ids={"5": 0})
    assert plan.checks == ["AYUSO Juan (Spain) can be Juan AYUSO (Spain)."]
    assert not plan.recognized + plan.riders


def test_a_synonym_gives_a_rider_another_number():
    """What the admin does when CQ Ranking has the same rider again with another one."""
    plan = plan_of(person(9, "NEWNAME Juan"), game=[("Juan AYUSO", "Spain", "")], cq_ids={"5": 0},
                   synonyms={100: ["Juan NEWNAME"]})
    assert [(rider.name, who.cq_id) for rider, who in plan.recognized] == [("Juan AYUSO", "9")]
    assert not plan.riders + plan.checks


def test_a_new_nationality():
    plan = plan_of(
        person(1, "ONE Ana", "Italy"), person(2, "TWO Bea", "Italy"), person(3, "THREE Cleo", None),
        person(4, "FOUR Dana"),
        game=[("Ana ONE", "Spain", ""), ("Bea TWO", "Basque Country", ""), ("Cleo THREE", "Spain", ""),
              ("Dana FOUR", "", "")],
        cq_ids={"1": 0, "2": 1, "3": 2})
    # Dana had none, and gets it as soon as she is recognized. Later would leave work for the next run.
    assert [(rider.name, country) for rider, country in plan.countries] == [
        ("Ana ONE", "Italy"), ("Dana FOUR", "Spain")]


def test_basques_have_the_nationality_of_their_passport():
    plan = plan_of(person(1, "LANDA MEANA Mikel"), person(2, "ALAPHILIPPE Bixente", "France"),
                   game=[("Mikel LANDA", "Basque Country", ""), ("Bixente ALAPHILIPPE", "Basque Country", "")])
    assert (plan.known_riders, plan.checks) == (2, [])


@pytest.mark.parametrize("people, game, doubt", [
    # Two in the season for one in the game, and the other way around.
    ([("GARCIA LOPEZ Samuel", "Spain"), ("GARCIA RUIZ Samuel", "Spain")], [("Samuel GARCIA", "Spain")],
     "GARCIA LOPEZ Samuel (Spain) can be Samuel GARCIA (Spain)."),
    ([("GARCIA LOPEZ David", "Spain")], [("David GARCIA", "Spain"), ("David LOPEZ", "Spain")],
     "GARCIA LOPEZ David (Spain) can be David GARCIA (Spain) or David LOPEZ (Spain)."),
    # The names match, but the country doesn't.
    ([("RAMIREZ TORRES Mateo Pablo", "Ecuador")], [("Pablo TORRES", "Spain")],
     "RAMIREZ TORRES Mateo Pablo (Ecuador) can be Pablo TORRES (Spain)."),
    ([("GARCIA Samuel", "Colombia")], [("Samuel GARCIA", "Spain")],
     "GARCIA Samuel (Colombia) can be Samuel GARCIA (Spain)."),
    # Likely the same one with a nickname.
    ([("KENCH Joshua", "New Zealand")], [("Josh KENCH", "New Zealand")],
     "KENCH Joshua (New Zealand) can be Josh KENCH (New Zealand)."),
    ([("DOE John", "Spain"), ("DOE John", "Spain")], [], "DOE John (Spain): two new riders have this name."),
    ([("DOE John", None)], [], "DOE John: the country isn't in app/season/countries.py."),
])
def test_a_doubt_is_for_the_admin(people, game, doubt):
    plan = plan_of(*(person(i, *one, photo="photo") for i, one in enumerate(people)),
                   game=[(*one, "") for one in game])
    assert doubt in plan.checks
    assert (plan.riders, plan.photos, plan.known_riders) == ([], [], 0)


@pytest.mark.parametrize("name, country, game", [
    ("GARCIA LOPEZ David", "Spain", [("David GARCIA", "Spain", ""), ("David LOPEZ", "Spain", "")]),  # two could be him
    ("GARCIA Samuel", "Colombia", [("Samuel GARCIA", "Spain", "")]),  # he has another nationality now
    ("GARCIA LOPEZ Samuel", "Colombia", [("Samuel GARCIA", "Spain", "")]),
    ("KENCH Joshua", "Spain", [("Josh KENCH", "Spain", "")]),  # a nickname
])
def test_what_the_admin_does_settles_the_doubt(name, country, game):
    who = person(7, name, country)
    usual_name = game_name(who)
    assert len(plan_of(who, game=game).checks) == 1

    same_rider = plan_of(who, game=game, synonyms={100: [usual_name]})
    assert [rider.rider_id for rider, _ in same_rider.recognized] == [0]
    assert [new for _, new in same_rider.countries] == ([] if country == "Spain" else [country])
    another_rider = plan_of(who, game=[*game, (usual_name, country, "")])
    assert [rider.rider_id for rider, _ in another_rider.recognized] == [len(game)]
    for plan in (same_rider, another_rider):
        assert not plan.checks + plan.riders


def test_the_best_match_wins():
    plan = plan_of(
        # Not a doubt, though both can be Pablo: only one has his nationality.
        person(1, "TORRES ARIAS Pablo"), person(2, "RAMIREZ TORRES Mateo Pablo", "Ecuador"),
        person(3, "SEVILLA LOPEZ Diego Pablo"),
        person(4, "GARCIA RUIZ Ana", "Italy"),
        person(5, "KENCH Joshua", "Spain"),  # another surname like that, in another country
        game=[("Pablo TORRES", "Spain", ""), ("Diego LOPEZ", "Spain", ""), ("Diego Pablo SEVILLA", "Spain", ""),
              ("Ana GARCIA", "Spain", ""), ("Ana RUIZ", "Italy", ""), ("Josh KENCH", "New Zealand", "")])
    assert plan.checks == []
    assert plan.known_riders == 3
    assert [rider.name for rider in plan.riders] == ["Mateo Pablo RAMIREZ TORRES", "Joshua KENCH"]


def test_only_missing_and_dead_photos_are_replaced():
    names = ("ONE Ana", "TWO Bea", "THREE Cleo", "FOUR Dana")
    plan = plan_of(*(person(i, name, photo="new") for i, name in enumerate(names)), person(9, "FIVE Eva"), game=[
        ("Ana ONE", "Spain", None), ("Bea TWO", "Spain", "https://www.procyclingstats.com/images/x.jpeg"),
        ("Cleo THREE", "Spain", "https://my/own.jpg"), ("Dana FOUR", "Spain", ""), ("Eva FIVE", "Spain", None)])
    assert [(rider.name, photo) for rider, photo in plan.photos] == [
        ("Ana ONE", "new"), ("Bea TWO", "new"), ("Dana FOUR", "new")]


def test_a_rider_in_two_teams_is_one():
    rosters = [RosterTeam((name,), "link", [person(7, "DOE John")]) for name in ("Reds", "Blues")]
    assert len(plan_season(2027, rosters, [], [], {}, {}).riders) == 1


# ---- teams ----------------------------------------------------------------

def test_teams_keep_the_spelling_and_synonyms_of_last_year():
    rider = [person(7, "DOE John")]
    plan = plan_season(2027, [
        RosterTeam(("Decathlon - CMA CMG", "DECATHLON CMA CGM"), "d", rider),  # one of the two has it right
        RosterTeam(("Bahrain Victorious", "BAHRAIN - VICTORIOUS"), "b", rider),
        RosterTeam(("New - Name", "NEW NAME"), "n", rider),
        RosterTeam(("Already - There", "ALREADY THERE"), "a", rider),
        RosterTeam(("NO RIDERS",), "r", []),
    ], [
        GameTeam(2026, "Decathlon CMA CGM", []), GameTeam(2026, "Bahrain - Victorious", ["BV", "Bahrain Victorious"]),
        GameTeam(2026, "Old Name", []), GameTeam(2026, "Already There", []), GameTeam(2027, "Already There", []),
        GameTeam(2027, "Made By Hand", []),
    ], [], {}, {})

    assert plan.teams == [
        GameTeam(2027, "Decathlon CMA CGM", [], "d"),
        GameTeam(2027, "Bahrain - Victorious", ["BV", "Bahrain Victorious"], "b"),
        GameTeam(2027, "New - Name", [], "n"), GameTeam(2027, "NO RIDERS", [], "r")]
    assert plan.changed_teams == [
        (GameTeam(2027, "Already There", []), GameTeam(2027, "Already There", [], "a"))]  # its code, from now on
    assert plan.known_teams == 1
    assert plan.missing_teams == ["Old Name"]
    assert plan.gone_teams == []  # the one made by hand isn't its business
    assert plan.checks == ["NO RIDERS: CQ Ranking doesn't have its riders yet."]


CQ = cq_ranking.CQ_RANKING


@pytest.mark.parametrize("before, names, after", [
    # The same code with another name. Lists of riders may still say the old one.
    (GameTeam(2027, "Reds", ["R"], CQ + "r", 5), ("Greens", "GREENS"),
     GameTeam(2027, "Greens", ["R", "Reds"], CQ + "r", 5)),
    # Back to last year's, with its spelling and synonyms.
    (GameTeam(2027, "Reds", [], CQ + "r", 5), ("The - Blues",),
     GameTeam(2027, "The Blues", ["B", "Reds"], CQ + "r", 5)),
    # Another code for the same name.
    (GameTeam(2027, "Reds", [], CQ + "x", 5), ("Reds",), GameTeam(2027, "Reds", [], CQ + "r", 5)),
    # Written in another way, or with the old name as the official one: nothing to do.
    (GameTeam(2027, "Team Reds", [], CQ + "r", 5), ("REDS - Team",), None),
    (GameTeam(2027, "Reds", [], CQ + "r", 5), ("Greens", "REDS"), None),
    (GameTeam(2027, "Reds", ["Greens"], CQ + "r", 5), ("Greens",), None),
])
def test_a_team_that_changes(before, names, after):
    plan = plan_season(2027, [RosterTeam(names, CQ + "r", [person(7, "DOE John")])],
                       [before, GameTeam(2026, "The Blues", ["B"])], [], {}, {})
    assert plan.changed_teams == ([(before, after)] if after else [])
    assert (plan.teams, plan.known_teams, plan.gone_teams) == ([], 1, [])


def test_two_teams_that_swap_their_names_are_still_two():
    ours = [GameTeam(2027, "Reds", [], CQ + "r", 5), GameTeam(2027, "Blues", [], CQ + "b", 6)]
    plan = plan_season(2027, [RosterTeam(("Blues",), CQ + "r", []), RosterTeam(("Reds",), CQ + "b", [])],
                       ours, [], {}, {})
    assert [(before.name_id, after.name) for before, after in plan.changed_teams] == [(5, "Blues"), (6, "Reds")]
    assert plan.teams == []


def test_a_team_that_takes_the_name_of_another_is_a_new_one():
    plan = plan_season(2027, [RosterTeam(("Reds",), CQ + "b", []), RosterTeam(("Greens",), CQ + "r", [])],
                       [GameTeam(2027, "Reds", [], CQ + "r", 5)], [], {}, {})
    assert [(before.name, after.name) for before, after in plan.changed_teams] == [("Reds", "Greens")]
    assert plan.teams == [GameTeam(2027, "Reds", [], CQ + "b")]


def test_two_teams_are_never_the_same_one_of_the_game():
    plan = plan_season(2027, [RosterTeam(("Reds", "A"), CQ + "a", []), RosterTeam(("Reds", "B"), CQ + "b", [])],
                       [GameTeam(2027, "Reds", [], None, 5)], [], {}, {})
    assert [after.link for _, after in plan.changed_teams] == [CQ + "a"]
    assert [team.link for team in plan.teams] == [CQ + "b"]


def test_what_became_of_the_teams_of_last_year_and_of_an_earlier_run():
    plan = plan_season(2027, [
        RosterTeam(("New Name",), CQ + "n", [], ("Old - Name",)), RosterTeam(("Same",), CQ + "s", [], ("Same",)),
    ], [GameTeam(2026, "Old Name", []), GameTeam(2026, "Same", []), GameTeam(2026, "Folded", []),
        GameTeam(2027, "Never Started", [], CQ + "x")], [], {}, {})
    assert plan.before == {CQ + "n": "Old Name"}
    assert (plan.missing_teams, plan.gone_teams) == (["Folded"], ["Never Started"])
    assert plan.changed_teams == []


# ---- time after time -------------------------------------------------------

TABLES = """
CREATE TABLE rider_names (id INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE rider_name_synonyms (id INTEGER PRIMARY KEY, synonym TEXT, preferred_name_id INT);
CREATE TABLE riders (id INTEGER PRIMARY KEY, rider_name_id INT, country TEXT, img TEXT, link TEXT, cq_id INT UNIQUE);
CREATE TABLE team_names (id INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE team_name_synonyms (id INTEGER PRIMARY KEY, synonym TEXT, preferred_name_id INT);
CREATE TABLE teams (id INTEGER PRIMARY KEY, team_name_id INT, year INT, img TEXT, link TEXT);

INSERT INTO rider_names VALUES (11, 'Juan AYUSO'), (12, 'Mikel LANDA');
INSERT INTO riders (id, rider_name_id, country, link) VALUES
  (1, 11, 'Spain', 'pcs/ayuso'), (2, 12, 'Basque Country', 'pcs/landa');
INSERT INTO team_names VALUES (21, 'Visma | Lease a Bike'), (22, 'Kern Pharma'), (23, 'Kern Pharma');
INSERT INTO team_name_synonyms VALUES (1, 'Visma', 21);
INSERT INTO teams (id, team_name_id, year) VALUES (31, 21, 2026), (32, 22, 2026), (33, 23, 2025);
"""


@pytest.fixture
def database(mocker):
    with request_db(mocker, TABLES) as database:
        yield database


def everything(database):
    return {table: [tuple(row) for row in database.execute("SELECT * FROM {} ORDER BY id".format(table))]
            for table in ("riders", "rider_names", "teams", "team_names", "team_name_synonyms")}


def names_in(database):
    """(number, name, country) of the riders, and (name, synonyms) of the teams of 2027."""
    def rows(sql):
        return [tuple(row) for row in database.execute(sql)]

    return (
        rows("SELECT cq_id, name, country FROM riders JOIN rider_names ON rider_names.id=rider_name_id ORDER BY 1"),
        rows("SELECT name, (SELECT GROUP_CONCAT(synonym) FROM team_name_synonyms WHERE preferred_name_id=team_names.id)"
             " FROM teams JOIN team_names ON team_names.id=team_name_id WHERE year=2027 ORDER BY teams.id"))


def season_run(mocker, *rosters, apply=True) -> SeasonPlan:
    mocker.patch.object(tool, "read_teams", return_value=list(rosters))
    mocker.patch.object(tool, "add_names_and_photos")
    return tool.run(2027, apply)


AYUSO, LANDA = person(7, "AYUSO PESQUERA Juan"), person(8, "LANDA MEANA Mikel", photo="landa")
DECEMBER = (
    RosterTeam(("Lease a Bike",), CQ + "team.asp?teamcode=V", [
        AYUSO, person(9, "DOE John", "Ireland", photo="photo")]),)
JANUARY = (
    RosterTeam(("Visma - Lease a Bike", "LEASE"), CQ + "team.asp?teamcode=V", [
        AYUSO, person(9, "DOE SMITH Johnny", "Great Britain", photo="another"), person(10, "NEW Ana", "Italy")]),
    RosterTeam(("Movistar",), CQ + "team.asp?teamcode=M", [LANDA]))
JULY = (RosterTeam(("Fjord Bikes",), CQ + "team.asp?teamcode=V", [AYUSO]),  # another sponsor
        RosterTeam(("Movistar",), CQ + "team.asp?teamcode=MOV", [LANDA]))  # another code


def test_a_second_run_finds_nothing_to_do(mocker, database):
    first = season_run(mocker, *DECEMBER)
    assert first.changes
    saved = everything(database)
    assert names_in(database) == (
        [(None, "Mikel LANDA", "Basque Country"), (7, "Juan AYUSO", "Spain"), (9, "John DOE", "Ireland")],
        [("Lease a Bike", None)])
    assert (3, 13, "Ireland", "photo", CQ + "rider.asp?riderid=9", 9) in saved["riders"]

    second = season_run(mocker, *DECEMBER)
    assert not second.changes
    assert (second.known_teams, second.known_riders, second.checks) == (1, 2, [])
    assert everything(database) == saved


def test_a_later_run_only_brings_what_is_new(mocker, database):
    season_run(mocker, *DECEMBER)
    later = season_run(mocker, *JANUARY)

    assert ([team.name for team in later.teams], [rider.name for rider in later.riders]) == (["Movistar"], ["Ana NEW"])
    assert names_in(database) == (
        [(7, "Juan AYUSO", "Spain"), (8, "Mikel LANDA", "Basque Country"),
         (9, "John DOE", "Great Britain"), (10, "Ana NEW", "Italy")],
        [("Visma | Lease a Bike", "Visma,Lease a Bike"), ("Movistar", None)])
    saved = everything(database)
    assert (2, 12, "Basque Country", "landa", "pcs/landa", 8) in saved["riders"]  # its link stays
    assert not season_run(mocker, *JANUARY).changes
    assert everything(database) == saved

    season_run(mocker, *JULY)
    assert names_in(database)[1] == [
        ("Fjord Bikes", "Visma,Lease a Bike,Visma | Lease a Bike"), ("Movistar", None)]
    now = everything(database)
    assert [team[-1][-3:] for team in now["teams"][-2:]] == ["e=V", "MOV"]
    assert (now["riders"], now["rider_names"]) == (saved["riders"], saved["rider_names"])  # who left is still there
    # The ones of other years are the same as always.
    assert now["teams"][:3] == [(31, 21, 2026, None, None), (32, 22, 2026, None, None), (33, 23, 2025, None, None)]
    assert now["team_names"][:3] == [(21, "Visma | Lease a Bike"), (22, "Kern Pharma"), (23, "Kern Pharma")]
    assert not season_run(mocker, *JULY).changes


def test_a_run_that_fails_halfway_leaves_nothing(mocker, database):
    season_run(mocker, *DECEMBER)
    saved = everything(database)
    # By then the new team and its riders are in, but for what comes last.
    mocker.patch.object(SeasonRepository, "_add_synonyms", side_effect=[None, RuntimeError("no more")])
    with pytest.raises(RuntimeError):
        season_run(mocker, *JANUARY)
    assert everything(database) == saved


def test_without_apply_nothing_is_written(mocker, database):
    saved = everything(database)
    assert season_run(mocker, *JANUARY, apply=False).changes
    assert everything(database) == saved


# ---- the command ----------------------------------------------------------

@pytest.fixture
def command(mocker):
    """The command without internet or database. Returns the repository that writes."""
    mocker.patch.object(tool, "read_teams", return_value=[RosterTeam(("Reds",), "link", [person(7, "DOE John")])])
    mocker.patch.object(tool, "add_names_and_photos")
    mocker.patch.object(tool, "transaction")
    riders = mocker.patch.object(tool, "RiderRepository", autospec=True).return_value
    riders.get_all_rider_entities.return_value, riders.get_synonyms.return_value = [], {}
    season = mocker.patch.object(tool, "SeasonRepository", autospec=True).return_value
    season.get_teams.return_value, season.get_cq_ids.return_value = [], {}

    def run(*arguments):
        mocker.patch("sys.argv", ["season", *arguments])
        tool.main()
        return season
    return run


def test_it_only_shows_what_it_would_do(command, capsys):
    command("2027").save.assert_not_called()
    shown = capsys.readouterr().out
    assert "John DOE, Spain (no photo)" in shown and "Reds" in shown and "Nothing was written" in shown


def test_it_writes_when_asked_to(command, capsys):
    season = command("2027", "--apply")
    season.get_teams.assert_called_once_with(2027)
    assert [rider.name for rider in season.save.call_args.args[0].riders] == ["John DOE"]
    assert "Saved." in capsys.readouterr().out


def test_it_says_so_when_there_is_nothing_new(command, capsys):
    season = command("2027")
    capsys.readouterr()
    season.get_teams.return_value = [GameTeam(2027, "Reds", [], "link")]
    season.get_cq_ids.return_value = {"7": 1}
    command("2027", "--apply")
    shown = capsys.readouterr().out
    assert "1 teams and 1 riders" in shown and "up to date" in shown and "Saved" not in shown


def test_it_shows_everything_that_changes(capsys):
    ayuso = Rider(1, "Juan AYUSO", None, None, None, None, "Spain", None, "")
    tool.show(SeasonPlan(
        2027, teams=[GameTeam(2027, "Soudal", ["SOQ"], "s"), GameTeam(2027, "New", [], "n")],
        before={"s": "Quick-Step"},
        changed_teams=[(GameTeam(2027, "Bike", []), GameTeam(2027, "Visma", ["Bike"])),
                       (GameTeam(2027, "Reds", []), GameTeam(2027, "Reds", [], "r"))],
        recognized=[(ayuso, person(7, "AYUSO Juan")), (ayuso, person(7, "AYUSO PESQUERA Juan"))],
        photos=[(ayuso, "photo")], countries=[(ayuso, "Italy")], missing_teams=["Kern"], gone_teams=["Folded"],
        checks=["A doubt."]))
    shown = capsys.readouterr().out
    for text in ("Soudal = SOQ (before: Quick-Step)\n", "  New\n", "Bike -> Visma\n", "Reds: only its link\n",
                 "their number in CQ Ranking: 2\n", "isn't the same: 1\n  Juan AYUSO = AYUSO PESQUERA Juan\n",
                 "without one that works: 1\n", "Juan AYUSO: Spain -> Italy\n",
                 "nobody continues, or not yet: 1\n  Kern\n", "They stay as they are: 1\n  Folded\n",
                 "To check by hand", "A doubt.\n", "add the name as a synonym"):
        assert text in shown
    assert "New riders" not in shown and "up to date" not in shown


def test_a_site_that_is_down_stops_it_with_the_reason(command):
    tool.read_teams.side_effect = IncompleteResultsException("Could not read it")
    with pytest.raises(SystemExit, match="Could not read it"):
        command("2027", "--apply")

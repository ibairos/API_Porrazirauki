"""The teams and riders of a new season: reading them, and above all when not to touch anything.

A rider created twice, or taken for another one, is hard to notice and to undo,
so every doubt has to end in the list for the admin.
"""
from types import SimpleNamespace

import pytest

from app.database.repository.exception import IncompleteResultsException
from app.model import Rider
from app.results import cq_ranking
from app.season import __main__ as tool, sources
from app.season.plan import GameTeam, game_name, plan_season
from app.season.sources import RosterRider, RosterTeam, add_names_and_photos, read_teams

COMMONS = "https://commons.wikimedia.org/wiki/Special:FilePath/"


# ---- reading the sites ----------------------------------------------------

@pytest.fixture
def site(monkeypatch):
    """The whole internet: address (and page) -> content. Remembers what was asked to Wikidata."""
    pages = {"asked": []}

    def read(url, params=None):
        if url == sources.WIKIDATA:
            pages["asked"].append(params["query"])
        content = pages[(url, params["page"]) if params and "page" in params else url]
        return SimpleNamespace(text=content, json=lambda: content)

    monkeypatch.setattr(sources, "read", read)
    monkeypatch.setattr(cq_ranking, "read", read)
    monkeypatch.setattr(sources, "PAUSE", 0)
    return pages


def uci(*teams, total):
    return {"totalItems": total, "items": [
        {"teamName": name, "teamCode": code, "categoryName": category} for name, code, category in teams]}


def cq_team(title, *riders):
    return "<title>CQ Ranking - {}</title><table><tr><th>Name</th></tr>{}</table>".format(title, "".join(
        '<tr><td><img src="/common/flags/{0}.gif" title="{0}"></td><td><a href=rider.asp?riderid={1}>{2}</a></td>'
        '<td><a href="http://twitter.com/x"><img src="../../images/IconTwitter.png"></a></td></tr>'.format(*rider)
        for rider in riders))


def test_the_teams_of_the_two_first_divisions_with_their_riders(site):
    url = sources.UCI_TEAMS.format(2027)
    site[(url, 1)] = uci(("SMALL TEAM", "SML", "CTM"), ("BIG - TEAM", "BIG", "WTT"), total=4)
    site[(url, 2)] = uci(("PRO TEAM", "PRO", "PRT"), ("WOMEN", "WOM", "WTW"), total=4)
    link = cq_ranking.CQ_RANKING + "team.asp?year=2027&teamcode="
    site[link + "BIG"] = cq_team("Big  - Team - 2027", ("ESP", 7, "AYUSO PESQUERA Juan"), ("XXX", 8, "DOE John"))
    site[link + "PRO"] = cq_team("")

    teams = read_teams(2027)

    assert teams == [
        RosterTeam(("Big - Team", "BIG - TEAM"), link + "BIG", [
            RosterRider("7", "AYUSO PESQUERA Juan", "Spain"), RosterRider("8", "DOE John", None)]),
        RosterTeam(("PRO TEAM",), link + "PRO", [])]
    assert teams[0].riders[0].link == cq_ranking.CQ_RANKING + "rider.asp?riderid=7"


def test_a_season_without_teams_yet_is_refused(site):
    site[(sources.UCI_TEAMS.format(2031), 1)] = uci(total=0)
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


def plan_of(*people, game=(), synonyms=None):
    """``game``: (name, country, photo) of the riders there are, with ids from 0 and names from 100."""
    riders = [Rider(i, name, None, None, None, None, country, img, "", rider_name_id=100 + i)
              for i, (name, country, img) in enumerate(game)]
    return plan_season(2027, [RosterTeam(("Team",), "link", list(people))], [], riders, synonyms or {})


def test_a_new_rider():
    plan = plan_of(person(7, "AYUSO PESQUERA Juan", label="Juan Ayuso", photo="photo"), person(8, "DOE John", "Ireland"))

    assert [(r.name, r.country, r.img, r.link[-10:]) for r in plan.riders] == [
        ("Juan AYUSO", "Spain", "photo", "?riderid=7"), ("John DOE", "Ireland", None, "?riderid=8")]
    assert (plan.known_riders, plan.checks, plan.photos) == (0, [], [])


@pytest.mark.parametrize("name, country, label", [
    ("AYUSO Juan", "Spain", None),
    ("AYUSO PESQUERA Juan", "Spain", None),
    ("PESQUERA J.", "Spain", "Juan Ayuso"),     # only Wikidata has the usual name
    ("AYUSO Juanito", "Spain", None),           # a synonym
])
def test_a_rider_who_is_already_there(name, country, label):
    plan = plan_of(person(7, name, country, label), game=[("Juan AYUSO", "Spain", "")],
                   synonyms={100: ["Juanito AYUSO"]})
    assert (plan.known_riders, plan.riders, plan.checks) == (1, [], [])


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


def test_the_best_match_wins():
    plan = plan_of(
        person(1, "TORRES Pablo"), person(2, "RAMIREZ TORRES Mateo Pablo", "Ecuador"),  # not a doubt: Pablo is taken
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
    assert len(plan_season(2027, rosters, [], [], {}).riders) == 1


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
    ], [], {})

    assert plan.teams == [
        GameTeam(2027, "Decathlon CMA CGM", [], "d"),
        GameTeam(2027, "Bahrain - Victorious", ["BV", "Bahrain Victorious"], "b"),
        GameTeam(2027, "New - Name", [], "n"), GameTeam(2027, "NO RIDERS", [], "r")]
    assert plan.known_teams == 1
    assert plan.missing_teams == ["Old Name"]
    assert plan.checks == ["NO RIDERS: CQ Ranking doesn't have its riders yet."]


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
    season.get_teams.return_value = []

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
    season.get_teams.assert_called_once_with(2026, 2027)
    assert [rider.name for rider in season.save.call_args.args[0].riders] == ["John DOE"]
    assert "Saved." in capsys.readouterr().out


def test_a_site_that_is_down_stops_it_with_the_reason(command):
    tool.read_teams.side_effect = IncompleteResultsException("Could not read it")
    with pytest.raises(SystemExit, match="Could not read it"):
        command("2027", "--apply")

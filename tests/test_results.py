"""Where the results come from: reading each site, and above all when not to.

The sites are replaced by small made-up copies with the same structure. The
worst thing a source can do is to return the standings of a race that isn't
over, as they look perfectly valid, so most of the tests are about that.
"""
from types import SimpleNamespace

import pytest
import requests

from app.common.rules import ONE_DAY
from app.database.repository.exception import IncompleteResultsException, RiderNotFoundException
from app.model import Competition, Rider
from app.results import (AsoResults, GiroResults, IndependentResults, ItzuliaResults, RcsOneDayResults, RiderFinder, giro,
                         cq_ranking, aso, itzulia, rcs, results_source, web, wikipedia)


def race(code, name="Race", stages=3):
    return Competition(name, 2026, "STARTED", code, stages, "", "")


def names(results):
    return [(result.position, result.name) for result in results]


@pytest.fixture
def site(monkeypatch):
    """The whole internet: address (and page, in Wikipedia) -> content."""
    pages = {}

    def read(url, params=None, form=None):
        content = pages.get((params or {}).get("page", url))
        if content is None:
            raise IncompleteResultsException("Could not read " + url)
        return SimpleNamespace(content=content, text=content, json=lambda: content)

    for module in (aso, giro, cq_ranking, wikipedia, itzulia, rcs):
        monkeypatch.setattr(module, "read", read)
    return pages


# ---- RiderFinder ----------------------------------------------------------

def finder(*riders, synonyms=None, others=()):
    """``riders`` are in the game's race, with ids from 0; ``others`` only known."""
    everyone = [Rider(i, name, "Team", 1, 0, i, "Spain", "", "", rider_name_id=100 + i)
                for i, name in enumerate((*riders, *others))]
    return RiderFinder(everyone[:len(riders)], synonyms or {}, everyone)


@pytest.mark.parametrize("game, source", [
    ("Tadej POGAČAR", "POGACAR Tadej"),                      # order and accents
    ("Søren WÆRENSKJOLD", "Soren WAERENSKJOLD"),             # letters that aren't an accent
    ("Isaac DEL TORO", "DEL TORO ROMERO Isaac"),             # a second surname
    ("Juan Pedro LÓPEZ", "Juan LOPEZ"),                      # a middle name
    ("Ben O'CONNOR", "Ben O’Connor"),                        # apostrophes
    ("Embret SVESTAD-BÅRDSENG", "SVESTAD-BAARDSENG Embret"),
])
def test_a_rider_is_found_however_the_site_writes_the_name(game, source):
    assert finder("Another RIDER", game).find(source).name == game


def test_the_same_name_wins_over_a_longer_one():
    assert finder("Simon Philip YATES", "Simon YATES").find("Simon YATES").rider_id == 1


def test_a_synonym_finds_the_rider():
    riders = finder("Eddie DUNBAR", synonyms={100: ["Edward DUNBAR"]})
    assert riders.find("DUNBAR Edward").name == "Eddie DUNBAR"


@pytest.mark.parametrize("name", [
    "VAN ASBROECK Tom",     # although it's also a (wrong) synonym of a rider of the game
    "VAN ASBROECK Thomas",  # a synonym of the right one
    "Simon YATES",          # although Simon Philip YATES rides it
])
def test_a_rider_who_is_not_in_the_game_is_nobody_else(name):
    riders = finder("Cian UIJTDEBROEKS", "Simon Philip YATES", others=["Tom VAN ASBROECK", "Simon YATES"],
                    synonyms={100: ["Tom Van ASBROECK"], 102: ["Thomas VAN ASBROECK"]})
    assert riders.find(name) is None


def test_the_riders_of_the_game_win_over_the_others():
    riders = finder("Eddie DUNBAR", "Rodrigo ÁLVAREZ", others=["Edward DUNBAR SMITH", "Rodrigo ALVAREZ", "Ed DUNBAR"],
                    synonyms={100: ["Edward DUNBAR"], 104: ["Edward DUNBAR"]})
    assert riders.find("Rodrigo ALVAREZ").rider_id == 1  # the same name
    assert riders.find("Edward DUNBAR").rider_id == 0    # the same synonym


def test_a_name_like_that_of_a_rider_who_is_not_in_the_game_is_refused():
    with pytest.raises(RiderNotFoundException, match="not found by name: Juan GARCÍA"):
        finder("Simon YATES", others=["Juan GARCÍA PÉREZ"]).find("Juan GARCÍA")


@pytest.mark.parametrize("name, problem", [
    ("Adam YATES", "not found by name: Adam YATES"),
    ("YATES", "not found by name: YATES"),  # one word in common isn't enough
    ("Juan GARCÍA", "can be Juan GARCÍA PÉREZ or Juan GARCÍA SANZ"),
])
def test_a_name_of_nobody_or_of_two_riders_is_refused(name, problem):
    with pytest.raises(RiderNotFoundException, match=problem):
        finder("Simon YATES", "Juan GARCÍA PÉREZ", "Juan GARCÍA SANZ").find(name)


# ---- Tour and Vuelta ------------------------------------------------------

ASO = "https://site/api/rankingType-2026-{}"


def aso_file(**rankings):
    """Ana and Bea ride for Reds; Cleo and Dana for Blues. rankings: ite=[("Ana", 1), ...]"""
    team = {"Ana": "t1", "Bea": "t1", "Cleo": "t2", "Dana": "t2"}
    entries = [{"_bind": "team-2026", "_id": "t1", "name": "Reds"}, {"_bind": "team-2026", "_id": "t2", "name": "Blues"}]
    entries += [{"_bind": "allCompetitors-2026", "_id": name, "firstname": name, "lastname": "RIDER",
                 "$team": "team-2026:" + team[name]} for name in team]
    # Taken along the way, with the same type and before the finish.
    entries.append({"type": "ite", "types": ["S"], "rankings": [{"$rider": "all:Dana", "bib": 4, "position": 1}]})
    for kind, rows in rankings.items():
        entries.append({"type": kind, "types": ["N", "A"], "rankings": [
            # Teams classifications have a rider of the team in each row.
            {"$rider": "all:" + name, "bib": 1, "position": position} for name, position in rows]})
    return entries


EVERYONE = [("Cleo", 1), ("Ana", 2), ("Dana", 3), ("Bea", 4)]


@pytest.fixture
def tour(site):
    site[ASO.format(1)] = aso_file(ite=EVERYONE, itg=EVERYONE)
    return AsoResults(race("tour_de_france_2026"), "site")


def test_aso_stage_is_read_in_order_without_the_riders_who_abandoned(site, tour):
    site[ASO.format(2)] = aso_file(ite=[("Bea", 2), ("Dana", -1), ("Ana", 1), ("Cleo", 3)],
                                   itg=[("Ana", 1), ("Cleo", 2), ("Bea", 3)])
    assert names(tour.stage(2)) == [(1, "Ana RIDER"), (2, "Bea RIDER"), (3, "Cleo RIDER")]
    assert names(tour.overall(2)) == [(1, "Ana RIDER"), (2, "Cleo RIDER"), (3, "Bea RIDER")]


@pytest.mark.parametrize("rankings", [
    {},
    {"ite": [("Ana", 1), ("Bea", 2)], "itg": [("Bea", 1), ("Ana", 2)]},  # two still on the road
])
def test_aso_stage_that_is_not_over_is_refused(site, tour, rankings):
    site[ASO.format(2)] = aso_file(**rankings)
    for read in (tour.stage, tour.overall):
        with pytest.raises(IncompleteResultsException, match="in stage 2: it isn't over yet"):
            read(2)


def test_aso_overall_can_be_behind_the_stage_and_is_refused_too(site, tour):
    site[ASO.format(2)] = aso_file(ite=EVERYONE, itg=EVERYONE[:3])
    assert len(tour.stage(2)) == 4
    with pytest.raises(IncompleteResultsException, match="3 of the 4 riders of the overall"):
        tour.overall(2)


def test_aso_stage_after_a_cancelled_one_counts_the_riders_of_the_one_before(site, tour):
    site[ASO.format(2)] = aso_file()
    site[ASO.format(3)] = aso_file(ite=EVERYONE[:3], itg=EVERYONE[:3])
    with pytest.raises(IncompleteResultsException, match="3 of the 4 riders in stage 3"):
        tour.stage(3)


def test_aso_year_or_stage_without_data_is_refused(site):
    site[ASO.format(1)] = ""  # what it answers
    with pytest.raises(IncompleteResultsException, match="0 of the 0 riders"):
        AsoResults(race("tour_de_france_2026"), "site").stage(1)


def test_aso_team_time_trial_gives_each_rider_the_position_of_the_team(site):
    site[ASO.format(1)] = aso_file(ttt=[("Cleo", 1), ("Ana", 2)], itg=EVERYONE)
    source = AsoResults(race("tour_de_france_2026"), "site")
    assert names(source.team_time_trial(1)) == [
        (1, "Cleo RIDER"), (1, "Dana RIDER"), (2, "Ana RIDER"), (2, "Bea RIDER")]
    assert names(source.overall(1)) == [(p, n + " RIDER") for n, p in EVERYONE]


def test_aso_team_time_trial_that_is_not_over_is_refused(site):
    site[ASO.format(1)] = aso_file(ttt=[("Cleo", 1)], itg=[("Cleo", 1), ("Dana", 2)])
    with pytest.raises(IncompleteResultsException, match="1 of the 2 teams"):
        AsoResults(race("tour_de_france_2026"), "site").team_time_trial(1)


def test_aso_final_classifications(site, tour):
    site[ASO.format(2)] = aso_file(ite=EVERYONE, itg=EVERYONE)
    site[ASO.format(3)] = aso_file(ite=EVERYONE, itg=EVERYONE, ipg=[("Ana", 1)], img=[("Bea", 1)],
                                   ijg=[("Dana", 1)], etg=[("Ana", 1), ("Cleo", 2)])
    assert names(tour.final_overall())[0] == (1, "Cleo RIDER")
    assert [names(read()) for read in (tour.final_points, tour.final_mountains, tour.final_youth)] == [
        [(1, "Ana RIDER")], [(1, "Bea RIDER")], [(1, "Dana RIDER")]]
    assert [rider.name for rider in tour.final_team()] == ["Ana RIDER", "Bea RIDER"]


def test_aso_final_classifications_wait_for_the_last_stage(site, tour):
    site[ASO.format(2)] = aso_file(ite=EVERYONE, itg=EVERYONE)
    site[ASO.format(3)] = aso_file(ite=EVERYONE[:1], ipg=[("Ana", 1)])
    with pytest.raises(IncompleteResultsException, match="1 of the 4 riders in stage 3"):
        tour.final_points()


# ---- Giro -----------------------------------------------------------------

def giro_table(name, riders):
    return '<div class="js-tab-classifica-{}">{}</div>'.format(name, "".join(
        '<div class="line-table"><span class="position">{}</span><span class="name">{}</span>'
        '<span class="surname">RIDER</span><span class="team">{}</span></div>'.format(
            position, rider, "Reds" if rider in ("Ana", "Bea") else "Blues")
        for position, rider in enumerate(riders, start=1)))


def giro_stage(stage, finished, withdrawn=0, year=2026):
    return ('<a class="stage-data">Stage1 <b>08/05/{y}</b></a><a class="stage-data">Stage{s} <b>09/05/{y}</b></a>{t}'
            '<div class="js-tab-ritirati-tappa">{w}</div>').format(
        y=year, s=stage, t=giro_table("ORARR", finished), w='<div class="line-table"></div>' * withdrawn)


def giro_general(stage, **tables):
    return '<a href="{}di-tappa/{}/">Stage</a>'.format(giro.SITE, stage) + "".join(
        giro_table(name, riders) for name, riders in tables.items())


@pytest.fixture
def giro_site(site, monkeypatch):
    monkeypatch.setattr(giro, "FIRST_STAGE_RIDERS", 4)
    for stage, riders in ((1, "Ana Bea Cleo Dana"), (2, "Bea Ana Cleo"), (3, "Cleo Bea Ana")):
        site[giro.SITE + "di-tappa/{}/".format(stage)] = giro_stage(stage, riders.split(), withdrawn=stage == 2)
    site[giro.SITE] = giro_general(3, CLGEN=["Ana", "Bea", "Cleo"], CLPUNGEN=["Bea"], CLGPMGEN=["Cleo"],
                                   CLGENGIO=["Ana"], CLSQAGEN=["Bea"])
    return site


def giro_results():
    return GiroResults(race("giro_d_italia_2026"))


def test_giro_stage_and_overall(giro_site):
    assert names(giro_results().stage(2)) == [(1, "Bea RIDER"), (2, "Ana RIDER"), (3, "Cleo RIDER")]
    assert names(giro_results().overall(3)) == [(1, "Ana RIDER"), (2, "Bea RIDER"), (3, "Cleo RIDER")]


@pytest.mark.parametrize("page, problem", [
    (giro_stage(2, ["Bea"], withdrawn=1), "2 of the 4 riders in stage 2: it isn't over yet"),
    (giro_stage(2, []), "0 of the 4 riders"),
    (giro_stage(2, ["Bea", "Ana", "Cleo", "Dana"], year=2025), "doesn't have stage 2 of 2026"),
    ("<html>Error</html>", "doesn't have stage 2 of 2026"),
])
def test_giro_stage_that_is_not_over_or_of_another_year_is_refused(giro_site, page, problem):
    giro_site[giro.SITE + "di-tappa/2/"] = page
    with pytest.raises(IncompleteResultsException, match=problem):
        giro_results().stage(2)


def test_giro_overall_of_an_earlier_stage_does_not_use_the_current_one(giro_site):
    add_wikipedia(giro_site, "2026 Giro d'Italia")
    assert names(giro_results().overall(1)) == [(1, "Dana Rider"), (2, "Ana Rider")]


def test_giro_overall_behind_the_stage_is_refused(giro_site):
    giro_site[giro.SITE] = giro_general(3, CLGEN=["Ana", "Bea"])
    with pytest.raises(IncompleteResultsException, match="has 2 of the 3 riders"):
        giro_results().overall(3)


def test_giro_final_classifications(giro_site):
    source = giro_results()
    assert names(source.final_overall())[0] == (1, "Ana RIDER")
    assert [names(read()) for read in (source.final_points, source.final_mountains, source.final_youth)] == [
        [(1, "Bea RIDER")], [(1, "Cleo RIDER")], [(1, "Ana RIDER")]]
    assert [rider.name for rider in source.final_team()] == ["Ana RIDER", "Bea RIDER"]


def test_giro_final_classifications_are_not_the_ones_of_an_earlier_stage(giro_site):
    giro_site[giro.SITE] = giro_general(2, CLGEN=["Ana", "Bea", "Cleo"], CLPUNGEN=["Bea"])
    for read in (giro_results().final_overall, giro_results().final_points):
        with pytest.raises(IncompleteResultsException, match="after stage 2 and not the final ones"):
            read()


# ---- the independent sites ------------------------------------------------

def add_wikipedia(site, title):
    def table(caption, *riders):
        return '<table class="wikitable"><caption>{}<sup>[1]</sup></caption><tr><th>Rank</th></tr>{}</table>'.format(
            caption, "".join("<tr><td>{}</td><td>{}\xa0<span>(ESP)</span></td><td>{}</td><td>+ 5</td></tr>".format(
                i, rider, team) for i, (rider, team) in enumerate(riders, start=1)))

    def winner(label, name, team):
        return '<tr><th class="infobox-data-a">{}</th><td class="infobox-data-b">{} (ESP)</td>' \
               '<td class="infobox-data-c">({})</td></tr>'.format(label, name, team)

    stages = title + ", Stage 1 to Stage 3"
    site[title] = {"parse": {"text": '<table class="infobox">{}{}</table><a title="{}" href="/wiki/x,_Stage_1_to_x"></a>'
                   .format(winner("Young rider", "Ana Rider", "Reds"), winner("Team", "Reds", ""), stages)}}
    site[stages] = {"parse": {"text":
                    table("Stage 1 result", ("Ana Rider", "Reds"), ("Cleo Rider", "Blues"))
                    + table("General classification after stage 1", ("Dana Rider", "Blues"), ("Ana Rider", "Reds"))
                    + table("Stage 10 result", ("Bea Rider", "Reds"))
                    + table("General classification after stage 2")}}


def cq_page(*rows):
    return "<table><tr><td></td><td>leader</td><td></td></tr>{}</table>".format("".join(
        '<tr><td></td><td>{}</td><td><a href="rider.asp?riderid=1">{}</a></td><td><a href="team.asp?x">Reds</a></td></tr>'
        .format(position, rider) for position, rider in rows))


@pytest.fixture
def cq(site):
    site[cq_ranking.CQ_RANKING + "RaceCal.asp?year=2026&month=8"] = (
        '<table><tr><td><a href="race.asp?raceid=9">Vuelta a Burgos</a><a href="tour.asp?tourid=8">stages</a></td></tr>'
        '<tr><td><a href="race.asp?raceid=1">Vuelta a España</a><a href="tour.asp?tourid=7">stages</a></td></tr></table>')
    site[cq_ranking.CQ_RANKING + "tour.asp?tourid=7"] = (
        '<a href="race.asp?raceid=1">General classification</a><a href="race.asp?raceid=3">Stage 10 : C - D</a>'
        '<a href="race.asp?raceid=2">Stage 1 : A - B</a><a href="race.asp?raceid=4">Stage 2 : B - C</a>')
    site[cq_ranking.CQ_RANKING + "race.asp?raceid=2"] = cq_page(("", "RIDER Cleo"), ("1.", "RIDER Ana"), ("2.", "RIDER Cleo"),
                                                                ("DNF", "RIDER Dana"))
    site[cq_ranking.CQ_RANKING + "race.asp?raceid=4"] = cq_page(("1.", "no result"))
    add_wikipedia(site, "2026 Vuelta a España")
    return IndependentResults(race("vuelta_a_espana_2026"))


def test_independent_stage_and_overall(cq):
    assert names(cq.stage(1)) == [(1, "RIDER Ana"), (2, "RIDER Cleo")]
    assert names(cq.overall(1)) == [(1, "Dana Rider"), (2, "Ana Rider")]


def test_independent_final_classifications(cq):
    assert names(cq.final_youth()) == [(1, "Ana Rider")]
    assert sorted(rider.name for rider in cq.final_team()) == ["Ana Rider", "Bea Rider"]


def test_independent_stage_without_a_result_is_empty_and_missing_pages_are_refused(cq):
    assert cq.stage(2) == []  # validate_results refuses it
    for read, problem in ((lambda: cq.stage(3), "doesn't have \"Stage 3"),
                          (lambda: cq.overall(2), "after stage 2 yet"),
                          (cq.final_points, "doesn't have \"Points"),
                          (lambda: cq.team_time_trial(1), "team time trials")):
        with pytest.raises(IncompleteResultsException, match=problem):
            read()


# ---- the most combative rider and the mountain stages ----------------------

def wikitable(*rows):
    """A table given by its cells. ("text", 2, 3) takes two columns and three rows."""
    def cell(content, tag):
        text, width, height = content if isinstance(content, tuple) else (content, 1, 1)
        return '<{0} colspan="{1}" rowspan="{2}">{3}</{0}>'.format(tag, width, height, text)
    return '<table class="wikitable">{}</table>'.format("".join(
        "<tr>{}</tr>".format("".join(cell(content, "td" if index else "th") for content in row))
        for index, row in enumerate(rows)))


def add_race_page(site, title, *tables):
    site[title] = {"parse": {"text": "".join(tables)}}


STAGES = wikitable(
    ("Stage", "Course", ("Type", 2, 1), "Winner"),
    ("1", "A", "<img>", "Team time trial", ""),
    ("2", "B", "<img>", "Medium-mountain stage", ""),
    ("3", "C", "<img>", "Mountain time trial", ""),
    ("", ("Rest day", 4, 1)),
    ("4", "D", "<img>", "High mountain stage", ""))
LEADERS = wikitable(
    ("Stage", "Winner", "General classification", "Combativity award"),
    ("1", "Reds", ("Ana Rider", 1, 3), "<i>no award</i>"),
    ("2", ("Bea Rider", 1, 2), "Cleo\xa0Rider<sup>[a]</sup>"),
    ("3", "Dana Rider"),
    ("4", "", "", ""),
    (("Final", 2, 1), "", ""))


@pytest.fixture
def wiki(site):
    add_race_page(site, "2026 Tour of the Basque Country", STAGES, LEADERS)
    return wikipedia.Wikipedia(race("itzulia_2026", stages=4))


def test_wikipedia_tells_the_most_combative_rider_of_each_stage(wiki):
    assert [wiki.combative(stage).name for stage in (2, 3)] == ["Cleo Rider", "Dana Rider"]
    assert wiki.combative(1) is None  # and this isn't the same as not knowing
    with pytest.raises(IncompleteResultsException, match="most combative rider of stage 4 yet"):
        wiki.combative(4)


def test_wikipedia_tells_the_mountain_stages(site, wiki):
    assert wiki.mountain_stages() == [2, 4]
    # A stage without a type yet: better none than some of them.
    add_race_page(site, "2026 Tour of the Basque Country", STAGES.replace("High mountain stage", ""))
    with pytest.raises(IncompleteResultsException, match="type of every stage"):
        wikipedia.Wikipedia(race("itzulia_2026", stages=4)).mountain_stages()


def test_wikipedia_has_the_top_tens_of_a_short_race_in_its_own_page(site):
    add_race_page(site, "2026 Tour of the Basque Country",
                  '<table class="wikitable"><caption>General classification after stage 2</caption>'
                  '<tr><td>1</td><td>Ana Rider</td><td>Reds</td></tr></table>')
    assert names(wikipedia.Wikipedia(race("itzulia_2026")).overall(2)) == [(1, "Ana Rider")]


def test_a_page_that_is_down_is_only_asked_for_once(monkeypatch):
    asked = []

    def down(url, params=None):
        asked.append(params["page"])
        raise IncompleteResultsException("down")

    monkeypatch.setattr(wikipedia, "read", down)
    wiki = wikipedia.Wikipedia(race("itzulia_2026"))
    for read in (lambda: wiki.combative(1), wiki.mountain_stages):
        with pytest.raises(IncompleteResultsException, match="down"):
            read()
    assert len(asked) == 1


def test_the_organizer_says_the_most_combative_rider_first_and_wikipedia_if_not(site, tour, giro_site):
    add_race_page(site, "2026 Tour de France", LEADERS)
    add_race_page(site, "2026 Giro d'Italia", LEADERS)
    site[ASO.format(2)] = aso_file(ice=[("Bea", 1)])
    site[ASO.format(3)] = aso_file()
    assert [tour.combative(stage).name for stage in (2, 3)] == ["Bea RIDER", "Dana Rider"]

    giro_site[giro.SITE + "di-tappa/2/"] += giro_table("CLCOM", ["Ana", "Bea"])
    assert [giro_results().combative(stage).name for stage in (2, 3)] == ["Ana RIDER", "Dana Rider"]


# ---- one-day races ---------------------------------------------------------

def monument(code, year=2026):
    return Competition("Monument", year, "STARTED", "{}_{}".format(code, year), 1, "", "", kind=ONE_DAY)


@pytest.fixture
def lombardia(site):
    """The page of Il Lombardia, and CQ Ranking with who won in 2025: Rider0 FAMILY0 and so on."""
    riders_of_2025 = ["Rider{} FAMILY{}".format(n, n) for n in range(12)]

    def on_cq(year, riders):
        site[cq_ranking.CQ_RANKING + "RaceCal.asp?year={}&month=10".format(year)] = (
            '<table><tr><td><a href="race.asp?raceid=9{0}">Il Lombardia Under 23</a></td></tr>'
            '<tr><td><a href="race.asp?raceid={0}">Il Lombardia</a></td></tr></table>'.format(year))
        site[cq_ranking.CQ_RANKING + "race.asp?raceid={}".format(year)] = cq_page(
            *(("{}.".format(i), " ".join(reversed(name.split()))) for i, name in enumerate(riders, start=1)))

    def on_the_official_page(riders):
        site["https://lombardia"] = "".join(
            '<div class="js-tab-classifica-ORARR"><div class="line-table"><span class="position">{}</span>'
            '<span class="name">{}</span><span class="surname">{}</span></div></div>'.format(i, *name.split())
            for i, name in enumerate(riders, start=1))

    on_cq(2025, riders_of_2025)
    on_cq(2026, [])
    source = RcsOneDayResults(monument("il_lombardia"), "https://lombardia", "ORARR", finishers=10)
    return SimpleNamespace(riders=riders_of_2025, on_cq=on_cq, on_the_official_page=on_the_official_page, stage=lambda: source.stage(1))


def test_the_result_of_last_year_is_not_the_one_of_this_year(lombardia):
    lombardia.on_the_official_page(lombardia.riders)
    with pytest.raises(IncompleteResultsException, match="still has the result of 2025"):
        lombardia.stage()

    # A name that CQ Ranking writes in another way doesn't make it a new race.
    lombardia.on_the_official_page(["Other NAME", *lombardia.riders[1:]])
    with pytest.raises(IncompleteResultsException, match="still has the result of 2025"):
        lombardia.stage()


def test_the_result_of_this_year_is_read_even_if_some_repeat(lombardia):
    # The same winner two years in a row, and most of the others too but in another place.
    winner, *others = lombardia.riders
    lombardia.on_the_official_page([winner, *others[::-1]])
    assert names(lombardia.stage())[:2] == [(1, winner), (2, others[-1])]


def test_a_race_with_few_finishers_is_not_over(lombardia):
    lombardia.on_the_official_page(lombardia.riders[:9])
    with pytest.raises(IncompleteResultsException, match="9 riders and at least 10 should finish"):
        lombardia.stage()


def test_without_last_year_to_compare_with_nothing_is_read(site, lombardia):
    lombardia.on_the_official_page(lombardia.riders[::-1])
    del site[cq_ranking.CQ_RANKING + "race.asp?raceid=2025"]
    with pytest.raises(IncompleteResultsException, match="Could not read"):
        lombardia.stage()


def test_the_independent_result_of_a_one_day_race_is_not_the_one_of_the_under_23(lombardia):
    source = IndependentResults(monument("il_lombardia"))
    assert source.stage(1) == []  # it hasn't been run: validate_results refuses it
    lombardia.on_cq(2026, ["Ana RIDER", "Bea RIDER"])
    assert names(IndependentResults(monument("il_lombardia")).stage(1)) == [(1, "RIDER Ana"), (2, "RIDER Bea")]


def test_a_one_day_race_of_the_organizer_of_the_tour_waits_until_everyone_is_in(site):
    source = AsoResults(monument("paris_roubaix"), "site")
    site[ASO.format(1)] = aso_file(ite=EVERYONE[:2], itg=EVERYONE)
    with pytest.raises(IncompleteResultsException, match="2 of the 4 riders"):
        source.stage(1)
    site[ASO.format(1)] = aso_file(ite=EVERYONE, itg=EVERYONE)
    assert len(AsoResults(monument("paris_roubaix"), "site").stage(1)) == 4


# ---- Itzulia ---------------------------------------------------------------

@pytest.fixture
def helmuga(site):
    """Two stages of 2026, which are the numbers 71 and 72 there. In 2025 they were 61 and 62."""
    site[itzulia.SITE + "widget/config/itzulia.js"] = "switch (race) {" + "".join(
        'case "stage-{}-{}": title = "x"; raceiditem = {}; break;'.format(stage, year, number)
        for year, stage, number in ((2025, 1, 61), (2025, 2, 62), (2026, 1, 71), (2026, 2, 72))) + "}"

    def publish(number, classification, *rows):
        site["{}resources/livetracker/{}/official-{}.json".format(itzulia.SITE, number, classification)] = {
            "results": [{"pos": position, "nom": name, "tea": team} for position, name, team in rows]}

    publish(61, 0, (1, "Last Year", "Reds"))
    publish(71, 0, (1, "Ana", "Reds"), ("2", "Bea", "Reds"), (3, "Cleo", "Blues"))
    publish(71, 1, (1, "Bea", "Reds"), (2, "Ana", "Reds"), (3, "Cleo", "Blues"))
    publish(72, 0, (1, "Cleo", "Blues"), (2, "Ana", "Reds"))
    publish(72, 1, (1, "Ana", "Reds"), (2, "Cleo", "Blues"))
    for classification, winner in ((2, "Bea"), (3, "Cleo"), (4, "Ana")):
        publish(72, classification, (1, winner, "Reds"))
    publish(72, 5, (1, "Reds", None), (2, "Blues", None))
    publish(71, 6, (1, "Cleo", "Blues"))
    add_race_page(site, "2026 Tour of the Basque Country", LEADERS)
    return SimpleNamespace(source=ItzuliaResults(race("itzulia_2026", stages=2)), publish=publish)


def test_itzulia_stages_and_overall(helmuga):
    assert names(helmuga.source.stage(1)) == [(1, "Ana"), (2, "Bea"), (3, "Cleo")]
    assert names(helmuga.source.overall(1)) == [(1, "Bea"), (2, "Ana"), (3, "Cleo")]
    assert names(helmuga.source.final_overall()) == [(1, "Ana"), (2, "Cleo")]


def test_itzulia_final_classifications(helmuga):
    source = helmuga.source
    assert [names(read()) for read in (source.final_points, source.final_mountains, source.final_youth)] == [
        [(1, "Bea")], [(1, "Cleo")], [(1, "Ana")]]
    assert names(source.final_team()) == [(1, "Ana")]  # Bea abandoned


def test_itzulia_most_combative_rider(helmuga):
    # The second stage isn't there, but it is in Wikipedia.
    assert [helmuga.source.combative(stage).name for stage in (1, 2)] == ["Cleo", "Cleo Rider"]


def test_itzulia_stage_that_is_not_there_yet_is_refused(helmuga):
    with pytest.raises(IncompleteResultsException, match="doesn't have stage 3 of 2026"):
        helmuga.source.stage(3)
    helmuga.publish(72, 0)
    with pytest.raises(IncompleteResultsException, match="no results for stage 2 yet"):
        helmuga.source.stage(2)


def test_itzulia_overall_behind_the_stage_is_refused(helmuga):
    helmuga.publish(72, 1, (1, "Ana", "Reds"))
    with pytest.raises(IncompleteResultsException, match="has 1 of the 2 riders"):
        helmuga.source.overall(2)


def test_itzulia_position_that_is_not_a_number_is_not_a_clean_result(helmuga):
    helmuga.publish(72, 0, (1, "Cleo", "Blues"), ("DNF", "Ana", "Reds"))
    assert names(helmuga.source.stage(2)) == [(1, "Cleo"), (999, "Ana")]


# ---- choosing and reading -------------------------------------------------

def test_each_race_has_its_official_source_and_the_alternate_is_independent():
    for code, kind in (("giro_d_italia_2026", GiroResults), ("tour_de_france_2026", AsoResults),
                       ("vuelta_a_espana_2026", AsoResults), ("itzulia_2026", ItzuliaResults),
                       ("milano_sanremo_2026", RcsOneDayResults), ("ronde_van_vlaanderen_2026", IndependentResults),
                       ("paris_roubaix_2026", AsoResults), ("liege_bastogne_liege_2026", AsoResults),
                       ("il_lombardia_2026", RcsOneDayResults)):
        assert type(results_source(race(code), alternate=False)) is kind
        assert type(results_source(race(code), alternate=True)) is IndependentResults
    with pytest.raises(IncompleteResultsException, match="no results for Paris-Nice"):
        results_source(race("paris_nice_2026", "Paris-Nice"), alternate=False)


@pytest.mark.parametrize("asked, sent", [
    ({"params": {"page": 2}}, ("GET", {"page": 2}, None)), ({"form": {"year": 2027}}, ("POST", None, {"year": 2027}))])
def test_a_page_or_what_its_form_answers(mocker, asked, sent):
    request = mocker.patch.object(requests.Session, "request")
    assert web.read("https://site/x", **asked) is request.return_value
    assert (request.call_args.args[0], request.call_args.kwargs["params"], request.call_args.kwargs["data"]) == sent


def test_a_site_that_is_down_is_not_our_error(monkeypatch):
    def down(*args, **kwargs):
        raise requests.ConnectionError("no route")

    monkeypatch.setattr(requests.Session, "request", down)
    with pytest.raises(IncompleteResultsException, match="Could not read https://site/x: ConnectionError") as error:
        web.read("https://site/x")
    assert error.value.status_code == 502

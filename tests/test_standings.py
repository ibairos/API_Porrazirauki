"""How the three totals become standings. The queries themselves need MySQL."""
import pytest

from app.common.rules import CAPTAIN, FEATURES, GRAND_TOUR, ONE_DAY, ONE_WEEK, QUESTIONS
from app.database.repository import standings_repository
from app.database.repository.standings_repository import StandingsRepository
from app.model import Competition


@pytest.fixture
def standings(mocker):
    """A repository whose queries return the given rows: lineups, questions, penalties and stages."""
    mocker.patch.object(standings_repository, "DBAdapter")

    def build(lineups, questions=(), penalties=(), stages=()):
        def rows(sql, params, competition_code):
            if "DISTINCT p.stage" in sql:
                return [{"stage": stage} for stage in {row["stage"] for row in stages}]
            if "GROUP BY rp.user_membership_id, p.stage" in sql:
                return stages
            table = lineups if "riders_poll" in sql else questions if "questions_poll" in sql else penalties
            return [row for row in table if competition_code in (None, row["code"])]
        db = StandingsRepository()
        mocker.patch.object(db, "_rows", side_effect=rows)
        return db
    return build


def lineup(code, player_id, name, points, riders=12, captain=(0, 0), kind=GRAND_TOUR, features=None):
    # A membership id that differs from the user id: penalties go by user, answers by membership.
    return {"code": code, "kind": kind, "features": features,
            "user_membership_id": player_id + 100, "user_id": player_id, "username": name, "uid": f"uid-{player_id}",
            "lineup_points": points, "lineup_value": 149.5, "rider_count": riders,
            "captain_points": captain[0], "captain_value": captain[1]}


def race(players, state="STARTED", questions=(), captains=None, without=()):
    """Rows of a race given as {name: {stage: points}}, and the competition itself."""
    features = [feature for feature in FEATURES if feature not in without]
    captains = captains or {}
    lineups, stages = [], []
    for player_id, (name, points) in enumerate(players.items(), 1):
        by_stage, value = captains.get(name, ({}, 0))
        lineups.append(lineup("tour", player_id, name, sum(points.values()), captain=(sum(by_stage.values()), value),
                              features=",".join(features)))
        stages += [{"user_membership_id": player_id + 100, "stage": stage, "points": stage_points,
                    "captain_points": by_stage.get(stage, 0), "captain_value": value if stage in by_stage else None}
                   for stage, stage_points in points.items()]
    questions = [{"code": "tour", "user_membership_id": list(players).index(name) + 101, "right_answers": points,
                  "answered_count": 1} for name, points in questions]
    return dict(lineups=lineups, questions=questions, stages=stages), Competition(
        "Tour", 2026, state, "tour", 21, "TDF", "", features=features)


def progress(db, competition):
    result = db.get_stage_standings(competition, 7)
    return result.stages, {player.user: player.positions for player in result.players}


def totals(db, competition):
    return {player.user: player.points for player in db.get_stage_standings(competition, 7).players}


def test_the_stages_show_how_the_race_was_won(standings):
    rows, tour = race({"Ane": {1: 50, 2: 0, 4: 10}, "Jon": {1: 20, 2: 40, 4: 5}, "Miren": {1: 0, 2: 10, 4: 90}})
    # Stage 3 was cancelled: nobody has points in it.
    assert progress(standings(**rows), tour) == ([1, 2, 4], {"Miren": [3, 3, 1], "Jon": [2, 1, 2], "Ane": [1, 2, 3]})
    assert totals(standings(**rows), tour) == {"Miren": [0, 10, 100], "Jon": [20, 60, 65], "Ane": [50, 50, 60]}


def test_the_final_point_is_the_standings_with_questions(standings):
    rows, tour = race({"Ane": {1: 10, 10: 5, 0: 30}, "Jon": {1: 20, 10: 20, 0: 5}}, "FINISHED", questions=[("Ane", 1)])
    db = standings(**rows)

    # By lineups alone they are tied, 45 to 45, and along the way Jon leads.
    assert progress(db, tour) == ([1, 10, 0], {"Ane": [2, 2, 1], "Jon": [1, 1, 2]})
    assert [item.user for item in db.get_standings("tour", 7)] == ["Ane", "Jon"]
    assert totals(db, tour) == {"Ane": [10, 15, 95], "Jon": [20, 40, 45]}


def test_the_final_point_takes_the_penalties_away(standings):
    rows, tour = race({"Ane": {21: 60, 0: 0}, "Jon": {21: 50, 0: 5}}, "FINISHED")
    db = standings(**rows, penalties=[{"code": "tour", "user_id": 1, "points": 20}])
    assert progress(db, tour) == ([21, 0], {"Ane": [1, 2], "Jon": [2, 1]})
    assert totals(db, tour) == {"Ane": [60, 40], "Jon": [50, 55]}


def test_the_final_point_does_not_wait_for_the_race_to_be_marked_as_finished(standings):
    rows, tour = race({"Ane": {21: 10, 0: 0}, "Jon": {21: 20, 0: 5}}, "STARTED", questions=[("Ane", 1)])
    assert progress(standings(**rows), tour) == ([21, 0], {"Ane": [2, 1], "Jon": [1, 2]})


def test_a_race_without_final_points_ends_with_its_standings_too(standings):
    rows, tour = race({"Ane": {1: 10}, "Jon": {1: 20}}, "FINISHED", questions=[("Ane", 1)])
    assert progress(standings(**rows), tour) == ([1, 0], {"Ane": [2, 1], "Jon": [1, 2]})


def test_the_captain_counts_from_the_first_stage(standings):
    # x1.5. Three stages of 1 point round up to 2 each, but together they are 4.5, so 5.
    rows, tour = race({"Ane": {1: 1, 2: 1, 3: 1}, "Jon": {1: 2, 2: 2, 3: 1}},
                      captains={"Ane": ({1: 1, 2: 1, 3: 1}, 25.0)})
    db = standings(**rows)

    assert progress(db, tour) == ([1, 2, 3], {"Ane": [1, 2, 1], "Jon": [2, 1, 2]})
    assert [(item.user, item.points) for item in db.get_standings("tour", 7)] == [("Ane", 5), ("Jon", 5)]
    assert totals(db, tour) == {"Ane": [2, 3, 5], "Jon": [2, 4, 5]}


def test_a_player_whose_riders_have_no_points_still_has_a_position(standings):
    rows, tour = race({"Ane": {}, "Jon": {1: 20, 2: 5}})
    assert progress(standings(**rows), tour) == ([1, 2], {"Jon": [1, 1], "Ane": [2, 2]})
    assert totals(standings(**rows), tour) == {"Jon": [20, 25], "Ane": [0, 0]}


def test_players_tied_after_a_stage_are_listed_by_name(standings):
    # As in the standings, and not by who won in the end.
    rows, tour = race({"Ane": {1: 10, 2: 0}, "Jon": {1: 10, 2: 5}})
    assert progress(standings(**rows), tour) == ([1, 2], {"Jon": [2, 1], "Ane": [1, 2]})


def test_there_are_no_stages_before_the_start(standings):
    rows, tour = race({"Ane": {}, "Jon": {}}, "NOT_STARTED")
    assert progress(standings(**rows), tour) == ([], {"Ane": [], "Jon": []})


def previous(db, competition):
    items = db.get_standings("tour", 7)
    names = {item.user_membership_id: item.user for item in items}
    return [item.user for item in items], {
        names[player]: position for player, position in db.get_previous_positions(competition, 7, items).items()}


def test_the_previous_positions_leave_out_only_the_last_stage(standings):
    rows, tour = race({"Ane": {9: 60, 10: 0}, "Jon": {9: 50, 10: 40}, "Miren": {9: 0, 10: 5}}, questions=[("Miren", 2)])
    # The question was already there before stage 10, so Miren led and still does.
    assert previous(standings(**rows), tour) == (["Miren", "Jon", "Ane"], {"Miren": 1, "Ane": 2, "Jon": 3})


def test_the_final_classifications_are_the_last_stage(standings):
    rows, tour = race({"Ane": {20: 10, 21: 5, 0: 50}, "Jon": {20: 5, 21: 15, 0: 0}})
    assert previous(standings(**rows), tour) == (["Ane", "Jon"], {"Jon": 1, "Ane": 2})


def test_the_first_stage_has_nothing_to_compare_with(standings):
    rows, tour = race({"Ane": {1: 10}, "Jon": {1: 20}})
    assert previous(standings(**rows), tour) == (["Jon", "Ane"], {})


@pytest.mark.parametrize("without, final, by_stage, before", [
    ((), {"Ane": 170, "Jon": 45}, {"Ane": [60, 120], "Jon": [40, 45]}, {"Ane": 1, "Jon": 2}),
    ((QUESTIONS,), {"Ane": 120, "Jon": 45}, {"Ane": [60, 120], "Jon": [40, 45]}, {"Ane": 1, "Jon": 2}),
    # What they chose while there was one doesn't count anywhere.
    ((QUESTIONS, CAPTAIN), {"Jon": 45, "Ane": 40}, {"Ane": [20, 40], "Jon": [40, 45]}, {"Jon": 1, "Ane": 2})])
def test_a_race_without_questions_or_captain_counts_none(standings, without, final, by_stage, before):
    rows, tour = race({"Ane": {1: 20, 2: 20}, "Jon": {1: 40, 2: 5}}, questions=[("Ane", 1)],
                      captains={"Ane": ({1: 20, 2: 20}, 5.0)}, without=without)
    db = standings(**rows)

    assert {item.user: item.points for item in db.get_standings("tour", 7)} == final
    assert [item.captain_bonus for item in db.get_standings("tour", 7) if item.user == "Ane"] == [
        0 if CAPTAIN in without else 80]
    assert totals(db, tour) == by_stage
    assert previous(db, tour) == (list(final), before)


def test_questions_add_points_and_penalties_take_them(standings):
    db = standings(
        lineups=[lineup("tour", 1, "Ane", 100), lineup("tour", 2, "Jon", 120, riders=11)],
        questions=[{"code": "tour", "user_membership_id": 101, "right_answers": 1, "answered_count": 3}],
        penalties=[{"code": "tour", "user_id": 2, "points": 10}])

    first, second = [item.get_external_model() for item in db.get_standings("tour", 7)]

    assert (first["position"], first["user"], first["points"], first["questionsPoints"]) == (1, "Ane", 150, 50)
    assert (first["answeredQuestions"], first["completeLineup"]) == (True, True)
    assert (second["position"], second["user"], second["points"], second["penaltyPoints"]) == (2, "Jon", 110, 10)
    assert (second["answeredQuestions"], second["completeLineup"]) == (False, False)


@pytest.mark.parametrize("kind, riders, complete, questions_points", [
    (GRAND_TOUR, 12, True, 150), (GRAND_TOUR, 8, False, 150), (ONE_WEEK, 8, True, 75), (ONE_WEEK, 7, False, 75),
    (ONE_DAY, 8, True, 0)])  # it can have them, but only if the admin says so
def test_each_kind_of_race_has_its_team_size_and_its_questions(standings, kind, riders, complete, questions_points):
    db = standings([lineup("race", 1, "Ane", 100, riders=riders, kind=kind)],
                   questions=[{"code": "race", "user_membership_id": 101, "right_answers": 3, "answered_count": 5}])
    [item] = [item.get_external_model() for item in db.get_standings("race", 7)]
    assert (item["completeLineup"], item["questionsPoints"], item["points"]) == (
        complete, questions_points, 100 + questions_points)


def test_the_captain_adds_a_bonus_that_can_decide_the_race(standings):
    db = standings([lineup("tour", 1, "Ane", 300, captain=(100, 25.0)), lineup("tour", 2, "Jon", 320),
                    lineup("tour", 3, "Miren", 200, captain=(80, 9.9))])

    items = [item.get_external_model() for item in db.get_standings("tour", 7)]

    assert [(item["user"], item["points"], item["lineupPoints"], item["captainBonus"]) for item in items] == [
        ("Miren", 360, 360, 160), ("Ane", 350, 350, 50), ("Jon", 320, 320, 0)]


def test_players_with_the_same_points_are_listed_by_name(standings):
    db = standings([lineup("tour", 1, "Miren", 90), lineup("tour", 2, "Ane", 90), lineup("tour", 3, "Jon", 95)])
    assert [item.user for item in db.get_standings("tour", 7)] == ["Jon", "Ane", "Miren"]


def test_players_with_the_same_name_can_be_told_apart(standings):
    db = standings([lineup("tour", 1, "Ane", 90), lineup("tour", 2, "Ane", 80)])
    items = db.get_standings("tour", 7)
    assert [(item.get_external_model()["membershipId"], item.uid) for item in items] == [(101, "uid-1"), (102, "uid-2")]


def test_competitions_do_not_mix(standings):
    db = standings(
        lineups=[lineup("tour", 1, "Ane", 100), lineup("giro", 1, "Ane", 30), lineup("giro", 2, "Jon", 40)],
        penalties=[{"code": "giro", "user_id": 1, "points": 5}])

    everything = db.get_all_standings(7)

    assert {code: [(item.position, item.user, item.points) for item in items] for code, items in everything.items()} == {
        "tour": [(1, "Ane", 100)], "giro": [(1, "Jon", 40), (2, "Ane", 25)]}
    assert db.get_standings("vuelta", 7) == []

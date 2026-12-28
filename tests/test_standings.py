"""How the three totals become standings. The queries themselves need MySQL."""
import pytest

from app.database.repository import standings_repository
from app.database.repository.standings_repository import StandingsRepository


@pytest.fixture
def standings(mocker):
    """A repository whose queries return the given rows: lineups, questions and penalties."""
    mocker.patch.object(standings_repository, "DBAdapter")

    def build(lineups, questions=(), penalties=()):
        def rows(sql, params, competition_code):
            table = lineups if "riders_poll" in sql else questions if "questions_poll" in sql else penalties
            return [row for row in table if competition_code in (None, row["code"])]
        db = StandingsRepository()
        mocker.patch.object(db, "_rows", side_effect=rows)
        return db
    return build


def lineup(code, player_id, name, points, riders=12, captain=(0, 0)):
    # A membership id that differs from the user id: penalties go by user, answers by membership.
    return {"code": code, "user_membership_id": player_id + 100, "user_id": player_id, "username": name, "uid": f"uid-{player_id}",
            "lineup_points": points, "lineup_value": 149.5, "rider_count": riders,
            "captain_points": captain[0], "captain_value": captain[1]}


def test_questions_add_points_and_penalties_take_them(standings):
    db = standings(
        lineups=[lineup("tour", 1, "Ane", 100), lineup("tour", 2, "Jon", 120, riders=11)],
        questions=[{"code": "tour", "user_membership_id": 101, "questions_points": 50, "answered_count": 3}],
        penalties=[{"code": "tour", "user_id": 2, "points": 10}])

    first, second = [item.get_external_model() for item in db.get_standings("tour", 7)]

    assert (first["position"], first["user"], first["points"], first["questionsPoints"]) == (1, "Ane", 150, 50)
    assert (first["answeredQuestions"], first["completeLineup"]) == (True, True)
    assert (second["position"], second["user"], second["points"], second["penaltyPoints"]) == (2, "Jon", 110, 10)
    assert (second["answeredQuestions"], second["completeLineup"]) == (False, False)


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

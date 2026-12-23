"""The all-time ranking of a league, and everyone's results in it."""
import pytest

from app.database.repository import palmares_repository
from app.database.repository.palmares_repository import PalmaresRepository
from app.model import Competition, StandingsItem


@pytest.fixture
def palmares(mocker):
    """palmares(tour=("FINISHED", [(name, points), ...]), ...), latest competition first."""
    competitions_db = mocker.patch.object(palmares_repository, "CompetitionRepository", autospec=True).return_value
    standings_db = mocker.patch.object(palmares_repository, "StandingsRepository", autospec=True).return_value

    def build(**competitions):
        competitions_db.get_competitions.return_value = [
            Competition(code, 2026, state, code, 21, code, "") for code, (state, _) in competitions.items()]
        standings_db.get_all_standings.return_value = {code: [
            StandingsItem(position=index + 1, user=name, points=points, value=150, lineup_points=points,
                          questions_points=0, penalty_points=0, answered_questions=True, complete_lineup=True)
            for index, (name, points) in enumerate(players)] for code, (_, players) in competitions.items() if players}
        return [item.get_external_model() for item in PalmaresRepository().get_palmares(7)]
    return build


def result(competition_code, position, points):
    return {"competitionCode": competition_code, "position": position, "points": points}


def test_points_add_up_and_every_finished_competition_is_a_result(palmares):
    assert palmares(
        vuelta=("FINISHED", [("Ane", 300), ("Jon", 200)]),
        tour=("FINISHED", [("Jon", 500), ("Miren", 450), ("Ane", 100)]),
    ) == [
        {"position": 1, "user": "Jon", "points": 700, "results": [result("vuelta", 2, 200), result("tour", 1, 500)]},
        {"position": 2, "user": "Miren", "points": 450, "results": [result("tour", 2, 450)]},
        {"position": 3, "user": "Ane", "points": 400, "results": [result("vuelta", 1, 300), result("tour", 3, 100)]},
    ]


def test_players_with_the_same_points_share_the_position(palmares):
    items = palmares(tour=("FINISHED", [("Ane", 500), ("Jon", 500), ("Miren", 400)]))
    assert [item["results"][0]["position"] for item in items] == [1, 1, 3]


@pytest.mark.parametrize("state", ["NOT_STARTED", "STARTED"])
def test_a_competition_that_has_not_finished_only_adds_points(palmares, state):
    assert palmares(tour=(state, [("Ane", 120)])) == [{"position": 1, "user": "Ane", "points": 120, "results": []}]


def test_an_empty_league_has_an_empty_palmares(palmares):
    assert palmares(tour=("FINISHED", [])) == []

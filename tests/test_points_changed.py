"""Which stage the points of a race get to, and when they last changed."""
from datetime import datetime, timedelta, timezone
from unittest.mock import call

import pytest

from app import app
from app.database.repository import competition_repository
from app.database.repository.competition_repository import CompetitionRepository
from app.endpoints import endpoint_utils
from app.endpoints.answers import answers as answers_module
from app.endpoints.penalties import penalties as penalties_module
from app.endpoints.points import points as points_module
from app.helper import point_updater
from app.model import Answer, Competition, Question, QuestionState
from tests.memory_db import memory_db

HEADERS = {"x-auth-token": "token"}
TABLES = """
CREATE TABLE competitions (
  id INTEGER PRIMARY KEY, name TEXT, year INT, state TEXT, code TEXT, number_of_stages INT, short_name TEXT,
  last_stage INT, updating BOOLEAN, logo_url TEXT, starts_at TEXT, kind TEXT, mountain_stages TEXT, features TEXT,
  points_updated_at TEXT);
CREATE TABLE questions (id INTEGER PRIMARY KEY, competition_id INT);
CREATE TABLE rider_memberships (id INTEGER PRIMARY KEY, rider_id INT, competition_id INT);
CREATE TABLE rider_inscriptions (id INTEGER PRIMARY KEY, rider_membership_id INT);
CREATE TABLE points (id INTEGER PRIMARY KEY, rider_inscription_id INT, stage INT);
INSERT INTO competitions (id, code, year, number_of_stages, kind, state, last_stage) VALUES
  (1, 'tour', 2027, 21, 'GRAND_TOUR', 'STARTED', 3), (2, 'giro', 2027, 21, 'GRAND_TOUR', 'FINISHED', 0);
INSERT INTO rider_memberships VALUES (10, 1, 1), (20, 1, 2);
INSERT INTO rider_inscriptions VALUES (100, 10), (200, 20);
INSERT INTO points (rider_inscription_id, stage) VALUES (200, 0), (200, 21);
"""


@pytest.fixture
def database(mocker):
    with memory_db(mocker, competition_repository, TABLES) as database:
        yield database


@pytest.mark.parametrize("stages, last", [
    ([], -1),                 # the only stage with points has lost them
    ([1, 2, 3], 3),
    ([13, 5, 12, 5], 13),     # one of the earlier ones, again
    ([20, 21, 0], 0)])        # the final classifications, after all of them
def test_the_last_stage_is_the_furthest_with_points(database, stages, last):
    database.executemany("INSERT INTO points (rider_inscription_id, stage) VALUES (100, ?)", [(s,) for s in stages])

    CompetitionRepository().points_changed("tour")

    tour, giro = database.execute("SELECT last_stage, points_updated_at FROM competitions ORDER BY id")
    assert tour["last_stage"] == last
    since = datetime.now(timezone.utc).replace(tzinfo=None) - datetime.fromisoformat(tour["points_updated_at"])
    assert timedelta(0) <= since < timedelta(minutes=1)
    assert tuple(giro) == (0, None)


def test_editing_a_race_does_not_say_which_stage_it_gets_to(database):
    sent = {"code": "tour", "year": 2027, "numberOfStages": 21, "state": "STARTED", "lastStage": 9}
    CompetitionRepository().modify_competition(Competition.from_external_model(sent))
    assert CompetitionRepository().get_competition("tour").last_stage == 3


@pytest.mark.parametrize("stored, sent", [
    (None, None), (datetime(2027, 7, 14, 16, 13), "2027-07-14T16:13:00+00:00")])
def test_the_time_is_sent_with_its_time_zone(stored, sent):
    row = {"code": "tour", "year": 2027, "state": "STARTED", "number_of_stages": 21, "kind": "GRAND_TOUR"}
    race = Competition.from_db_object({**row, "points_updated_at": stored})
    assert race.get_external_model()["pointsUpdatedAt"] == sent
    assert race.state == "STARTED"


@pytest.fixture
def changed(mocker):
    """The calls that note a change and the commits, in order, with everything else replaced."""
    calls = mocker.Mock()
    connection = mocker.patch("app.database.db_adapter.DBAdapter").return_value.connection
    calls.attach_mock(connection.commit, "commit")
    mocker.patch.object(endpoint_utils, "AuthRepository", autospec=True)
    mocker.patch.object(endpoint_utils, "LeagueRepository", autospec=True)
    mocker.patch.object(endpoint_utils, "CompetitionRepository", autospec=True).return_value.get_competition.return_value \
        = Competition("Tour", 2027, "STARTED", "tour", 21, "TDF", "")
    mocker.patch.object(points_module, "PointRepository", autospec=True)
    mocker.patch.object(answers_module, "QuestionRepository", autospec=True).return_value \
        .get_questions_by_competition.return_value = [Question(1, QuestionState.NOT_ANSWERED, "?", [Answer(10, "A")], None)]
    mocker.patch.object(answers_module, "QuestionsPollRepository", autospec=True)
    mocker.patch.object(penalties_module, "PenaltyRepository", autospec=True)
    mocker.patch.object(penalties_module, "AuthRepository", autospec=True)
    mocker.patch.object(point_updater, "PointRepository", autospec=True).return_value.get_combative_riders.return_value = {4: 1}
    mocker.patch.object(point_updater, "RiderRepository", autospec=True).return_value.get_riders_by_competition.return_value = []
    repository = mocker.create_autospec(CompetitionRepository, instance=True)
    repository.get_competition.return_value = Competition("Tour", 2027, "STARTED", "tour", 21, "TDF", "")
    for module in (point_updater, answers_module, penalties_module):
        mocker.patch.object(module, "CompetitionRepository", return_value=repository)
    calls.attach_mock(repository.points_changed, "points_changed")
    return calls


@pytest.mark.parametrize("method, url, body", [
    ("delete", "/points/tour/4", None),
    ("post", "/points/tour", None),
    ("put", "/combative/tour/4", {"riderId": 1}),
    ("put", "/penalties/tour/7", {"uid": "ane", "points": 10}),
    ("delete", "/penalties/tour/7/ane", None),
    ("post", "/answers/tour", {"answers": [{"questionId": 1, "answerId": 10}]})])
def test_everything_that_changes_the_standings_says_so(changed, method, url, body):
    response = app.test_client().open(url, method=method.upper(), json=body, headers=HEADERS)
    assert response.status_code == 200, response.get_data(as_text=True)
    # Both or none: a change that isn't noted would be shown as an old one.
    assert changed.mock_calls == [call.points_changed("tour"), call.commit()]

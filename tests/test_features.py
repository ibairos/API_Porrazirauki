"""What each competition has and hasn't: questions, captain, most combative rider..."""
import dataclasses

import pytest

from app import app
from app.common.rules import CAPTAIN, COMBATIVE, FEATURES, FIRST_BASQUE, GRAND_TOUR, JERSEYS, LAST_RIDER, ONE_DAY, \
    ONE_WEEK, QUESTIONS, RULES
from app.database.repository import competition_repository, notification_repository, rider_repository, \
    riders_poll_repository
from app.database.repository.competition_repository import CompetitionRepository
from app.database.repository.notification_repository import NotificationRepository
from app.database.repository.rider_repository import RiderRepository
from app.database.repository.riders_poll_repository import RidersPollRepository
from app.model import Competition, Rider
from tests.memory_db import memory_db

SENT = {"code": "itzulia_2027", "year": 2027, "kind": ONE_WEEK, "numberOfStages": 6, "state": "NOT_STARTED"}
TABLES = """
CREATE TABLE competitions (
  id INTEGER PRIMARY KEY, name TEXT, year INT, state TEXT, code TEXT, number_of_stages INT, short_name TEXT,
  last_stage INT, logo_url TEXT, starts_at TEXT, kind TEXT, mountain_stages TEXT, features TEXT,
  points_updated_at TEXT);
CREATE TABLE questions (id INTEGER PRIMARY KEY, competition_id INT);
"""


def race(kind=GRAND_TOUR, features=None, **details):
    return Competition("Race", 2027, "NOT_STARTED", "race_2027", 6, "R", "", kind=kind, features=features, **details)


@pytest.mark.parametrize("kind, possible, usual", [
    (GRAND_TOUR, list(FEATURES), list(FEATURES)),
    (ONE_WEEK, list(FEATURES), list(FEATURES)),
    (ONE_DAY, [QUESTIONS, CAPTAIN, FIRST_BASQUE], [CAPTAIN, FIRST_BASQUE])])
def test_each_kind_of_race_says_what_it_can_have_and_what_it_usually_has(kind, possible, usual):
    rules = app.test_client().get("/rules").get_json(force=True)[kind]
    assert (rules["features"], rules["usualFeatures"]) == (possible, usual)
    assert race(kind).get_external_model()["features"] == usual
    # Whatever the database says, a race can't have what its kind doesn't.
    assert race(kind, list(FEATURES)).rules == RULES[kind]


@pytest.mark.parametrize("feature", FEATURES)
def test_a_feature_that_is_off_changes_only_its_own_rule(feature):
    whole = dataclasses.asdict(RULES[GRAND_TOUR])
    without = race(features=[other for other in FEATURES if other != feature])
    rules = dataclasses.asdict(without.rules)
    assert {rule: value for rule, value in rules.items() if value != whole[rule]} == {FEATURES[feature]: 0}
    assert feature not in without.get_external_model()["features"]


@pytest.fixture
def database(mocker):
    with memory_db(mocker, competition_repository, TABLES) as database:
        yield database


def saved(database):
    return [row["features"] for row in database.execute("SELECT features FROM competitions ORDER BY id")]


@pytest.mark.parametrize("sent, stored, read", [
    ({"features": [CAPTAIN, QUESTIONS, CAPTAIN]}, "QUESTIONS,CAPTAIN", [QUESTIONS, CAPTAIN]),
    ({"features": []}, "", []),
    ({}, None, list(FEATURES))])  # the usual ones
def test_a_new_race_has_the_features_the_admin_chose(database, sent, stored, read):
    CompetitionRepository().create_competition(Competition.from_external_model({**SENT, **sent}))
    assert saved(database) == [stored]
    assert CompetitionRepository().get_competition("itzulia_2027").rules.features == read


@pytest.mark.parametrize("sent, stored", [
    ({"features": [JERSEYS]}, "JERSEYS"), ({"features": []}, ""),
    ({}, "CAPTAIN")])  # from a page open since before they existed
def test_editing_a_race_keeps_the_features_it_is_not_told_about(database, sent, stored):
    repository = CompetitionRepository()
    for code in ("itzulia_2027", "giro_2027"):
        repository.create_competition(Competition.from_external_model({**SENT, "code": code, "features": [CAPTAIN]}))

    repository.modify_competition(Competition.from_external_model({**SENT, **sent, "numberOfStages": 5}))

    assert saved(database) == [stored, "CAPTAIN"]
    assert repository.get_competition("itzulia_2027").number_of_stages == 5


def test_a_race_has_questions_when_it_can_and_there_is_one(database):
    database.executescript("""
        INSERT INTO competitions (id, code, year, state, number_of_stages, kind, features) VALUES
          (1, 'usual', 2027, 'NOT_STARTED', 6, 'ONE_WEEK', NULL),
          (2, 'empty', 2027, 'NOT_STARTED', 6, 'ONE_WEEK', 'QUESTIONS'),
          (3, 'off', 2027, 'NOT_STARTED', 6, 'ONE_WEEK', 'CAPTAIN'),
          (4, 'one_day', 2027, 'NOT_STARTED', 1, 'ONE_DAY', 'QUESTIONS');
        INSERT INTO questions (competition_id) VALUES (1), (1), (3), (4);""")
    races = CompetitionRepository().get_competitions()
    assert {race.code: race.get_external_model()["hasQuestions"] for race in races} == {
        "usual": True, "empty": False, "off": False, "one_day": True}
    assert CompetitionRepository().get_competition("usual").has_questions


@pytest.mark.parametrize("kind, features", [
    (ONE_WEEK, "QUESTIONS"), (ONE_WEEK, ""), (ONE_WEEK, 1), (ONE_WEEK, {QUESTIONS: True}),
    (ONE_WEEK, ["WHITE_JERSEY"]), (ONE_WEEK, [None]), (ONE_WEEK, [[QUESTIONS]]),
    (ONE_DAY, [COMBATIVE]), (ONE_DAY, [LAST_RIDER]), (ONE_DAY, [JERSEYS])])
def test_features_that_the_race_cannot_have_are_refused(kind, features):
    with pytest.raises(ValueError):
        Competition.from_external_model({**SENT, "kind": kind, "features": features})


def rider(rider_id, captain=False):
    return Rider(rider_id, "Rider", "Team", 5, 10, rider_id, "", "", "", captain=captain)


def team(size=12, captain=None):
    return [rider(rider_id, captain=rider_id == captain) for rider_id in range(size)]


@pytest.fixture
def notifications(mocker):
    """told(race): what a player with that lineup and questions to answer is told."""
    for name in ("CompetitionRepository", "LeagueRepository", "RidersPollRepository", "QuestionsPollRepository"):
        mocker.patch.object(notification_repository, name, autospec=True)
    repository = NotificationRepository()

    def told(competition, lineup=tuple(team(captain=1))):
        repository.competition_db.get_competitions.return_value = [competition]
        repository.riders_poll_db.fetch_user_lineups.return_value = list(lineup)
        repository.questions_poll_db.has_questions_to_answer.return_value = True
        return [notification.code.name for notification in repository.get_notifications("me", 7)]
    return told


def test_nobody_is_told_to_answer_questions_that_do_not_exist(notifications):
    assert notifications(race(any_question=True)) == ["QUESTIONS_NOT_ANSWERED"]
    assert notifications(race(any_question=False)) == []
    assert notifications(race(features=[CAPTAIN], any_question=True)) == []


def test_a_lineup_without_captain_is_not_done_if_the_race_has_one(notifications):
    assert notifications(race(), lineup=team()) == ["LINEUP_NOT_DONE"]
    assert notifications(race(features=[]), lineup=team()) == []


@pytest.mark.parametrize("kind, size, told", [
    (GRAND_TOUR, 0, ["LINEUP_NOT_DONE"]),
    (GRAND_TOUR, 11, ["LINEUP_NOT_DONE"]),  # one of them has left the race
    (GRAND_TOUR, 12, []),
    (ONE_DAY, 7, ["LINEUP_NOT_DONE"]),
    (ONE_DAY, 8, []),
    (ONE_DAY, 12, ["LINEUP_NOT_DONE"])])    # it was of another kind
def test_a_lineup_that_is_not_full_is_not_done(notifications, kind, size, told):
    assert notifications(race(kind), lineup=team(size, captain=0)) == told


@pytest.mark.parametrize("features, captains, points", [([CAPTAIN], [True, False], 40), ([], [False, False], 20)])
def test_lineups_have_no_captain_if_the_race_has_none(mocker, features, captains, points):
    for module, names in ((riders_poll_repository, ["DBAdapter", "LeagueRepository"]),
                          (rider_repository, ["DBAdapter", "TeamRepository", "RiderNameRepository",
                                              "RidersPollRepository", "CompetitionRepository"])):
        for name in names:
            mocker.patch.object(module, name)
    competition = race(features=features)

    polls = RidersPollRepository()
    mocker.patch.object(polls, "get_registered_users", return_value=[{"user_membership_id": 5, "username": "Ane"}])
    mocker.patch.object(polls, "_fetch_stage_points", return_value={1: 10, 2: 10})
    for ask in (lambda: polls.get_lineups(7, competition), lambda: polls.get_lineups_by_stage(7, competition, 1)):
        mocker.patch.object(polls, "_fetch_lineups", return_value={5: [rider(1, captain=True), rider(2)]})
        [lineup] = ask()
        assert ([each.captain for each in lineup.riders], lineup.points) == (captains, points)

    # And in the page where the player edits their own.
    riders = RiderRepository()
    mocker.patch.object(riders, "get_riders_by_competition", return_value=[rider(1), rider(2), rider(3)])
    mocker.patch.object(riders, "get_selected_riders", return_value={1: True, 2: False})
    mine = riders.get_riders_by_competition_and_user("me", competition, 7)
    assert [(each.selected, each.captain) for each in mine] == [
        (True, captains[0]), (True, False), (False, False)]

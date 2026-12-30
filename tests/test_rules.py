"""The rules of each kind of race, and the races that say which kind they are."""
import pytest

from app import app
from app.common.rules import GRAND_TOUR, ONE_DAY, ONE_WEEK, RULES
from app.database.repository import competition_repository, notification_repository
from app.database.repository.competition_repository import CompetitionRepository
from app.database.repository.notification_repository import NotificationRepository
from app.model import Competition

ROW = {"name": "Itzulia", "year": 2027, "state": "NOT_STARTED", "code": "itzulia_2027", "number_of_stages": 6,
       "short_name": "ITZ", "logo_url": "", "last_stage": -1, "updating": False, "starts_at": None,
       "kind": ONE_WEEK, "mountain_stages": None}
SENT = {"code": "itzulia_2027", "year": 2027, "kind": ONE_WEEK, "numberOfStages": 6}


def race(kind, year=2027, stages=6):
    return Competition("Race", year, "STARTED", "race_{}".format(year), stages, "R", "", kind=kind)


def test_the_rules_can_be_read_without_an_account():
    rules = app.test_client().get("/rules").get_json(force=True)

    assert list(rules) == [GRAND_TOUR, ONE_WEEK, ONE_DAY]
    assert {kind: (rule["teamSize"], rule["budget"], rule["combative"], rule["lastRider"], rule["question"])
            for kind, rule in rules.items()} == {
        GRAND_TOUR: (12, 150, 25, 50, 50), ONE_WEEK: (8, 100, 15, 25, 25), ONE_DAY: (8, 100, 0, 0, 0)}
    assert (rules[GRAND_TOUR]["stage"][0], rules[ONE_WEEK]["stage"][0], rules[ONE_DAY]["stage"][0]) == (125, 80, 250)


@pytest.mark.parametrize("kind", RULES)
def test_a_better_position_is_never_worth_less(kind):
    rules = RULES[kind]
    for points in (rules.stage, rules.overall, rules.team_time_trial, rules.final_overall):
        assert list(points) == sorted(set(points), reverse=True)


@pytest.mark.parametrize("year, combative, last_rider", [(2026, 0, 0), (2027, 25, 50)])
def test_past_races_keep_the_rules_they_were_played_with(year, combative, last_rider):
    rules = race(GRAND_TOUR, year).rules
    assert (rules.combative, rules.last_rider) == (combative, last_rider)
    assert (rules.stage, rules.final_overall, rules.question) == (
        RULES[GRAND_TOUR].stage, RULES[GRAND_TOUR].final_overall, 50)


@pytest.mark.parametrize("kind, stages, expected", [(ONE_WEEK, 6, [0, 1, 2, 3, 4, 5, 6]), (ONE_DAY, 1, [1])])
def test_only_stage_races_have_final_classifications(kind, stages, expected):
    assert [stage for stage in range(-1, 9) if race(kind, stages=stages).has_stage(stage)] == expected


def test_nobody_is_told_to_answer_the_questions_of_a_one_day_race(mocker):
    for name in ("CompetitionRepository", "LeagueRepository", "RidersPollRepository", "QuestionsPollRepository"):
        mocker.patch.object(notification_repository, name)
    notifications = NotificationRepository()
    notifications.riders_poll_db.fetch_user_lineups.return_value = []
    notifications.questions_poll_db.fetch_user_answers.return_value = []
    notifications.competition_db.get_competitions.return_value = [
        Competition.from_db_object({**ROW, "code": kind, "kind": kind}) for kind in (ONE_WEEK, ONE_DAY)]

    assert [(told.code.name, told.competition.code) for told in notifications.get_notifications("me", 7)] == [
        ("LINEUP_NOT_DONE", ONE_WEEK), ("LINEUP_NOT_DONE", ONE_DAY), ("QUESTIONS_NOT_ANSWERED", ONE_WEEK)]


def test_the_web_app_is_told_how_to_build_the_lineup():
    external = Competition.from_db_object({**ROW, "mountain_stages": "2,5,6"}).get_external_model()
    assert {key: external[key] for key in ("kind", "teamSize", "budget", "mountainStages")} == {
        "kind": ONE_WEEK, "teamSize": 8, "budget": 100, "mountainStages": [2, 5, 6]}


@pytest.mark.parametrize("stored, stages", [(None, None), ("", []), ("3", [3]), ("3,6,10", [3, 6, 10])])
def test_mountain_stages_nobody_has_said_are_not_the_same_as_none(mocker, stored, stages):
    assert Competition.from_db_object({**ROW, "mountain_stages": stored}).mountain_stages == stages

    connection = mocker.patch.object(competition_repository, "DBAdapter").return_value.connection
    execute = connection.cursor.return_value.__enter__.return_value.execute
    CompetitionRepository().modify_competition(Competition.from_external_model(
        {**SENT, "mountainStages": stages}))
    sql, params = execute.call_args.args
    assert dict(zip([part.split("=")[0].strip() for part in sql.split(" SET ")[1].split(" WHERE ")[0].split(",")],
                    params))["mountain_stages"] == stored


def test_a_race_says_its_kind_and_a_one_day_race_has_one_stage():
    read = Competition.from_external_model
    # What the page sent before there were others.
    assert read({"code": "giro_2027", "year": 2027, "numberOfStages": 21}).kind == GRAND_TOUR
    assert (read(SENT).number_of_stages, read({**SENT, "kind": ONE_DAY}).number_of_stages) == (6, 1)
    assert read({"kind": ONE_DAY, "year": 2027}).number_of_stages == 1
    assert read({**SENT, "mountainStages": [6, 2, 2]}).mountain_stages == [2, 6]


@pytest.mark.parametrize("wrong", [
    {"kind": "TRACK"}, {"kind": None}, {"mountainStages": "2,5"}, {"mountainStages": [0]}, {"mountainStages": ["2"]},
    {"mountainStages": [True]}, {"year": None}, {"year": "2027"}, {"numberOfStages": None}])
def test_a_race_that_makes_no_sense_is_refused(wrong):
    with pytest.raises(ValueError):
        Competition.from_external_model({**SENT, **wrong})

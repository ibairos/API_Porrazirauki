"""A competition starts by itself at its start time."""
from datetime import datetime, timedelta, timezone

import pytest

from app import app
from app.database.repository import competition_repository
from app.database.repository.competition_repository import CompetitionRepository
from app.endpoints import endpoint_utils
from app.endpoints.competitions import competitions as competitions_module
from app.model import Competition

HEADERS = {"x-auth-token": "token"}
GIRO = {"code": "giro_2027", "year": 2027, "numberOfStages": 21}


def row(state="NOT_STARTED", starts_in=None):
    """A row of the competitions table: MySQL gives dates without a time zone."""
    starts_at = None if starts_in is None else (datetime.now(timezone.utc) + timedelta(seconds=starts_in)).replace(tzinfo=None)
    return {"name": "Giro", "year": 2027, "state": state, "code": "giro_2027", "number_of_stages": 21,
            "short_name": "GIRO", "last_stage": -1, "updating": 0, "logo_url": "", "starts_at": starts_at,
            "kind": "GRAND_TOUR", "mountain_stages": None}


@pytest.mark.parametrize("saved, starts_in, state, seconds", [
    ("NOT_STARTED", None, "NOT_STARTED", None),
    ("NOT_STARTED", 3600, "NOT_STARTED", 3600),
    ("NOT_STARTED", 0.5, "NOT_STARTED", 1),        # still open, so never "0 seconds left"
    ("NOT_STARTED", -1, "STARTED", None),
    ("STARTED", 3600, "STARTED", None),            # the admin closed it early
    ("STARTED", -3600, "STARTED", None),
    ("FINISHED", -3600, "FINISHED", None),
])
def test_the_state_follows_the_start_time_unless_the_admin_went_ahead(saved, starts_in, state, seconds):
    external = Competition.from_db_object(row(saved, starts_in)).get_external_model()
    assert (external["state"], external["secondsToStart"]) == (state, seconds)


@pytest.mark.parametrize("typed, utc, sent", [
    ("2027-05-08T13:00", datetime(2027, 5, 8, 11), "2027-05-08T13:00:00+02:00"),    # summer time
    ("2027-01-20T13:00", datetime(2027, 1, 20, 12), "2027-01-20T13:00:00+01:00"),   # winter time
    ("2027-05-08T12:00:00+01:00", datetime(2027, 5, 8, 11), "2027-05-08T13:00:00+02:00"),
])
def test_a_start_time_is_typed_in_spanish_time_and_saved_in_utc(mocker, typed, utc, sent):
    connection = mocker.patch.object(competition_repository, "DBAdapter").return_value.connection
    execute = connection.cursor.return_value.__enter__.return_value.execute

    CompetitionRepository().modify_competition(Competition.from_external_model(
        {**GIRO, "state": "NOT_STARTED", "startsAt": typed}))

    assert utc in execute.call_args.args[1]
    assert Competition.from_db_object({**row(), "starts_at": utc}).get_external_model()["startsAt"] == sent


def test_a_new_competition_keeps_its_start_time(mocker):
    connection = mocker.patch.object(competition_repository, "DBAdapter").return_value.connection
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = None  # there's no other with its code

    CompetitionRepository().create_competition(Competition.from_external_model(
        {**GIRO, "startsAt": "2027-05-08T13:00"}))

    sql, values = cursor.execute.call_args.args
    assert sql.startswith("INSERT") and datetime(2027, 5, 8, 11) in values


@pytest.fixture
def admin(mocker):
    utils = mocker.patch.object(endpoint_utils, "AuthRepository", autospec=True).return_value
    utils.get_uid.return_value, utils.admin_user.return_value = "me", True
    mocker.patch.object(endpoint_utils, "CompetitionRepository", autospec=True)
    mocker.patch.object(endpoint_utils, "LeagueRepository", autospec=True)
    return mocker.patch.object(competitions_module, "CompetitionRepository", autospec=True).return_value


@pytest.mark.parametrize("method", ["put", "post"])
@pytest.mark.parametrize("starts_at", ["tomorrow", "2027-05-08", "2027-02-30T13:00", 1809858000])
def test_a_start_time_that_is_not_one_is_refused(admin, method, starts_at):
    response = getattr(app.test_client(), method)(
        "/competitions", json={"competition": {**GIRO, "startsAt": starts_at}}, headers=HEADERS)

    assert response.status_code == 400
    admin.create_competition.assert_not_called()
    admin.modify_competition.assert_not_called()


@pytest.mark.parametrize("method, save", [("put", "create_competition"), ("post", "modify_competition")])
@pytest.mark.parametrize("starts_at", [None, ""])
def test_the_start_time_is_optional(admin, method, save, starts_at):
    response = getattr(app.test_client(), method)(
        "/competitions", json={"competition": {**GIRO, "startsAt": starts_at}}, headers=HEADERS)

    assert response.status_code == 200
    assert getattr(admin, save).call_args.args[0].starts_at is None

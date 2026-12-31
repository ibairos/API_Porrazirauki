"""What comes back when something goes wrong, and how to find it in the log."""
import runpy
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
from gunicorn.config import Config
from gunicorn.glogging import Logger
from werkzeug.test import EnvironBuilder

from app import app
from app.database.repository.exception import CompetitionExistsException, IncompleteResultsException, \
    RiderNotFoundException
from app.endpoints import endpoint_utils
from app.endpoints.competitions import competitions as competitions_module

HEADERS = {"x-auth-token": "token"}
GUNICORN_CONF = Path(__file__).parent.parent / "gunicorn.conf.py"


@pytest.fixture
def client():
    return app.test_client()


@pytest.fixture
def competitions(mocker):
    """The repository behind /competitions, for a player who is signed in."""
    for repository in ("AuthRepository", "CompetitionRepository", "LeagueRepository"):
        mocker.patch.object(endpoint_utils, repository, autospec=True)
    return mocker.patch.object(competitions_module, "CompetitionRepository", autospec=True).return_value


def test_an_unknown_address_gets_json(client):
    response = client.get("/nowhere")

    assert (response.status_code, response.mimetype) == (404, "application/json")
    assert "not found" in response.get_json()["message"]


def test_a_wrong_method_gets_json_and_the_ones_that_exist(client):
    response = client.delete("/competitions")

    assert (response.status_code, response.mimetype) == (405, "application/json")
    assert "not allowed" in response.get_json()["message"]
    assert {"GET", "POST", "PUT"} <= response.allow.as_set(preserve_casing=True)


def test_a_body_that_is_not_json_gets_json(client, competitions):
    response = client.post("/competitions", data="{", content_type="application/json", headers=HEADERS)

    assert (response.status_code, response.mimetype) == (400, "application/json")
    assert response.get_json()["message"]


def test_a_bug_gets_json_without_telling_what_broke_and_is_logged(client, competitions, caplog):
    competitions.get_competitions.side_effect = RuntimeError("table pz.secret is missing")

    response = client.get("/competitions", headers=HEADERS)

    assert (response.status_code, response.mimetype) == (500, "application/json")
    assert response.get_json() == {"message": "Internal Server Error"}
    assert "table pz.secret is missing" in caplog.text


@pytest.mark.parametrize("error, status, code", [
    (IncompleteResultsException, 502, {"code": "INCOMPLETE_RESULTS"}),
    (RiderNotFoundException, 428, {"code": "RIDER_NOT_FOUND"}),
    (CompetitionExistsException, 409, {})])
def test_an_error_that_the_web_app_explains_has_a_code(client, competitions, error, status, code):
    competitions.get_competitions.side_effect = error("what happened")

    response = client.get("/competitions", headers=HEADERS)

    assert response.status_code == status
    assert response.get_json(force=True) == {"description": "what happened", **code}


def test_errors_can_be_read_from_the_website(client):
    """Without this header the browser hides the answer from the web app."""
    response = client.get("/nowhere", headers={"Origin": "https://porrazirauki.ddns.net"})
    assert response.headers["Access-Control-Allow-Origin"]


def access_log_line(url, headers):
    """Make a request as gunicorn does and return the line it would write.

    Not with the test client: it gives the app a copy of the environ, and
    gunicorn finds the id in the one it gave.
    """
    environ = EnvironBuilder(url, headers=headers).get_environ()
    app(environ, lambda *args: None).close()
    logger = Logger(Config())
    atoms = logger.atoms(SimpleNamespace(status="200 OK", headers=[], sent=0), SimpleNamespace(headers=[]),
                         environ, timedelta())
    return runpy.run_path(str(GUNICORN_CONF))["access_log_format"] % logger.atoms_wrapper_class(atoms)


def test_the_access_log_shows_the_id_that_came_with_the_request():
    assert access_log_line("/nowhere", {"X-Request-ID": "from-nginx"}).endswith("[ReqID:from-nginx]")


def test_a_request_without_id_gets_its_own_and_both_logs_show_it(competitions, caplog):
    competitions.get_competitions.return_value = []
    caplog.set_level("INFO")
    ids = set()

    for _ in range(2):
        caplog.clear()
        line = access_log_line("/competitions", HEADERS)
        [request_id] = {record.request_id for record in caplog.records}

        assert line.endswith(f"[ReqID:{request_id}]")
        ids.add(request_id)

    assert len(ids) == 2

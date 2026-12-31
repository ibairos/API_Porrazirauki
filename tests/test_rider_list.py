"""The list of riders of a race: its order, what a new one would change, and that it changes all of it or nothing."""
import pytest

from app import app
from app.database.repository.riders_poll_repository import RidersPollRepository
from app.database.repository.team_repository import TeamRepository
from app.endpoints import endpoint_utils
from tests.memory_db import Connection, request_db

HEADERS = {"x-auth-token": "token"}
URL = "/riders/giro"
PREVIEW_URL = "/riders/giro/preview"
TABLES = """
CREATE TABLE competitions (
  id INTEGER PRIMARY KEY, name TEXT, year INT, state TEXT, code TEXT, number_of_stages INT, short_name TEXT,
  last_stage INT, logo_url TEXT, starts_at TEXT, kind TEXT, mountain_stages TEXT, features TEXT,
  points_updated_at TEXT);
CREATE TABLE questions (id INTEGER PRIMARY KEY, competition_id INT);
CREATE TABLE rider_names (id INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE rider_name_synonyms (id INTEGER PRIMARY KEY, synonym TEXT, preferred_name_id INT);
CREATE TABLE riders (id INTEGER PRIMARY KEY, rider_name_id INT, country TEXT, img TEXT, link TEXT);
CREATE TABLE team_names (id INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE team_name_synonyms (id INTEGER PRIMARY KEY, synonym TEXT, preferred_name_id INT);
CREATE TABLE teams (id INTEGER PRIMARY KEY, team_name_id INT, year INT, img TEXT, link TEXT);
CREATE TABLE rider_memberships (id INTEGER PRIMARY KEY, rider_id INT, team_id INT, competition_id INT);
CREATE TABLE rider_inscriptions (
  id INTEGER PRIMARY KEY, rider_membership_id INT, value REAL, points INT, ideal BOOLEAN);
CREATE TABLE riders_poll (id INTEGER PRIMARY KEY, user_membership_id INT, competition_id INT, rider_inscription_id INT);

INSERT INTO competitions (id, code, year, number_of_stages, kind, state, last_stage) VALUES
  (1, 'giro', 2027, 21, 'GRAND_TOUR', 'NOT_STARTED', -1), (2, 'tour', 2027, 21, 'GRAND_TOUR', 'STARTED', 3);
INSERT INTO rider_names VALUES (11, 'Juan AYUSO PESQUERA'), (12, 'Isaac DEL TORO'), (13, 'Mikel LANDA MEANA'),
  (14, 'Tadej POGAČAR');
INSERT INTO rider_name_synonyms VALUES (1, 'Juan AYUSO', 11);
INSERT INTO riders (id, rider_name_id) VALUES (1, 11), (2, 12), (3, 13), (4, 14);
INSERT INTO team_names VALUES (21, 'UAE'), (22, 'Soudal'), (23, 'Lidl');
INSERT INTO teams (id, team_name_id, year) VALUES (31, 21, 2027), (32, 22, 2027), (33, 23, 2026);
-- Ayuso and Landa are in the Giro; Landa is in two lineups, one of them of another league, and also in the Tour.
INSERT INTO rider_memberships VALUES (41, 1, 31, 1), (43, 3, 32, 1), (49, 3, 32, 2);
INSERT INTO rider_inscriptions VALUES (51, 41, 20, 0, 0), (53, 43, 12.5, 0, 0), (59, 49, 9, 0, 0);
INSERT INTO riders_poll (user_membership_id, competition_id, rider_inscription_id) VALUES
  (7, 1, 51), (7, 1, 53), (8, 1, 53), (7, 2, 59);
"""


def rider(name, team="UAE", value=5):
    return {"name": name, "team": team, "value": value}


@pytest.fixture
def client():
    return app.test_client()


@pytest.fixture
def auth(mocker):
    return mocker.patch.object(endpoint_utils, "AuthRepository", autospec=True).return_value


@pytest.fixture
def database(mocker, auth):
    with request_db(mocker, TABLES) as database:
        yield database


def everything(database):
    """Who is in each race, for how much, and in which lineups."""
    def rows(sql):
        return [tuple(row) for row in database.execute(sql)]

    return (rows("SELECT competition_id, rider_id, team_id, value FROM rider_memberships "
                 # Also those who were left halfway.
                 "LEFT JOIN rider_inscriptions ON rider_membership_id=rider_memberships.id ORDER BY 1, 2"),
            rows("SELECT competition_id, user_membership_id, rider_inscription_id FROM riders_poll ORDER BY 1, 2, 3"),
            rows("SELECT COUNT(*) FROM riders"))


def names(riders):
    return [rider["name"] for rider in riders]


# ---- The order, for the stats and the lineup ---------------------------------

def test_the_most_expensive_come_first_and_the_ones_that_cost_the_same_by_name(client, database):
    # They cost the same as Landa, and are saved after him in no order.
    database.executescript(
        "INSERT INTO rider_names VALUES (15, 'Élie GESBERT'); INSERT INTO riders (id, rider_name_id) VALUES (5, 15);"
        "INSERT INTO rider_memberships VALUES (44, 4, 31, 1), (45, 2, 31, 1), (46, 5, 31, 1);"
        "INSERT INTO rider_inscriptions VALUES (54, 44, 12.5, 0, 0), (55, 45, 12.5, 0, 0), (56, 46, 12.5, 0, 0);")

    response = client.get("/stats/giro", headers=HEADERS)

    assert names(response.get_json()) == [
        "Juan AYUSO PESQUERA", "Élie GESBERT", "Isaac DEL TORO", "Mikel LANDA MEANA", "Tadej POGAČAR"]


# ---- PUT /riders/<code> ----------------------------------------------------

def test_the_list_takes_the_place_of_the_one_the_race_had(client, database):
    response = client.put(URL, json={"riders": [rider("Juan AYUSO", value=25), rider("Isaac DEL TORO")]},
                          headers=HEADERS)

    assert response.status_code == 200
    riders, picks, _ = everything(database)
    # Ayuso keeps his value; Landa leaves this race and its lineups, and stays in the Tour.
    assert riders == [(1, 1, 31, 20.0), (1, 2, 31, 5.0), (2, 3, 32, 9.0)]
    assert picks == [(1, 7, 51), (2, 7, 59)]


@pytest.mark.parametrize("repository, method", [
    (TeamRepository, "delete_rider_membership"),                  # the very last step
    (RidersPollRepository, "delete_rider_inscription_polls")])    # with the new ones already in
def test_a_failure_halfway_leaves_the_race_as_it_was(client, database, mocker, repository, method):
    before = everything(database)
    mocker.patch.object(repository, method, side_effect=RuntimeError("The database went away"))

    response = client.put(URL, json={"riders": [rider("Isaac DEL TORO")]}, headers=HEADERS)

    assert response.status_code == 500
    assert everything(database) == before


def test_two_lists_of_the_same_race_take_turns(client, database, mocker):
    asked = []
    mocker.patch.object(Connection, "begin", lambda _: asked.append("begin"))
    database.set_trace_callback(asked.append)

    assert client.put(URL, json={"riders": [rider("Isaac DEL TORO")]}, headers=HEADERS).status_code == 200

    # Before reading who is in it: the second one has to see what the first one did.
    assert "FOR UPDATE" in asked[asked.index("begin") + 1]


@pytest.mark.parametrize("url, call", [(URL, "put"), (PREVIEW_URL, "post")])
@pytest.mark.parametrize("body", [
    {},
    {"riders": []},
    {"riders": None},
    {"riders": [rider("Juan AYUSO"), rider("")]},
    {"riders": [rider("Juan AYUSO"), rider("Isaac DEL TORO", team=" ")]},
    {"riders": [rider("Juan AYUSO"), rider("Isaac DEL TORO", team=None)]},
    {"riders": [rider("Juan AYUSO", value=None)]},
    {"riders": [rider("Juan AYUSO", value="5")]},
    {"riders": [rider("Juan AYUSO", value=0)]},
    {"riders": [rider("Juan AYUSO", value=float("nan"))]},
    {"riders": [rider("Juan AYUSO", value=float("inf"))]}])
def test_an_empty_or_half_read_list_is_refused(client, database, url, call, body):
    before = everything(database)

    response = getattr(client, call)(url, json=body, headers=HEADERS)

    assert response.status_code == 400
    assert response.get_json(force=True)["description"]
    assert everything(database) == before


@pytest.mark.parametrize("unknown", [rider("Mikel LANDA"), rider("Isaac DEL TORO", team="Lidl")])
def test_a_list_with_a_name_nobody_knows_changes_nothing(client, database, unknown):
    before = everything(database)

    response = client.put(URL, json={"riders": [rider("Isaac DEL TORO"), unknown]}, headers=HEADERS)

    assert response.status_code == 428
    assert everything(database) == before


# ---- POST /riders/<code>/preview -------------------------------------------

def preview(client, *riders):
    response = client.post(PREVIEW_URL, json={"riders": list(riders)}, headers=HEADERS)
    assert response.status_code == 200
    return response.get_json()


def test_the_preview_says_who_comes_in_who_stays_and_who_goes(client, database):
    before = everything(database)

    result = preview(client, rider("Isaac DEL TORO", value=22.5), rider("Juan AYUSO", value=25))

    assert result == {
        "newRiders": [{"name": "Isaac DEL TORO", "team": "UAE", "value": 22.5}],
        # With the name and the value he has in the race, and the value of the list.
        "keptRiders": [{"name": "Juan AYUSO PESQUERA", "team": "UAE", "value": 20.0, "listedValue": 25}],
        "removedRiders": [{"name": "Mikel LANDA MEANA", "team": "Soudal", "value": 12.5, "lineups": 2}],
        "unknownRiders": [],
        "unknownTeams": [],
    }
    assert everything(database) == before


def test_who_goes_may_be_in_no_lineup(client, database):
    database.execute("DELETE FROM riders_poll WHERE competition_id=1")

    assert [r["lineups"] for r in preview(client, rider("Isaac DEL TORO"))["removedRiders"]] == [0, 0]


def test_the_preview_has_every_unknown_name_once(client, database):
    result = preview(client, rider("Mikel LANDA"), rider("Isaac TORO", team="UAE Emirates"), rider("Mikel LANDA"),
                     rider("Juan AYUSO", team="UAE Emirates"), rider("Isaac DEL TORO", team="Lidl"))

    assert [r["riderName"] for r in result["unknownRiders"]] == ["Mikel LANDA", "Isaac TORO"]
    # Closest first, each one compared with its own name.
    suggestions = [r["synonyms"][0] for r in result["unknownRiders"]]
    assert [s["preferredNameId"] for s in suggestions] == [13, 12]
    assert all(0.8 < s["distance"] < 1 for s in suggestions)
    # Lidl is a team, but not of 2027.
    assert [t["teamName"] for t in result["unknownTeams"]] == ["Lidl", "UAE Emirates"]
    assert {s["synonym"] for t in result["unknownTeams"] for s in t["synonyms"]} == {"UAE", "Soudal"}


def test_a_rider_with_two_names_on_the_list_counts_once(client, database):
    result = preview(client, rider("Juan AYUSO"), rider("Juan AYUSO PESQUERA"), rider("Isaac DEL TORO"),
                     rider("Isaac DEL TORO"))

    assert (names(result["newRiders"]), names(result["keptRiders"])) == (["Isaac DEL TORO"], ["Juan AYUSO PESQUERA"])


def test_not_every_known_name_is_suggested(client, database):
    database.executemany("INSERT INTO rider_names VALUES (?, ?)", [(i, f"Rider {i}") for i in range(100, 150)])

    assert len(preview(client, rider("Rider X"))["unknownRiders"][0]["synonyms"]) == 20


@pytest.mark.parametrize("url, call", [("/riders/tour", "put"), ("/riders/tour/preview", "post")])
def test_a_race_that_has_started_keeps_its_riders(client, database, url, call):
    before = everything(database)

    response = getattr(client, call)(url, json={"riders": [rider("Isaac DEL TORO")]}, headers=HEADERS)

    assert response.get_json(force=True)["code"] == "COMPETITION_STARTED"
    assert everything(database) == before


@pytest.mark.parametrize("url, call", [(URL, "put"), (PREVIEW_URL, "post")])
def test_only_the_admin_adds_riders(client, database, auth, url, call):
    auth.admin_user.return_value = False
    before = everything(database)

    response = getattr(client, call)(url, json={"riders": [rider("Isaac DEL TORO")]}, headers=HEADERS)

    assert response.status_code == 403
    assert everything(database) == before

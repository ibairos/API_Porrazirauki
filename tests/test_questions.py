"""The questions of a race: changing them before the start keeps what the players chose, whenever it still can."""
import pytest

from app import app
from app.database.repository.question_repository import QuestionRepository
from app.database.repository.questions_poll_repository import QuestionsPollRepository
from app.endpoints import endpoint_utils
from tests.memory_db import Connection, request_db

HEADERS = {"x-auth-token": "token"}
TABLES = """
CREATE TABLE competitions (
  id INTEGER PRIMARY KEY, name TEXT, year INT, state TEXT, code TEXT, number_of_stages INT, short_name TEXT,
  last_stage INT, logo_url TEXT, starts_at TEXT, kind TEXT, mountain_stages TEXT, features TEXT,
  points_updated_at TEXT);
CREATE TABLE questions (id INTEGER PRIMARY KEY, competition_id INT, text TEXT, state TEXT, answer_id INT);
CREATE TABLE answers (id INTEGER PRIMARY KEY, question_id INT, text TEXT);
CREATE TABLE questions_poll (
  id INTEGER PRIMARY KEY, user_membership_id INT, question_id INT, competition_id INT, answer INT);
CREATE TABLE rider_memberships (id INTEGER PRIMARY KEY, rider_id INT, competition_id INT);
CREATE TABLE rider_inscriptions (id INTEGER PRIMARY KEY, rider_membership_id INT);
CREATE TABLE points (id INTEGER PRIMARY KEY, rider_inscription_id INT, stage INT);

INSERT INTO competitions (id, code, year, number_of_stages, kind, state, last_stage) VALUES
  (1, 'giro', 2027, 21, 'GRAND_TOUR', 'NOT_STARTED', -1), (2, 'tour', 2026, 21, 'GRAND_TOUR', 'STARTED', 3),
  (3, 'sanremo', 2027, 1, 'ONE_DAY', 'NOT_STARTED', -1);
INSERT INTO questions VALUES (1, 1, 'Winner?', 'NOT_ANSWERED', NULL), (2, 1, 'Sprinter?', 'NOT_ANSWERED', NULL),
  (3, 2, 'Winner?', 'ANSWERED', 30), (4, 2, 'Climber?', 'NOT_ANSWERED', NULL);
INSERT INTO answers VALUES (10, 1, 'Ayuso'), (11, 1, 'Landa'), (12, 1, 'Roglic'), (20, 2, 'Milan'), (21, 2, 'Kooij'),
  (30, 3, 'Pogacar'), (31, 3, 'Vingegaard'), (40, 4, 'Ciccone'), (41, 4, 'Martinez');
-- Two players in the Giro: one chose Ayuso and Milan, and the other one Landa.
INSERT INTO questions_poll (user_membership_id, question_id, competition_id, answer) VALUES
  (7, 1, 1, 10), (7, 2, 1, 20), (8, 1, 1, 11), (7, 3, 2, 30), (7, 4, 2, 40);
"""
GIRO = [("Winner?", ["Ayuso", "Landa", "Roglic"]), ("Sprinter?", ["Milan", "Kooij"])]
TOUR = [("Winner?", ["Pogacar", "Vingegaard"]), ("Climber?", ["Ciccone", "Martinez"])]
PICKS = [(7, 1, 10), (7, 2, 20), (7, 3, 30), (7, 4, 40), (8, 1, 11)]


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


def rows(database, sql, *params):
    return [tuple(row) for row in database.execute(sql, params)]


def questions(database, competition_id=1):
    return [(text, [answer for answer, in rows(database, "SELECT text FROM answers WHERE question_id=? ORDER BY id", i)])
            for i, text in rows(database, "SELECT id, text FROM questions WHERE competition_id=? ORDER BY id",
                                competition_id)]


def picks(database):
    return rows(database, "SELECT user_membership_id, question_id, answer FROM questions_poll ORDER BY 1, 2")


def everything(database):
    return (rows(database, "SELECT * FROM questions ORDER BY id"), rows(database, "SELECT * FROM answers ORDER BY id"),
            picks(database), rows(database, "SELECT points_updated_at FROM competitions"))


def question(text, *answers):
    """Each answer is a text, or an id and a text if the question already had it."""
    return {"question": {"text": text, "answers": [
        {"text": answer} if isinstance(answer, str) else {"answerId": answer[0], "text": answer[1]}
        for answer in answers]}}


# ---- what the admin sees ----------------------------------------------------

def test_the_admin_sees_how_many_times_each_question_was_answered_but_not_what(client, database):
    response = client.get("/questions/giro", headers=HEADERS)

    assert response.status_code == 200
    winner, sprinter = response.get_json()
    assert winner == {
        "questionId": 1, "state": "NOT_ANSWERED", "text": "Winner?", "answerId": None, "timesAnswered": 2,
        "answers": [{"answerId": 10, "text": "Ayuso", "selected": False},
                    {"answerId": 11, "text": "Landa", "selected": False},
                    {"answerId": 12, "text": "Roglic", "selected": False}]}
    assert (sprinter["text"], sprinter["timesAnswered"]) == ("Sprinter?", 1)


def test_a_question_nobody_has_answered(client, database):
    database.execute("DELETE FROM questions_poll WHERE question_id=2")
    assert [q["timesAnswered"] for q in client.get("/questions/giro", headers=HEADERS).get_json()] == [2, 0]


# ---- who has something to answer --------------------------------------------

def have_to_answer(code="giro"):
    with app.app_context():
        return [player for player in (7, 8, 9) if QuestionsPollRepository().has_questions_to_answer(player, code)]


def test_whoever_lacks_any_answer_has_something_to_answer(client, database):
    # The second one has one of the two, and the third one none.
    assert have_to_answer() == [8, 9]
    assert have_to_answer("tour") == [8, 9]
    assert have_to_answer("sanremo") == []  # it has no questions


@pytest.mark.parametrize("url, body", [
    ("/questions/giro", question("Youngest?", "Seixas", "Del Toro")),
    ("/questions/giro/question/1", question("Winner?", (11, "Landa"), (12, "Roglic")))])  # not the one they chose
def test_a_change_can_leave_something_to_answer_to_whoever_was_done(client, database, url, body):
    assert client.put(url, json=body, headers=HEADERS).status_code == 200
    assert have_to_answer() == [7, 8, 9]


# ---- adding and editing -----------------------------------------------------

def test_a_question_is_added(client, database):
    response = client.put("/questions/giro", json=question(" Youngest? ", "Seixas ", "Del Toro"), headers=HEADERS)

    assert response.status_code == 200
    assert questions(database) == GIRO + [("Youngest?", ["Seixas", "Del Toro"])]
    assert rows(database, "SELECT state, answer_id FROM questions ORDER BY id DESC LIMIT 1") == [("NOT_ANSWERED", None)]


def test_rewording_keeps_what_was_chosen(client, database):
    body = question("Who wins?", (10, "Juan Ayuso"), (11, "Landa"), (12, "Roglic"), "Del Toro")

    assert client.put("/questions/giro/question/1", json=body, headers=HEADERS).status_code == 200

    assert questions(database) == [("Who wins?", ["Juan Ayuso", "Landa", "Roglic", "Del Toro"]), GIRO[1]]
    assert picks(database) == PICKS
    assert questions(database, 2) == TOUR


def test_whoever_chose_an_answer_that_goes_has_to_answer_again(client, database):
    body = question("Winner?", (11, "Landa"), (12, "Roglic"))

    assert client.put("/questions/giro/question/1", json=body, headers=HEADERS).status_code == 200

    assert questions(database) == [("Winner?", ["Landa", "Roglic"]), GIRO[1]]
    # Only that question of that player.
    assert picks(database) == [pick for pick in PICKS if pick != (7, 1, 10)]


@pytest.mark.parametrize("url", ["/questions/giro", "/questions/giro/question/1"])
@pytest.mark.parametrize("body", [
    {},
    {"question": None},
    {"question": {"text": "Winner?"}},
    question("", "A", "B"),
    question("  ", "A", "B"),
    question(None, "A", "B"),
    question(5, "A", "B"),
    question("Winner?"),
    question("Winner?", "A"),
    question("Winner?", "A", " "),
    question("Winner?", "Ayuso", " ayuso"),
    question("x" * 101, "A", "B"),
    question("Winner?", "A", "x" * 101),
    question("Winner?", "A", (20, "Milan")),               # of another question
    question("Winner?", "A", (99, "Nobody")),
    question("Winner?", (10, "Ayuso"), (10, "Landa"))])    # the same one with two names
def test_half_a_question_is_refused(client, database, url, body):
    before = everything(database)

    response = client.put(url, json=body, headers=HEADERS)

    assert response.status_code == 400
    assert response.get_json(force=True)["description"]
    assert everything(database) == before


def test_the_longest_texts_fit(client, database):
    body = question("x" * 100, "y" * 100, "B")
    assert client.put("/questions/giro/question/2", json=body, headers=HEADERS).status_code == 200


def test_a_new_question_has_no_answers_of_another_one(client, database):
    body = question("Again?", (10, "Ayuso"), "B")
    assert client.put("/questions/giro", json=body, headers=HEADERS).status_code == 400


# ---- deleting ---------------------------------------------------------------

def test_a_question_goes_with_what_was_answered(client, database):
    assert client.delete("/questions/giro/question/1", headers=HEADERS).status_code == 200

    assert questions(database) == [GIRO[1]]
    assert picks(database) == [pick for pick in PICKS if pick[1] != 1]
    assert rows(database, "SELECT COUNT(*) FROM answers") == [(6,)]


# ---- copying ----------------------------------------------------------------

def test_the_questions_of_another_race_are_added_once(client, database):
    first = client.post("/questions/giro/copy", json={"from": "tour"}, headers=HEADERS)
    second = client.post("/questions/giro/copy", json={"from": "tour"}, headers=HEADERS)

    assert (first.get_json(), second.get_json()) == ({"copied": 1}, {"copied": 0})
    # It already had "Winner?", with its own answers.
    assert questions(database) == GIRO + [TOUR[1]]
    assert questions(database, 2) == TOUR
    assert picks(database) == PICKS


def test_what_was_right_in_the_other_race_is_not_copied(client, database):
    database.execute("DELETE FROM questions WHERE competition_id=1")
    database.commit()

    assert client.post("/questions/giro/copy", json={"from": "tour"}, headers=HEADERS).get_json() == {"copied": 2}

    assert questions(database) == TOUR
    assert rows(database, "SELECT DISTINCT state, answer_id FROM questions WHERE competition_id=1") \
        == [("NOT_ANSWERED", None)]


def test_a_race_without_questions_does_not_get_them_from_another(client, database):
    before = everything(database)

    assert client.post("/questions/sanremo/copy", json={"from": "tour"}, headers=HEADERS).status_code == 400

    assert everything(database) == before


@pytest.mark.parametrize("body", [{}, {"from": "vuelta"}])
def test_there_must_be_a_race_to_copy_from(client, database, body):
    assert client.post("/questions/giro/copy", json=body, headers=HEADERS).status_code == 400
    assert questions(database) == GIRO


# ---- all or nothing, and who and when ---------------------------------------

CHANGES = [
    ("put", "/questions/giro", question("Youngest?", "Seixas", "Del Toro")),
    ("put", "/questions/giro/question/1", question("Who?", (11, "Mikel Landa"), "Del Toro")),
    ("delete", "/questions/giro/question/1", None),
    ("post", "/questions/giro/copy", {"from": "tour"}),
]


@pytest.mark.parametrize("method, url, body", CHANGES)
def test_a_failure_halfway_changes_nothing(client, database, mocker, method, url, body):
    before = everything(database)
    mocker.patch("app.database.repository.question_repository.db_commit", side_effect=RuntimeError("It went away"))

    assert client.open(url, method=method.upper(), json=body, headers=HEADERS).status_code == 500

    assert everything(database) == before


@pytest.mark.parametrize("method, url, body", CHANGES)
def test_the_pool_knows_that_it_is_a_single_change(client, database, mocker, method, url, body):
    """Otherwise it answers a lost connection by going on with a new one, without what was already written."""
    begin = mocker.spy(Connection, "begin")

    assert client.open(url, method=method.upper(), json=body, headers=HEADERS).status_code == 200

    assert begin.call_count == 1


def test_a_copy_that_fails_with_the_second_question_does_not_leave_the_first(client, database, mocker):
    database.execute("DELETE FROM questions WHERE competition_id=1")
    database.commit()
    add_question = QuestionRepository.add_question

    def fail_with_the_second(self, code, new):
        if new.text == "Climber?":
            raise RuntimeError("The database went away")
        add_question(self, code, new)

    mocker.patch.object(QuestionRepository, "add_question", fail_with_the_second)

    assert client.post("/questions/giro/copy", json={"from": "tour"}, headers=HEADERS).status_code == 500

    assert questions(database) == []


@pytest.mark.parametrize("method, url, body", [
    (method, url.replace("giro", "tour").replace("question/1", "question/3"), body and {**body, "from": "giro"})
    for method, url, body in CHANGES])
def test_nothing_changes_once_the_race_has_started(client, database, method, url, body):
    before = everything(database)

    response = client.open(url, method=method.upper(), json=body, headers=HEADERS)

    assert response.get_json(force=True)["code"] == "COMPETITION_STARTED"
    assert everything(database) == before


@pytest.mark.parametrize("method, url, body", CHANGES + [
    ("get", "/questions/giro", None),
    ("post", "/answers/tour", {"answers": [{"questionId": 4, "answerId": 41}]})])
def test_only_the_admin(client, database, auth, method, url, body):
    auth.admin_user.return_value = False
    before = everything(database)

    assert client.open(url, method=method.upper(), json=body, headers=HEADERS).status_code == 403

    assert everything(database) == before


@pytest.mark.parametrize("method, body", [("put", question("Who?", "A", "B")), ("delete", None)])
@pytest.mark.parametrize("question_id", [3, 99])
def test_a_question_of_another_race_is_not_there(client, database, method, body, question_id):
    before = everything(database)

    response = client.open(f"/questions/giro/question/{question_id}", method=method.upper(), json=body, headers=HEADERS)

    assert response.status_code == 404
    assert everything(database) == before


# ---- the right answers ------------------------------------------------------

def mark(client, *pairs):
    return client.post("/answers/tour", headers=HEADERS,
                       json={"answers": [{"questionId": question_id, "answerId": answer} for question_id, answer in pairs]})


def right_answers(database):
    return rows(database, "SELECT id, state, answer_id FROM questions WHERE competition_id=2 ORDER BY id")


@pytest.mark.parametrize("pairs, expected", [
    ([(4, 41)], [(3, "ANSWERED", 30), (4, "ANSWERED", 41)]),
    ([(3, 31)], [(3, "ANSWERED", 31), (4, "NOT_ANSWERED", None)]),
    ([(3, None)], [(3, "NOT_ANSWERED", None), (4, "NOT_ANSWERED", None)]),
    ([(3, None), (4, 40)], [(3, "NOT_ANSWERED", None), (4, "ANSWERED", 40)])])
def test_the_right_answers_are_marked_as_they_are_known(client, database, pairs, expected):
    assert mark(client, *pairs).status_code == 200

    assert right_answers(database) == expected
    # The standings have changed.
    assert rows(database, "SELECT code FROM competitions WHERE points_updated_at IS NOT NULL") == [("tour",)]


@pytest.mark.parametrize("pairs", [
    [(4, 30)],              # an answer of another question
    [(4, 41), (1, 10)],     # a question of another race
    [(1, None)],
    [(4, 40), (4, 41)],
    [(4, "41")]])
def test_a_right_answer_that_cannot_be_is_refused(client, database, pairs):
    before = everything(database)

    assert mark(client, *pairs).status_code == 400

    assert everything(database) == before


def test_a_player_cannot_leave_a_question_without_an_answer(client, database, mocker):
    mocker.patch.object(endpoint_utils, "LeagueRepository", autospec=True).return_value.user_in_league.return_value = True
    body = {"answers": [{"questionId": 1, "answerId": None}]}

    assert client.put("/answers/giro/7", json=body, headers=HEADERS).status_code == 400

    assert picks(database) == PICKS

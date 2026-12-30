"""What players may submit and see, and whose account a sign-in opens.

Requests go through the real Flask routes. Repositories are replaced with
autospec mocks, so each test can assert that a rejected request never
reached a write method.
"""
import pytest

from app import app
from app.common.rules import CAPTAIN, GRAND_TOUR, JERSEYS, ONE_DAY, ONE_WEEK, QUESTIONS
from app.database.repository import auth_repository
from app.endpoints import endpoint_utils
from app.endpoints.answers import answers as answers_module
from app.endpoints.auth import sign_in as sign_in_module, sign_out as sign_out_module, sign_up as sign_up_module
from app.endpoints.leagues import leagues as leagues_module, memberships as memberships_module
from app.endpoints.lineups import lineups as lineups_module
from app.endpoints.palmares import palmares as palmares_module
from app.endpoints.points import points as points_module
from app.endpoints.questions import questions as questions_module
from app.endpoints.standings import standings as standings_module
from app.model import AllLineupsItem, Answer, Competition, PlayerProgress, Question, QuestionState, Rider, \
    StageStandings, StandingsItem

HEADERS = {"x-auth-token": "token"}
LINEUP_URL = "/lineups/tour/7"
ANSWERS_URL = "/answers/tour/7"


@pytest.fixture
def client():
    return app.test_client()


@pytest.fixture
def api(mocker):
    """Mocked repositories: player "me" is signed in, in league 7, before the start.

    The race has riders 1-13 at 12.5 each (12 of them cost exactly 150) and
    rider 99 at 12.6 (which makes any lineup go over budget).
    """
    class Api:
        auth = mocker.patch.object(endpoint_utils, "AuthRepository", autospec=True).return_value
        competitions = mocker.patch.object(endpoint_utils, "CompetitionRepository", autospec=True).return_value
        leagues = mocker.patch.object(endpoint_utils, "LeagueRepository", autospec=True).return_value
        riders = mocker.patch.object(lineups_module, "RiderRepository", autospec=True).return_value
        lineups = mocker.patch.object(lineups_module, "RidersPollRepository", autospec=True).return_value
        questions = mocker.patch.object(answers_module, "QuestionRepository", autospec=True).return_value
        answers = mocker.patch.object(answers_module, "QuestionsPollRepository", autospec=True).return_value
        answered = mocker.patch.object(answers_module, "CompetitionRepository", autospec=True).return_value

        def set_state(self, state, kind=GRAND_TOUR, features=None):
            self.competitions.get_competition.return_value = Competition(
                "Tour", 2026, state, "tour", 21, "TDF", "", kind=kind, mountain_stages=[2], features=features)

    api = Api()
    api.set_state("NOT_STARTED")
    api.auth.get_uid.return_value = "me"
    api.leagues.user_in_league.return_value = True
    api.riders.get_riders_by_competition.return_value = \
        [make_rider(i, 12.5) for i in range(1, 14)] + [make_rider(99, 12.6)]
    api.questions.get_questions_by_competition.return_value = [
        Question(1, QuestionState.NOT_ANSWERED, "Winner?", [Answer(10, "A"), Answer(11, "B")], None),
        Question(2, QuestionState.NOT_ANSWERED, "Sprinter?", [Answer(20, "C"), Answer(21, "D")], None),
    ]
    api.lineups.get_lineups.return_value = []
    api.lineups.get_lineups_by_stage.return_value = []
    api.answers.get_all_answers.return_value = []
    return api


def make_rider(rider_id, value):
    return Rider(rider_id, f"Rider {rider_id}", "Team", value, 0, -1, "", "", "")


def lineup_of(*rider_ids, captain=1, **extra):
    return {"riders": [{"riderId": rider_id, **extra} for rider_id in rider_ids], "captainId": captain}


def answers_of(*pairs):
    return {"answers": [{"questionId": question, "answerId": answer} for question, answer in pairs]}


# ---- PUT /lineups ---------------------------------------------------------

def test_a_full_lineup_worth_exactly_the_budget_is_saved(client, api):
    response = client.put(LINEUP_URL, json=lineup_of(*range(1, 13), captain=12), headers=HEADERS)

    assert response.status_code == 200
    uid, code, league_id, riders, captain_id = api.lineups.save_user_lineups.call_args.args
    assert (uid, code, league_id, captain_id) == ("me", "tour", 7, 12)
    assert [rider.rider_id for rider in riders] == list(range(1, 13))


@pytest.mark.parametrize("state", ["STARTED", "FINISHED"])
@pytest.mark.parametrize("url, body", [
    (LINEUP_URL, lineup_of(*range(1, 13))),
    (ANSWERS_URL, answers_of((1, 10), (2, 21))),
])
def test_picks_are_rejected_once_the_race_has_started(client, api, state, url, body):
    api.set_state(state)

    response = client.put(url, json=body, headers=HEADERS)

    assert response.status_code == 400
    assert response.get_json(force=True)["code"] == "COMPETITION_STARTED"
    api.lineups.save_user_lineups.assert_not_called()
    api.answers.save_user_answers.assert_not_called()


@pytest.mark.parametrize("body, reason", [
    (lineup_of(), "must have 12"),
    (lineup_of(*range(1, 12)), "must have 12"),
    (lineup_of(*range(1, 14)), "must have 12"),
    (lineup_of(*range(1, 12), 1), "more than once"),
    (lineup_of(*range(1, 12), 500), "not in this competition"),
    (lineup_of(*range(1, 12), None), "not in this competition"),
    (lineup_of(*range(1, 12), [1]), "not in this competition"),
    (lineup_of(*range(1, 12), 99), "over budget"),
    # The value the client claims must not matter.
    (lineup_of(*range(1, 12), 99, value=0.1), "over budget"),
    ({"riders": lineup_of(*range(1, 13))["riders"]}, "as captain"),  # what the web sent before captains
    (lineup_of(*range(1, 13), captain=None), "as captain"),
    (lineup_of(*range(1, 13), captain=13), "as captain"),            # in the race, not in the lineup
    (lineup_of(*range(1, 13), captain=[1]), "as captain"),
])
def test_a_lineup_that_breaks_the_rules_is_rejected(client, api, body, reason):
    response = client.put(LINEUP_URL, json=body, headers=HEADERS)

    assert response.status_code == 400
    assert reason in response.get_json(force=True)["description"]
    api.lineups.save_user_lineups.assert_not_called()


@pytest.mark.parametrize("kind", [ONE_WEEK, ONE_DAY])
@pytest.mark.parametrize("riders, status, reason", [
    (range(1, 9), 200, None),              # 8 at 12.5 cost exactly 100
    (range(1, 13), 400, "must have 8"),
    ([*range(1, 8), 99], 400, "over budget")])
def test_a_lineup_for_a_shorter_race_has_8_riders_within_100_million(client, api, kind, riders, status, reason):
    api.set_state("NOT_STARTED", kind)

    response = client.put(LINEUP_URL, json=lineup_of(*riders), headers=HEADERS)

    assert response.status_code == status
    assert api.lineups.save_user_lineups.called == (status == 200)
    if reason:
        assert reason in response.get_json(force=True)["description"]


@pytest.mark.parametrize("captain", [None, 3, [1], 500])
def test_a_race_without_captain_saves_none_whatever_the_page_sends(client, api, captain):
    api.set_state("NOT_STARTED", features=[QUESTIONS])
    response = client.put(LINEUP_URL, json=lineup_of(*range(1, 13), captain=captain), headers=HEADERS)
    assert response.status_code == 200
    assert api.lineups.save_user_lineups.call_args.args[-1] is None


# ---- PUT /answers ---------------------------------------------------------

@pytest.mark.parametrize("pairs", [[(1, 10), (2, 21)], [(1, 10)]])
def test_valid_answers_are_saved(client, api, pairs):
    response = client.put(ANSWERS_URL, json=answers_of(*pairs), headers=HEADERS)

    assert response.status_code == 200
    saved = api.answers.save_user_answers.call_args.args[3]
    assert [(answer.question_id, answer.answer_id) for answer in saved] == pairs


@pytest.mark.parametrize("body, reason", [
    (answers_of((1, 10), (1, 10)), "more than once"),        # the same hit, scored twice
    (answers_of((1, 10), (1, 11)), "more than once"),        # every option, so one must hit
    (answers_of((1, 10), (3, 30)), "not in this competition"),
    (answers_of((1, 20)), "does not belong"),
    (answers_of((1, None)), "does not belong"),
])
def test_answers_that_break_the_rules_are_rejected(client, api, body, reason):
    response = client.put(ANSWERS_URL, json=body, headers=HEADERS)

    assert response.status_code == 400
    assert reason in response.get_json(force=True)["description"]
    api.answers.save_user_answers.assert_not_called()


# ---- seeing everyone's picks ----------------------------------------------

@pytest.mark.parametrize("url", [LINEUP_URL, LINEUP_URL + "/3", ANSWERS_URL])
def test_picks_are_private_until_the_race_starts(client, api, url):
    assert client.get(url, headers=HEADERS).status_code == 400
    api.lineups.get_lineups.assert_not_called()
    api.lineups.get_lineups_by_stage.assert_not_called()
    api.answers.get_all_answers.assert_not_called()

    api.set_state("STARTED")
    assert client.get(url, headers=HEADERS).status_code == 200


@pytest.fixture
def standings(mocker):
    def item(position, membership_id, uid):
        return StandingsItem(position=position, user="Ane", points=0, value=150, lineup_points=0, questions_points=0,
                             penalty_points=0, answered_questions=True, complete_lineup=True,
                             user_membership_id=membership_id, uid=uid)
    standings = mocker.patch.object(standings_module, "StandingsRepository", autospec=True).return_value
    standings.get_standings.return_value = [item(1, 101, "somebody-else"), item(2, 102, "me")]
    standings.get_previous_positions.return_value = {101: 2, 102: 1}
    return standings


@pytest.mark.parametrize("state, previous", [
    ("NOT_STARTED", [None, None]), ("STARTED", [2, 1]), ("FINISHED", [None, None])])
def test_standings_tell_what_the_last_stage_changed_while_the_race_is_on(client, api, standings, state, previous):
    api.set_state(state)
    response = client.get("/standings/tour/7", headers=HEADERS)
    assert [row["previousPosition"] for row in response.get_json(force=True)] == previous


def test_the_stages_mark_your_own_line(client, api, standings):
    standings.get_stage_standings.return_value = StageStandings(
        [1, 2], [PlayerProgress(101, "Ane", "somebody-else", [2, 1], [5, 60]),
                 PlayerProgress(102, "Ane", "me", [1, 2], [10, 20])])

    response = client.get("/standings/tour/7/stages", headers=HEADERS)

    assert response.get_json(force=True) == {
        "stages": [1, 2],
        "players": [
            {"membershipId": 101, "user": "Ane", "positions": [2, 1], "points": [5, 60], "mine": False},
            {"membershipId": 102, "user": "Ane", "positions": [1, 2], "points": [10, 20], "mine": True}],
        "jerseys": {"leader": 101, "green": 102, "mountain": None},
        "dayWinner": {"stage": 2, "points": 55, "membershipIds": [101]}}


@pytest.mark.parametrize("kind, features, shown", [
    (ONE_DAY, None, False), (GRAND_TOUR, None, True), (GRAND_TOUR, [JERSEYS], True), (GRAND_TOUR, [CAPTAIN], False)])
def test_only_a_race_with_jerseys_has_them(client, api, standings, kind, features, shown):
    api.set_state("STARTED", kind, features)
    standings.get_stage_standings.return_value = StageStandings([1], [PlayerProgress(101, "Ane", "me", [1], [5])])
    response = client.get("/standings/tour/7/stages", headers=HEADERS).get_json(force=True)
    assert (response["jerseys"] is not None, response["dayWinner"] is not None) == (shown, shown)


@pytest.mark.parametrize("url", ["/standings/tour/7", "/standings/tour/7/stages"])
def test_standings_are_only_for_the_league(client, api, standings, url):
    api.leagues.user_in_league.return_value = False
    assert client.get(url, headers=HEADERS).status_code == 403


def test_standings_mark_your_own_row_and_lead_to_each_lineup(client, api, standings):
    api.set_state("STARTED")
    api.lineups.get_lineups.return_value = [AllLineupsItem(102, "Ane", [], 0)]

    response = client.get("/standings/tour/7", headers=HEADERS)

    assert [(row["membershipId"], row["mine"]) for row in response.get_json(force=True)] == [(101, False), (102, True)]
    assert "somebody-else" not in response.text  # an account's id is nobody else's business
    lineups = client.get(LINEUP_URL, headers=HEADERS).get_json(force=True)
    assert [lineup["membershipId"] for lineup in lineups] == [102]


# ---- PUT /points -----------------------------------------------------------

def test_scoring_a_stage_tells_who_is_not_in_the_game(client, api, mocker):
    mocker.patch.object(points_module, "PointRepository", autospec=True)
    updater = mocker.patch.object(points_module, "PointUpdater", autospec=True).return_value
    report = {"notInCompetition": ["Late REPLACEMENT"], "combative": [{"stage": 7, "rider": "Ane"}], "withoutCombative": []}
    updater.update.return_value = report
    api.auth.admin_user.return_value = True

    response = client.put("/points/tour/7", json={"useAlternateSource": True}, headers=HEADERS)

    assert response.get_json() == report
    updater.update.assert_called_once_with("tour", 7, False, True, False)


@pytest.fixture
def points(api, mocker):
    """The updater and the points, for an admin."""
    api.auth.admin_user.return_value = True
    return (mocker.patch.object(points_module, "PointUpdater", autospec=True).return_value,
            mocker.patch.object(points_module, "PointRepository", autospec=True).return_value)


def test_the_admin_sees_and_says_the_most_combative_riders(client, points):
    updater, points_db = points
    points_db.get_combative_riders.return_value = {1: 5, 2: None}

    assert client.get("/combative/tour", headers=HEADERS).get_json(force=True) == [
        {"stage": 1, "riderId": 5}, {"stage": 2, "riderId": None}]
    for rider_id in (8, None):
        assert client.put("/combative/tour/2", json={"riderId": rider_id}, headers=HEADERS).status_code == 200
        updater.set_combative_rider.assert_called_with("tour", 2, rider_id)


def test_nobody_is_the_most_combative_by_mistake(client, api, points):
    updater, _ = points
    assert client.put("/combative/tour/2", json={}, headers=HEADERS).status_code == 400
    api.auth.admin_user.return_value = False
    assert client.put("/combative/tour/2", json={"riderId": 8}, headers=HEADERS).status_code == 403
    assert client.get("/combative/tour", headers=HEADERS).status_code == 403
    updater.set_combative_rider.assert_not_called()


# ---- palmarés and questions ------------------------------------------------

@pytest.mark.parametrize("query, status, kind", [
    ("", 200, None), ("?kind=ONE_WEEK", 200, ONE_WEEK), ("?kind=TRACK", 400, None), ("?kind=", 400, None)])
def test_the_palmares_can_be_of_one_kind_of_race(client, api, mocker, query, status, kind):
    db = mocker.patch.object(palmares_module, "PalmaresRepository", autospec=True).return_value
    db.get_palmares.return_value = []

    assert client.get("/palmares/7" + query, headers=HEADERS).status_code == status

    assert db.get_palmares.call_args_list == ([mocker.call(7, kind)] if status == 200 else [])


@pytest.mark.parametrize("kind, features, status", [
    (GRAND_TOUR, None, 200), (ONE_WEEK, None, 200), (ONE_DAY, None, 400), (ONE_DAY, [QUESTIONS], 200),
    (GRAND_TOUR, [CAPTAIN], 400)])
def test_a_question_can_only_be_added_to_a_race_with_questions(client, api, mocker, kind, features, status):
    db = mocker.patch.object(questions_module, "QuestionRepository", autospec=True).return_value
    api.set_state("NOT_STARTED", kind, features)
    question = {"questionId": 0, "text": "Winner?", "state": "NOT_ANSWERED", "answers": [{"answerId": 0, "text": "A"}]}

    assert client.put("/questions/tour", json={"question": question}, headers=HEADERS).status_code == status

    assert db.add_question.called == (status == 200)


# ---- sign-in and sign-up ---------------------------------------------------

@pytest.fixture
def firebase(mocker):
    """The real AuthRepository.verify_auth_token, for a token issued to "me"."""
    mocker.patch.object(auth_repository, "DBAdapter")
    mocker.patch.object(endpoint_utils, "CompetitionRepository", autospec=True)
    mocker.patch.object(endpoint_utils, "LeagueRepository", autospec=True)
    return mocker.patch.object(auth_repository.auth, "verify_id_token", return_value={"uid": "me"})


@pytest.mark.parametrize("claimed_uid", ["me", "admin", None])
def test_sign_in_opens_the_account_the_token_belongs_to(client, firebase, mocker, claimed_uid):
    db = mocker.patch.object(sign_in_module, "AuthRepository", autospec=True).return_value

    response = client.post("/auth/sign_in", json={"user": {"uid": claimed_uid, "name": "Me"}}, headers=HEADERS)

    assert response.status_code == 200
    assert response.get_json()["uid"] == "me"
    db.set_auth_token.assert_called_once_with("me", "token")
    assert db.update_user.call_args.args[0].uid == "me"


def test_sign_in_registers_a_player_whose_sign_up_never_finished(client, firebase, mocker):
    """Firebase says "new" only once, so without this they could never get in."""
    db = mocker.patch.object(sign_in_module, "AuthRepository", autospec=True).return_value
    db.user_exists.return_value = False

    response = client.post("/auth/sign_in", json={"user": {"uid": "admin", "name": "Me"}}, headers=HEADERS)

    assert response.status_code == 200
    created, token = db.create_user.call_args.args
    assert (created.uid, created.name, token) == ("me", "Me", "token")
    db.set_auth_token.assert_not_called()  # would store a session that belongs to nobody


def test_sign_up_creates_the_account_the_token_belongs_to(client, firebase, mocker):
    db = mocker.patch.object(sign_up_module, "AuthRepository", autospec=True).return_value

    response = client.post("/auth/sign_up", json={"user": {"uid": "admin", "name": "Me"}}, headers=HEADERS)

    assert response.status_code == 200
    assert response.get_json()["uid"] == "me"
    assert db.create_user.call_args.args[0].uid == "me"


@pytest.mark.parametrize("error", [
    auth_repository.InvalidIdTokenError("bad"),
    auth_repository.CertificateFetchError("Firebase unreachable", cause=None),
])
def test_sign_in_with_an_unverified_token_is_refused(client, firebase, mocker, error):
    db = mocker.patch.object(sign_in_module, "AuthRepository", autospec=True).return_value
    firebase.side_effect = error

    response = client.post("/auth/sign_in", json={"user": {"uid": "me"}}, headers=HEADERS)

    assert response.status_code == 403
    db.set_auth_token.assert_not_called()
    db.create_user.assert_not_called()


@pytest.mark.parametrize("method, url, module, repository, body", [
    ("post", "/auth/sign_in", sign_in_module, "AuthRepository", {"user": {"name": "Me", "token": "s3cret"}}),
    ("post", "/auth/sign_up", sign_up_module, "AuthRepository", {"user": {"name": "Me", "token": "s3cret"}}),
    ("post", "/auth/sign_out", sign_out_module, "AuthRepository", {"token": "s3cret"}),
    ("put", "/memberships", memberships_module, "LeagueRepository", {"league_id": 7, "password": "s3cret"}),
    ("put", "/leagues", leagues_module, "LeagueRepository", {"league": {"name": "L", "password": "s3cret"}}),
])
def test_session_keys_and_league_passwords_stay_out_of_the_log(
        client, firebase, mocker, caplog, method, url, module, repository, body):
    db = mocker.patch.object(module, repository, autospec=True).return_value
    if url == "/leagues":
        db.get_league.return_value.get_external_model.return_value = {}
    caplog.set_level("INFO")

    response = getattr(client, method)(url, json=body, headers={"x-auth-token": "s3cret"})

    assert response.status_code == 200
    assert "s3cret" not in caplog.text


def test_browsers_may_remember_that_they_can_call_the_api(client):
    response = client.options("/memberships", headers={
        "Origin": "https://porrazirauki.ddns.net",
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "x-auth-token",
    })
    assert response.headers["Access-Control-Max-Age"] == "7200"

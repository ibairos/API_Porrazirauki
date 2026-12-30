from flask import make_response, Response
from app.database.repository.auth_repository import AuthRepository
from app.database.repository.competition_repository import CompetitionRepository
from app.database.repository.exception import UserNotInLeagueException, UserForbiddenException, \
    UserNotAdminException, CompetitionNotStartedException, CompetitionStartedException
from app.database.repository.league_repository import LeagueRepository
from app.model import Competition
from app.utils.logger import Logger


class EndpointUtils(object):
    def __init__(self):
        self.auth_db = AuthRepository()
        self.comp_db = CompetitionRepository()
        self.league_db = LeagueRepository()
        self.logger = Logger(__name__)

    def assert_logged_in(self, auth_token: str) -> str:
        self.assert_not_empty(auth_token)
        uid = self.auth_db.get_uid(auth_token)
        self.logger.info(f"Checking if user is logged in with uid: {uid}")
        if not uid:
            raise UserForbiddenException()
        return uid

    def assert_valid_auth_token(self, auth_token: str) -> str:
        """Verify the token with Firebase and return the uid it belongs to."""
        self.assert_not_empty(auth_token)
        uid = self.auth_db.verify_auth_token(auth_token)
        if not uid:
            raise UserForbiddenException()
        return uid

    def assert_admin(self, uid: str) -> None:
        self.logger.info(f"Checking if user with uid: {uid} is an admin")
        if not self.auth_db.admin_user(uid):
            raise UserNotAdminException()

    def assert_competition_exists(self, competition_code: str) -> Competition:
        return self.comp_db.get_competition(competition_code)

    def assert_user_in_league(self, uid: str, league_id: int) -> None:
        self.logger.info(f"Checking if user with uid: {uid} is in league with id: {league_id}")
        if not self.league_db.user_in_league(uid, league_id):
            raise UserNotInLeagueException()

    def assert_competition_not_started(self, competition_code: str) -> None:
        if self.comp_db.get_competition(competition_code).state != "NOT_STARTED":
            raise CompetitionStartedException()

    def assert_competition_started(self, competition_code: str) -> None:
        if self.comp_db.get_competition(competition_code).state == "NOT_STARTED":
            raise CompetitionNotStartedException()

    @staticmethod
    def assert_not_empty(string: str) -> None:
        if string is None or string == "":
            raise UserForbiddenException()

    @staticmethod
    def bad_request() -> Response:
        return make_response("Bad request", 400)

    @staticmethod
    def success_response(response="") -> Response:
        """200 with the JSON mimetype set, but only when there is a body.

        Callers pass an already-serialized json.dumps string, which Flask would
        otherwise label text/html — leaving clients like axios to hand back a
        raw string instead of a parsed object. The empty-body guard matters:
        many endpoints (PUT /rider_synonyms, PUT /riders/<code>, POST /points,
        ...) return no body, and labelling an empty body application/json makes
        res.json() throw client-side.
        """
        resp = make_response(response, 200)
        if response != "":
            resp.mimetype = "application/json"
        return resp

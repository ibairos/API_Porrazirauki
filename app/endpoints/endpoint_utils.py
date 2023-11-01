from flask import make_response, Response
from app.database.repository.auth_repository import AuthRepository
from app.database.repository.competition_repository import CompetitionRepository
from app.database.repository.exception import UserNotInLeagueException, UserNotLoggedInException, \
    UserNotAdminException, CompetitionNotStartedException, CompetitionStartedException
from app.database.repository.league_repository import LeagueRepository


class EndpointUtils(object):
    def __init__(self):
        self.auth_db = AuthRepository()
        self.comp_db = CompetitionRepository()
        self.league_db = LeagueRepository()

    def assert_logged_in(self, token: str) -> str:
        self.assert_not_empty(token)
        uid = self.auth_db.get_uid(token)
        if not uid:
            raise UserNotLoggedInException()
        return uid

    def assert_admin(self, uid: str) -> None:
        if not self.auth_db.admin_user(uid):
            raise UserNotAdminException()

    def assert_competition_exists(self, competition_code: str) -> None:
        self.comp_db.get_competition(competition_code)

    def assert_user_in_league(self, uid: str, league_id: int) -> None:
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
            raise UserNotLoggedInException()

    @staticmethod
    def bad_request() -> Response:
        return make_response("Bad request", 400)

    @staticmethod
    def success_response(response="") -> Response:
        return make_response(response, 200)

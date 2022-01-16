from app.database_v2.repository.auth_repository import AuthRepository
from app.database_v2.repository.competition_repository import CompetitionRepository
from app.database_v2.repository.exception.auth_exceptions import UserNotLoggedInException, UserNotAdminException


class EndpointUtils(object):
    def __init__(self):
        self.auth_db = AuthRepository()
        self.comp_db = CompetitionRepository()

    def assert_logged_in(self, token: str) -> None:
        self.assert_token_not_empty(token)
        if not self.auth_db.valid_token(token):
            raise UserNotLoggedInException()

    def assert_admin(self, token: str) -> None:
        self.assert_token_not_empty(token)
        if not self.auth_db.admin_user(token):
            raise UserNotAdminException()

    @staticmethod
    def assert_token_not_empty(token: str) -> None:
        if token is None or token == "":
            raise UserNotAdminException()

    @staticmethod
    def bad_request() -> tuple[str, int]:
        return "Bad request", 400

    @staticmethod
    def success_response(response = "") -> tuple[str, int]:
        return response, 200

    def competition_started(self, competition_code: str):
        return self.comp_db.get_competition(competition_code).code is "STARTED"

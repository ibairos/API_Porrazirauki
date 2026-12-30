from flask import request
from flask.views import MethodView

from app.database.repository.auth_repository import AuthRepository
from app.database.repository.exception import UserForbiddenException
from app.utils.logger import Logger
from app.endpoints.endpoint_utils import EndpointUtils


class SignOut(MethodView):
    def __init__(self):
        self.db = AuthRepository()
        self.utils = EndpointUtils()
        self.logger = Logger(__name__)

    def post(self):
        if not request.is_json:
            return self.utils.bad_request()
        auth_token = request.headers.get('x-auth-token')
        try:
            self.utils.assert_valid_auth_token(auth_token)
        except UserForbiddenException as e:
            # Sign-out is idempotent: a missing/expired/invalid token should
            # still produce a successful response (the client is already
            # effectively signed out).
            self.logger.info("Ignoring invalid token on sign-out: %s", e)
            return self.utils.success_response()

        self.db.remove_token(auth_token)

        return self.utils.success_response()

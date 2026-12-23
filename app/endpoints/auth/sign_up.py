import json

from flask import request
from flask_restful import Resource, reqparse

from app.database.repository.auth_repository import AuthRepository
from app.database.repository.exception import UserExistsException, UserForbiddenException
from app.endpoints.endpoint_utils import EndpointUtils
from app.model import User
from app.utils.logger import Logger

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class SignUp(Resource):
    def __init__(self):
        self.db = AuthRepository()
        self.utils = EndpointUtils()
        self.logger = Logger(__name__)

    def post(self):
        args = parser.parse_args()
        if not request.is_json:
            return self.utils.bad_request()
        # The body is not logged: it carries the session key.
        auth_token = args.get('x-auth-token')
        uid = self.utils.assert_valid_auth_token(auth_token)
        user = User.from_external_model(request.json["user"])
        user.uid = uid  # never the uid in the body, see SignIn
        self.logger.info("Sign-up: %s", uid)
        try:
            self.db.create_user(user, auth_token)
        except UserExistsException:
            return self.utils.bad_request()

        user_external = user.get_external_model()
        user_external["token"] = auth_token

        return self.utils.success_response(json.dumps(user_external))

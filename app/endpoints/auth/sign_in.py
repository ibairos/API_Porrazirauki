import json

from flask import request
from flask_restful import Resource, reqparse

from app.database.repository.auth_repository import AuthRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.model import User
from app.utils.logger import Logger

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class SignIn(Resource):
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
        # Whose token it is decides who signs in, not the uid in the body:
        # trusting that would let any player sign in as another one.
        user.uid = uid
        self.logger.info("Sign-in: %s", uid)
        if self.db.user_exists(uid):
            self.db.set_auth_token(uid, auth_token)
            self.db.update_user(user)
        else:
            # Firebase calls a player new only once. If their sign-up failed
            # here, every later visit is a sign-in, so register them now.
            self.logger.info("No such player yet, creating: %s", uid)
            self.db.create_user(user, auth_token)

        user_external = user.get_external_model()
        user_external["token"] = auth_token

        return self.utils.success_response(json.dumps(user_external))

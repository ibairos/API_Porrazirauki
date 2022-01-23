from flask import request
from flask_restful import Resource, reqparse
from app.database_v2.repository.exception import UserNotLoggedInException
from app.database_v2.repository import AuthRepository
from app.endpoints_v2.endpoint_utils import EndpointUtils
from app.model import User

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class SignIn(Resource):
    def __init__(self):
        self.db = AuthRepository()
        self.utils = EndpointUtils()

    def post(self):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        if not request.is_json:
            return self.utils.bad_request()

        user = User.from_external_model(request.json["user"])
        try:
            self.utils.assert_logged_in(auth_token)
        except UserNotLoggedInException as e:
            if self.db.has_empty_token(user.uid):
                self.db.set_token(user.uid, user.token)
                return self.utils.success_response()
            else:
                return e.to_api_output()

        self.db.set_token(user.uid, user.token)

        return self.utils.success_response()

from flask import request
from flask_restful import Resource, reqparse

from app.database.repository.auth_repository import AuthRepository
from app.database.repository.exception import UserExistsException, UserForbiddenException
from app.endpoints.endpoint_utils import EndpointUtils
from app.model import User

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class SignUp(Resource):
    def __init__(self):
        self.db = AuthRepository()
        self.utils = EndpointUtils()

    def post(self):
        args = parser.parse_args()
        if not request.is_json:
            return self.utils.bad_request()
        print("Input: ", request.json)
        auth_token = args.get('x-auth-token')
        try:
            self.utils.assert_valid_auth_token(auth_token)
        except UserForbiddenException as e:
            return e.to_api_output()

        user = User.from_external_model(request.json["user"])
        try:
            self.db.create_user(user, auth_token)
        except UserExistsException:
            return self.utils.bad_request()

        return self.utils.success_response()

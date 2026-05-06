import json

from flask import request
from flask_restful import Resource, reqparse

from app.database.repository.auth_repository import AuthRepository
from app.database.repository.exception import UserForbiddenException
from app.utils.logger import Logger
from app.endpoints.endpoint_utils import EndpointUtils

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class SignOut(Resource):
    def __init__(self):
        self.db = AuthRepository()
        self.utils = EndpointUtils()
        self.logger = Logger(__name__)

    def post(self):
        args = parser.parse_args()
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")
        auth_token = args.get('x-auth-token')
        try:
            self.utils.assert_valid_auth_token(auth_token)
        except UserForbiddenException as e:
            self.logger.info("UserForbiddenException when signing out. Ignoring.: ", e)
            pass

        self.db.remove_token(auth_token)

        return self.utils.success_response()

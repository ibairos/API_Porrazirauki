from flask import request
from flask_restful import Resource

from app.database.repository.auth_repository import AuthRepository
from app.database.repository.exception import UserExistsException
from app.endpoints.endpoint_utils import EndpointUtils
from app.model import User


class SignUp(Resource):
    def __init__(self):
        self.db = AuthRepository()
        self.utils = EndpointUtils()

    def post(self):
        if not request.is_json:
            return self.utils.bad_request()
        print("Input: ", request.json)
        user = User.from_external_model(request.json["user"])

        try:
            self.db.create_user(user)
        except UserExistsException:
            return self.utils.bad_request()

        return self.utils.success_response()

from flask import request
from flask_restful import Resource, reqparse

from app.database.repository.exception import UserNotAdminException, CompetitionDoesNotExistException, \
    RiderNotFoundException
from app.endpoints.endpoint_utils import EndpointUtils
from app.helper import PointUpdater

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Points(Resource):
    def __init__(self):
        self.utils = EndpointUtils()
        self.updater = PointUpdater()

    def put(self, competition_code: str, stage: int):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        try:
            self.utils.assert_admin(auth_token)
            self.utils.assert_competition_exists(competition_code)
        except UserNotAdminException as e:
            return e.to_api_output()
        except CompetitionDoesNotExistException as e:
            return e.to_api_output()
        if not request.is_json:
            return self.utils.bad_request()
        print("Input: ", request.json)

        is_ttt = bool(request.json["isTTT"])

        try:
            self.updater.update(competition_code, stage, is_ttt)
        except RiderNotFoundException as e:
            return e.to_api_output()

        return self.utils.success_response()

    def post(self, competition_code: str):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        try:
            self.utils.assert_admin(auth_token)
            self.utils.assert_competition_exists(competition_code)
        except UserNotAdminException as e:
            return e.to_api_output()
        except CompetitionDoesNotExistException as e:
            return e.to_api_output()

        self.updater.refresh(competition_code)

        return self.utils.success_response()

from flask import request
from flask_restful import Resource, reqparse

from app.database.repository.exception import UserNotAdminException, CompetitionDoesNotExistException, \
    RiderNotFoundException
from app.database.repository.point_repository import PointRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.helper import PointUpdater
from app.utils import kill_displays_and_chrome

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Points(Resource):
    def __init__(self):
        self.utils = EndpointUtils()
        self.updater = PointUpdater()
        self.points_db = PointRepository()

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

        kill_displays_and_chrome()
        try:
            self.updater.update(competition_code, stage, is_ttt)
            self.updater.refresh(competition_code)
        except RiderNotFoundException as e:
            return e.to_api_output()
        kill_displays_and_chrome()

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

    def delete(self, competition_code: str, stage: int):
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

        self.points_db.delete_points(competition_code, stage)
        self.updater.refresh(competition_code)

        return self.utils.success_response()

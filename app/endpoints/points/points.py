from flask import request
from flask_restful import Resource, reqparse

from app.database.repository.exception import UserNotAdminException, CompetitionDoesNotExistException, \
    RiderNotFoundException, UserForbiddenException
from app.database.repository.point_repository import PointRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.helper import PointUpdater
from app.utils.logger import Logger

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Points(Resource):
    def __init__(self):
        self.utils = EndpointUtils()
        self.updater = PointUpdater()
        self.points_db = PointRepository()
        self.logger = Logger(__name__)

    def put(self, competition_code: str, stage: int):
        args = parser.parse_args()
        try:
            uid = self.utils.assert_logged_in(args.get('x-auth-token'))
            self.utils.assert_admin(uid)
            self.utils.assert_competition_exists(competition_code)
        except UserForbiddenException as e:
            return e.to_api_output()
        except UserNotAdminException as e:
            return e.to_api_output()
        except CompetitionDoesNotExistException as e:
            return e.to_api_output()
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        is_ttt = bool(request.json["isTTT"])
        use_alternate_source = bool(request.json["useAlternateSource"] if "useAlternateSource" in request.json else False)

        try:
            self.updater.update(competition_code, stage, is_ttt, use_alternate_source)
            self.updater.refresh(competition_code)
        except RiderNotFoundException as e:
            return e.to_api_output()

        return self.utils.success_response()

    def post(self, competition_code: str):
        args = parser.parse_args()
        try:
            uid = self.utils.assert_logged_in(args.get('x-auth-token'))
            self.utils.assert_admin(uid)
            self.utils.assert_competition_exists(competition_code)
        except UserForbiddenException as e:
            return e.to_api_output()
        except UserNotAdminException as e:
            return e.to_api_output()
        except CompetitionDoesNotExistException as e:
            return e.to_api_output()

        self.updater.refresh(competition_code)

        return self.utils.success_response()

    def delete(self, competition_code: str, stage: int):
        args = parser.parse_args()
        try:
            uid = self.utils.assert_logged_in(args.get('x-auth-token'))
            self.utils.assert_admin(uid)
            self.utils.assert_competition_exists(competition_code)
        except UserForbiddenException as e:
            return e.to_api_output()
        except UserNotAdminException as e:
            return e.to_api_output()
        except CompetitionDoesNotExistException as e:
            return e.to_api_output()

        self.points_db.delete_points(competition_code, stage)
        self.updater.refresh(competition_code)

        return self.utils.success_response()

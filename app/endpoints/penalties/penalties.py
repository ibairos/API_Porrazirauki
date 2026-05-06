import json

from flask import request
from flask_restful import Resource, reqparse

from app.database.repository.exception import UserNotAdminException, CompetitionDoesNotExistException, UserForbiddenException
from app.database.repository.auth_repository import AuthRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.database.repository.penalties_repository import PenaltyRepository
from app.utils.logger import Logger

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Penalties(Resource):
    def __init__(self):
        self.utils = EndpointUtils()
        self.penalty_db = PenaltyRepository()
        self.auth_db = AuthRepository()
        self.logger = Logger(__name__)

    def put(self, competition_code: str, league_id: int):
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

        points = int(request.json["points"])
        user_uid = str(request.json["uid"])
        self.penalty_db.add_penalty(user_uid, competition_code, league_id, points)

        return self.utils.success_response()

    def delete(self, competition_code: str, league_id: int, uid: str):
        self.logger.info("Input: %s", request)
        args = parser.parse_args()
        try:
            auth_uid = self.utils.assert_logged_in(args.get('x-auth-token'))
            self.utils.assert_admin(auth_uid)
            self.utils.assert_competition_exists(competition_code)
        except UserForbiddenException as e:
            return e.to_api_output()
        except UserNotAdminException as e:
            return e.to_api_output()
        except CompetitionDoesNotExistException as e:
            return e.to_api_output()

        self.penalty_db.delete_penalty(competition_code, league_id, uid)

        return self.utils.success_response()

    def get(self, competition_code: str, league_id: int):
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

        penalties = self.penalty_db.get_penalties(competition_code, league_id)
        external_penalties = [p.get_external_model() for p in penalties]
        return self.utils.success_response(json.dumps(external_penalties))

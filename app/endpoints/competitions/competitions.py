import json

from flask_restful import Resource, reqparse
from flask import request

from app.database.repository.competition_repository import CompetitionRepository
from app.database.repository.exception import CompetitionExistsException, CompetitionDoesNotExistException
from app.database.repository.exception.auth_exceptions import UserNotAdminException, UserForbiddenException
from app.endpoints.endpoint_utils import EndpointUtils
from app.model.competition import Competition
from app.utils.logger import Logger

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Competitions(Resource):
    def __init__(self):
        self.db = CompetitionRepository()
        self.utils = EndpointUtils()
        self.logger = Logger(__name__)

    def get(self):
        args = parser.parse_args()
        try:
            self.utils.assert_logged_in(args.get('x-auth-token'))
        except UserForbiddenException as e:
            return e.to_api_output()

        competitions = self.db.get_competitions()
        external_competitions = list(map(lambda c: c.get_external_model(), competitions))
        return self.utils.success_response(json.dumps(external_competitions))

    def put(self):
        args = parser.parse_args()
        try:
            uid = self.utils.assert_logged_in(args.get('x-auth-token'))
            self.utils.assert_admin(uid)
        except UserForbiddenException as e:
            return e.to_api_output()
        except UserNotAdminException as e:
            return e.to_api_output()
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        competition = Competition.from_external_model(request.json["competition"])
        try:
            self.db.create_competition(competition)
        except CompetitionExistsException as e:
            return e.to_api_output()

        return self.utils.success_response()

    def post(self):
        args = parser.parse_args()
        try:
            uid = self.utils.assert_logged_in(args.get('x-auth-token'))
            self.utils.assert_admin(uid)
        except UserForbiddenException as e:
            return e.to_api_output()
        except UserNotAdminException as e:
            return e.to_api_output()
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        competition = Competition.from_external_model(request.json["competition"])
        try:
            self.db.modify_competition(competition)
        except CompetitionDoesNotExistException as e:
            return e.to_api_output()

        return self.utils.success_response()

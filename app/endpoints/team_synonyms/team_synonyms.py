import json
from flask_restful import Resource, reqparse
from flask import request
from app.database.repository.exception import UserNotAdminException, UserForbiddenException
from app.database.repository.team_repository import TeamRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.model import Rider
from app.database.repository.team_name_repository import TeamNameRepository
from app.model import TeamSynonym
from app.utils.logger import Logger

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class TeamSynonyms(Resource):
    def __init__(self):
        self.teams_db = TeamRepository()
        self.names_db = TeamNameRepository()
        self.utils = EndpointUtils()
        self.logger = Logger(__name__)

    def post(self, competition_code: str):
        args = parser.parse_args()
        try:
            uid = self.utils.assert_logged_in(args.get('x-auth-token'))
            self.utils.assert_admin(uid)
            self.utils.assert_competition_not_started(competition_code)
        except UserForbiddenException as e:
            return e.to_api_output()
        except UserNotAdminException as e:
            return e.to_api_output()
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        riders = list(map(lambda c: Rider.from_external_model(c), request.json['riders']))
        team_names = list({rider.team for rider in riders})

        team_synonyms = self.teams_db.get_missing_synonyms(team_names, competition_code)
        return self.utils.success_response(json.dumps(
            [team_synonym.get_external_model() for team_synonym in team_synonyms]
        ))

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

        synonyms = list(map(lambda c: TeamSynonym.from_external_model(c), request.json['synonyms']))

        self.names_db.add_team_synonyms(synonyms)

        return self.utils.success_response()

import json
from flask import request
from flask.views import MethodView
from app.database.repository.team_repository import TeamRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.model import Rider
from app.database.repository.team_name_repository import TeamNameRepository
from app.model import TeamSynonym
from app.utils.logger import Logger


class TeamSynonyms(MethodView):
    def __init__(self):
        self.teams_db = TeamRepository()
        self.names_db = TeamNameRepository()
        self.utils = EndpointUtils()
        self.logger = Logger(__name__)

    def post(self, competition_code: str):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        self.utils.assert_competition_not_started(competition_code)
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
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        synonyms = list(map(lambda c: TeamSynonym.from_external_model(c), request.json['synonyms']))

        self.names_db.add_team_synonyms(synonyms)

        return self.utils.success_response()

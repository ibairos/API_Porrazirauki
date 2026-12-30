import json

from flask import request
from flask.views import MethodView

from app.database.repository.competition_repository import CompetitionRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.model import Competition
from app.utils.logger import Logger


class Competitions(MethodView):
    def __init__(self):
        self.db = CompetitionRepository()
        self.utils = EndpointUtils()
        self.logger = Logger(__name__)

    def get(self):
        self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        competitions = self.db.get_competitions()
        external_competitions = list(map(lambda c: c.get_external_model(), competitions))
        return self.utils.success_response(json.dumps(external_competitions))

    def put(self):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        try:
            competition = Competition.from_external_model(request.json["competition"])
        except ValueError:
            return self.utils.bad_request()
        self.db.create_competition(competition)
        return self.utils.success_response()

    def post(self):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        try:
            competition = Competition.from_external_model(request.json["competition"])
        except ValueError:
            return self.utils.bad_request()
        self.db.modify_competition(competition)
        return self.utils.success_response()

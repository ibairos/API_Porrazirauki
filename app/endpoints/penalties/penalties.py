import json

from flask import request
from flask.views import MethodView

from app.database import transaction
from app.database.repository.auth_repository import AuthRepository
from app.database.repository.competition_repository import CompetitionRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.database.repository.penalties_repository import PenaltyRepository
from app.utils.logger import Logger


class Penalties(MethodView):
    def __init__(self):
        self.utils = EndpointUtils()
        self.penalty_db = PenaltyRepository()
        self.auth_db = AuthRepository()
        self.comp_db = CompetitionRepository()
        self.logger = Logger(__name__)

    def put(self, competition_code: str, league_id: int):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        self.utils.assert_competition_exists(competition_code)
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        points = int(request.json["points"])
        user_uid = str(request.json["uid"])
        with transaction():
            self.penalty_db.add_penalty(user_uid, competition_code, league_id, points)
            self.comp_db.points_changed(competition_code)

        return self.utils.success_response()

    def delete(self, competition_code: str, league_id: int, uid: str):
        self.logger.info("Input: %s", request)
        auth_uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(auth_uid)
        self.utils.assert_competition_exists(competition_code)
        with transaction():
            self.penalty_db.delete_penalty(competition_code, league_id, uid)
            self.comp_db.points_changed(competition_code)

        return self.utils.success_response()

    def get(self, competition_code: str, league_id: int):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        self.utils.assert_competition_exists(competition_code)
        penalties = self.penalty_db.get_penalties(competition_code, league_id)
        external_penalties = [p.get_external_model() for p in penalties]
        return self.utils.success_response(json.dumps(external_penalties))

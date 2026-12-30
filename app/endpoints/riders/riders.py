import json

from flask import request
from flask.views import MethodView

from app.database.repository.rider_repository import RiderRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.endpoints.riders.rider_list import get_rider_list
from app.model import Rider
from app.utils.logger import Logger


class Riders(MethodView):
    def __init__(self):
        self.db = RiderRepository()
        self.utils = EndpointUtils()
        self.logger = Logger(__name__)

    def get(self, competition_code: str = None, league_id: int = None):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        if competition_code and league_id:
            competition = self.utils.assert_competition_exists(competition_code)
            self.utils.assert_user_in_league(uid, league_id)
            riders = self.db.get_riders_by_competition_and_user(uid, competition, league_id)
        else:
            riders = self.db.get_all_riders()

        external_riders = list(map(lambda c: c.get_external_model(), riders))
        return self.utils.success_response(json.dumps(external_riders))

    def put(self, competition_code: str):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        self.utils.assert_competition_not_started(competition_code)
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        riders = get_rider_list(request.json)
        self.db.assert_rider_and_team_names_present(riders, competition_code)
        self.db.add_riders(competition_code, riders)

        return self.utils.success_response()

    def post(self):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        riders = list(map(lambda c: Rider.from_external_model(c), request.json['riders']))
        rider_ids = [self.db.create_rider_if_absent(rider) for rider in riders]

        return self.utils.success_response(json.dumps({"riderIds": rider_ids}))

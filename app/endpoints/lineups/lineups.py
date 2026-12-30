import json

from flask import request
from flask.views import MethodView
from app.database.repository.rider_repository import RiderRepository
from app.database.repository.riders_poll_repository import RidersPollRepository
from app.endpoints.endpoint_utils import EndpointUtils

from app.helper.poll_validator import validate_lineup
from app.model import Rider
from app.utils.logger import Logger


class Lineups(MethodView):
    def __init__(self):
        self.db = RidersPollRepository()
        self.riders_db = RiderRepository()
        self.utils = EndpointUtils()
        self.logger = Logger(__name__)

    def get(self, competition_code: str, league_id: int, stage: int = None):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        competition = self.utils.assert_competition_exists(competition_code)
        # Until the start, rivals could still copy what they see here.
        self.utils.assert_competition_started(competition_code)
        self.utils.assert_user_in_league(uid, league_id)
        if stage is None:
            lineups = self.db.get_lineups(league_id, competition)
        else:
            lineups = self.db.get_lineups_by_stage(league_id, competition, stage)

        lineups = sorted(lineups, reverse=True, key=lambda item: item.points)

        external_lineups = list(map(lambda l: l.get_external_model(), lineups))
        return self.utils.success_response(json.dumps(external_lineups))

    def put(self, competition_code: str, league_id: int):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        competition = self.utils.assert_competition_exists(competition_code)
        self.utils.assert_competition_not_started(competition_code)
        self.utils.assert_user_in_league(uid, league_id)
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        riders = list(map(lambda c: Rider.from_external_model(c), request.json['riders']))
        captain_id = request.json.get('captainId')
        validate_lineup(riders, captain_id, self.riders_db.get_riders_by_competition(competition_code),
                        competition.rules)
        self.db.save_user_lineups(uid, competition_code, league_id, riders,
                                  captain_id if competition.rules.captain else None)

        return self.utils.success_response()

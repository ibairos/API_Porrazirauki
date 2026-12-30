import json

from flask import request
from flask.views import MethodView

from app.database import transaction
from app.database.repository.point_repository import PointRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.helper import PointUpdater
from app.utils.logger import Logger


class Points(MethodView):
    def __init__(self):
        self.utils = EndpointUtils()
        self.updater = PointUpdater()
        self.points_db = PointRepository()
        self.logger = Logger(__name__)

    def put(self, competition_code: str, stage: int):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        self.utils.assert_competition_exists(competition_code)
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        is_ttt = bool(request.json.get("isTTT", False))
        use_alternate_source = bool(request.json.get("useAlternateSource", False))
        # Escape hatch for a classification that genuinely has fewer results
        # than points slots (a short field, a stage with mass abandons). Off by
        # default so an incomplete scrape fails the whole run.
        allow_partial = bool(request.json.get("allowPartialResults", False))

        # update() owns the whole write, refresh included, in one transaction.
        report = self.updater.update(competition_code, stage, is_ttt, use_alternate_source, allow_partial)
        return self.utils.success_response(json.dumps(report))

    def post(self, competition_code: str):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        self.utils.assert_competition_exists(competition_code)
        self.updater.refresh(competition_code)

        return self.utils.success_response()

    def delete(self, competition_code: str, stage: int):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        self.utils.assert_competition_exists(competition_code)
        # One transaction: the stage's rows and the recomputed totals/ideal
        # team move together, so a failure can't leave the two disagreeing.
        with transaction():
            self.points_db.delete_points(competition_code, stage)
            self.updater.refresh(competition_code)

        return self.utils.success_response()


class Combative(MethodView):
    """The most combative riders, for the stages where no source has them or they were wrong."""

    def __init__(self):
        self.utils = EndpointUtils()
        self.updater = PointUpdater()
        self.points_db = PointRepository()
        self.logger = Logger(__name__)

    def get(self, competition_code: str):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        self.utils.assert_competition_exists(competition_code)
        riders = self.points_db.get_combative_riders(competition_code)
        return self.utils.success_response(json.dumps(
            [{"stage": stage, "riderId": rider_id} for stage, rider_id in riders.items()]))

    def put(self, competition_code: str, stage: int):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        self.utils.assert_competition_exists(competition_code)
        # A missing rider isn't the same as nobody, which is null.
        if not request.is_json or "riderId" not in request.json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        self.updater.set_combative_rider(competition_code, stage, request.json["riderId"])
        return self.utils.success_response()

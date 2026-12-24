import json

from flask import request
from flask_restful import Resource, reqparse

from app.database import transaction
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
        uid = self.utils.assert_logged_in(args.get('x-auth-token'))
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
        outsiders = self.updater.update(competition_code, stage, is_ttt, use_alternate_source, allow_partial)
        return self.utils.success_response(json.dumps({"notInCompetition": outsiders}))

    def post(self, competition_code: str):
        args = parser.parse_args()
        uid = self.utils.assert_logged_in(args.get('x-auth-token'))
        self.utils.assert_admin(uid)
        self.utils.assert_competition_exists(competition_code)
        self.updater.refresh(competition_code)

        return self.utils.success_response()

    def delete(self, competition_code: str, stage: int):
        args = parser.parse_args()
        uid = self.utils.assert_logged_in(args.get('x-auth-token'))
        self.utils.assert_admin(uid)
        self.utils.assert_competition_exists(competition_code)
        # One transaction: the stage's rows and the recomputed totals/ideal
        # team move together, so a failure can't leave the two disagreeing.
        with transaction():
            self.points_db.delete_points(competition_code, stage)
            self.updater.refresh(competition_code)

        return self.utils.success_response()

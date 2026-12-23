import hashlib
import json

from flask import request
from flask_restful import Resource, reqparse

from app.database.repository.league_repository import LeagueRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.utils.logger import Logger

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Memberships(Resource):
    def __init__(self):
        self.db = LeagueRepository()
        self.utils = EndpointUtils()
        self.logger = Logger(__name__)

    def get(self):
        args = parser.parse_args()
        uid = self.utils.assert_logged_in(args.get('x-auth-token'))
        memberships = self.db.get_memberships(uid)

        external_memberships = list(map(lambda c: c.get_external_model(), memberships))
        return self.utils.success_response(json.dumps(external_memberships))

    def put(self):
        args = parser.parse_args()
        uid = self.utils.assert_logged_in(args.get('x-auth-token'))
        if not request.is_json:
            return self.utils.bad_request()

        league_id = request.json["league_id"]
        self.logger.info("Joining league: %s", league_id)  # not the body, it has the league's password
        raw_password = request.json.get("password") or ""
        password = hashlib.sha256(raw_password.encode('utf-8')).hexdigest()
        self.db.create_membership(uid, league_id, password)
        return self.utils.success_response()

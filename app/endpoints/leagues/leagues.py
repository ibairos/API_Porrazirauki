import json

from flask import request
from flask_restful import Resource, reqparse

from app.database.repository.league_repository import LeagueRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.model import League
from app.utils.logger import Logger

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Leagues(Resource):
    def __init__(self):
        self.db = LeagueRepository()
        self.utils = EndpointUtils()
        self.logger = Logger(__name__)

    def get(self):
        args = parser.parse_args()
        self.utils.assert_logged_in(args.get('x-auth-token'))
        leagues = self.db.get_leagues()
        external_leagues = list(map(lambda c: c.get_external_model(), leagues))
        return self.utils.success_response(json.dumps(external_leagues))

    def put(self):
        args = parser.parse_args()
        uid = self.utils.assert_logged_in(args.get('x-auth-token'))
        if not request.is_json:
            return self.utils.bad_request()

        league = League.from_external_model(request.json["league"])
        self.logger.info("Creating league: %s", league.name)  # not the body, it has the league's password
        league_id = self.db.create_league(uid, league)
        league = self.db.get_league(league_id)

        return self.utils.success_response(json.dumps(league.get_external_model()))

import json
from flask_restful import Resource, reqparse
from app.database.repository.standings_repository import StandingsRepository
from app.endpoints.endpoint_utils import EndpointUtils

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Standings(Resource):
    def __init__(self):
        self.db = StandingsRepository()
        self.utils = EndpointUtils()

    def get(self, competition_code: str, league_id: int):
        args = parser.parse_args()
        uid = self.utils.assert_logged_in(args.get('x-auth-token'))
        self.utils.assert_competition_exists(competition_code)
        self.utils.assert_user_in_league(uid, league_id)
        standings = self.db.get_standings(competition_code, league_id)

        return self.utils.success_response(json.dumps([
            {**item.get_external_model(), "mine": item.uid == uid} for item in standings]))

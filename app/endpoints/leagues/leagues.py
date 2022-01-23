import json
from flask_restful import Resource, reqparse

from app.database.repository.exception import UserNotLoggedInException
from app.database.repository.league_repository import LeagueRepository
from app.endpoints.endpoint_utils import EndpointUtils

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Leagues(Resource):
    def __init__(self):
        self.db = LeagueRepository()
        self.utils = EndpointUtils()

    def get(self):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        try:
            self.utils.assert_logged_in(auth_token)
        except UserNotLoggedInException as e:
            return e.to_api_output()

        leagues = self.db.get_leagues()
        external_leagues = list(map(lambda c: c.get_external_model(), leagues))
        return self.utils.success_response(json.dumps(external_leagues))

import json
from flask_restful import Resource, reqparse
from app.database.repository.exception import UserNotLoggedInException, CompetitionDoesNotExistException
from app.database.repository.stats_repository import StatsRepository
from app.endpoints.endpoint_utils import EndpointUtils

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Stats(Resource):
    def __init__(self):
        self.db = StatsRepository()
        self.utils = EndpointUtils()

    def get(self, competition_code: str):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        try:
            self.utils.assert_logged_in(auth_token)
            self.utils.assert_competition_exists(competition_code)
        except UserNotLoggedInException as e:
            return e.to_api_output()
        except CompetitionDoesNotExistException as e:
            return e.to_api_output()

        standings = self.db.get_stats(competition_code)
        return self.utils.success_response(json.dumps(list(map(lambda s: s.get_external_model(), standings))))

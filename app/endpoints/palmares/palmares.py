import json

from flask_restful import Resource, reqparse

from app.database.repository.exception import UserNotLoggedInException, LeagueNotFoundException, \
    UserNotInLeagueException
from app.database.repository.palmares_repository import PalmaresRepository
from app.endpoints.endpoint_utils import EndpointUtils

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Palmares(Resource):
    def __init__(self):
        self.db = PalmaresRepository()
        self.utils = EndpointUtils()

    def get(self, league_id: int):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        try:
            self.utils.assert_logged_in(auth_token)
            self.utils.assert_user_in_league(auth_token, league_id)
        except UserNotLoggedInException as e:
            return e.to_api_output()
        except LeagueNotFoundException as e:
            return e.to_api_output()
        except UserNotInLeagueException as e:
            return e.to_api_output()

        palmares = self.db.get_palmares(league_id)

        return self.utils.success_response(json.dumps(list(map(lambda s: s.get_external_model(), palmares))))

import json
from flask_restful import Resource, reqparse
from app.database.repository.exception import UserNotLoggedInException, CompetitionDoesNotExistException, \
    LeagueNotFoundException, UserNotInLeagueException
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
        auth_token = args.get('x-auth-token')
        try:
            self.utils.assert_logged_in(auth_token)
            self.utils.assert_competition_exists(competition_code)
            self.utils.assert_user_in_league(auth_token, league_id)
        except UserNotLoggedInException as e:
            return e.to_api_output()
        except CompetitionDoesNotExistException as e:
            return e.to_api_output()
        except LeagueNotFoundException as e:
            return e.to_api_output()
        except UserNotInLeagueException as e:
            return e.to_api_output()

        standings = self.db.get_standings(competition_code, league_id)

        return self.utils.success_response(json.dumps(list(map(lambda s: s.get_external_model(), standings))))

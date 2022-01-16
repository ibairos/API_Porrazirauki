import json

from flask import request
from flask_restful import Resource, reqparse
from app.database_v2.repository.exception import UserNotLoggedInException, CompetitionDoesNotExistException, \
    LeagueNotFoundException, UserNotInLeagueException
from app.database_v2.repository import RidersPollRepository
from app.endpoints_v2.endpoint_utils import EndpointUtils

# Request parser
from app.model import Rider

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Lineups(Resource):
    def __init__(self):
        self.db = RidersPollRepository()
        self.utils = EndpointUtils()

    def get(self, league_id, competition_code, stage=None):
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

        if stage is None:
            lineups = self.db.get_lineups(league_id, competition_code)
        else:
            lineups = self.db.get_lineups_by_stage(league_id, competition_code, stage)

        external_lineups = list(map(lambda l: l.get_external_model(), lineups))
        return self.utils.success_response(json.dumps(external_lineups))

    def put(self, league_id, competition_code):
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

        riders = list(map(lambda c: Rider.from_external_model(c), request.json['riders']))
        self.db.save_user_lineups(auth_token, competition_code, riders)

        return self.utils.success_response()

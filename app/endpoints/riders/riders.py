import json

from flask import request
from flask_restful import Resource, reqparse

from app.database.repository.exception import UserNotLoggedInException, CompetitionDoesNotExistException, \
    LeagueNotFoundException, UserNotInLeagueException, UserNotAdminException, CompetitionStartedException, \
    RiderNotFoundException, TeamNotFoundException
from app.database.repository.rider_repository import RiderRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.model import Rider

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Riders(Resource):
    def __init__(self):
        self.db = RiderRepository()
        self.utils = EndpointUtils()

    def get(self, competition_code: str = None, league_id: int = None):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        try:
            self.utils.assert_logged_in(auth_token)
        except UserNotLoggedInException as e:
            return e.to_api_output()

        if competition_code and league_id:
            try:
                self.utils.assert_competition_exists(competition_code)
                self.utils.assert_user_in_league(auth_token, league_id)
            except CompetitionDoesNotExistException as e:
                return e.to_api_output()
            except LeagueNotFoundException as e:
                return e.to_api_output()
            except UserNotInLeagueException as e:
                return e.to_api_output()

            riders = self.db.get_riders_by_competition_and_user(auth_token, competition_code, league_id)
        else:
            riders = self.db.get_all_riders()

        external_riders = list(map(lambda c: c.get_external_model(), riders))
        return self.utils.success_response(json.dumps(external_riders))

    def put(self, competition_code: str):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        try:
            self.utils.assert_admin(auth_token)
            self.utils.assert_competition_not_started(competition_code)
        except UserNotAdminException as e:
            return e.to_api_output()
        except CompetitionDoesNotExistException as e:
            return e.to_api_output()
        except CompetitionStartedException as e:
            return e.to_api_output()
        if not request.is_json:
            return self.utils.bad_request()
        print("Input: ", request.json)

        riders = list(map(lambda c: Rider.from_external_model(c), request.json['riders']))
        try:
            self.db.assert_rider_and_team_names_present(riders, competition_code)
        except RiderNotFoundException as e:
            return e.to_api_output()
        except TeamNotFoundException as e:
            return e.to_api_output()
        self.db.add_riders(competition_code, riders)

        return self.utils.success_response()

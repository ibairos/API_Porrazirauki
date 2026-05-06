import json

from flask import request
from flask_restful import Resource, reqparse
from app.database.repository.exception import UserForbiddenException, CompetitionDoesNotExistException, \
    LeagueNotFoundException, UserNotInLeagueException
from app.database.repository.riders_poll_repository import RidersPollRepository
from app.endpoints.endpoint_utils import EndpointUtils

from app.model import Rider
from app.utils.logger import Logger

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Lineups(Resource):
    def __init__(self):
        self.db = RidersPollRepository()
        self.utils = EndpointUtils()
        self.logger = Logger(__name__)

    def get(self, competition_code: str, league_id: int, stage: int = None):
        args = parser.parse_args()
        try:
            uid = self.utils.assert_logged_in(args.get('x-auth-token'))
            self.utils.assert_competition_exists(competition_code)
            self.utils.assert_user_in_league(uid, league_id)
        except UserForbiddenException as e:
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

        lineups = sorted(lineups, reverse=True, key=lambda item: item.points)

        external_lineups = list(map(lambda l: l.get_external_model(), lineups))
        return self.utils.success_response(json.dumps(external_lineups))

    def put(self, competition_code: str, league_id: int):
        args = parser.parse_args()
        try:
            uid = self.utils.assert_logged_in(args.get('x-auth-token'))
            self.utils.assert_competition_exists(competition_code)
            self.utils.assert_user_in_league(uid, league_id)
        except UserForbiddenException as e:
            return e.to_api_output()
        except CompetitionDoesNotExistException as e:
            return e.to_api_output()
        except LeagueNotFoundException as e:
            return e.to_api_output()
        except UserNotInLeagueException as e:
            return e.to_api_output()
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        riders = list(map(lambda c: Rider.from_external_model(c), request.json['riders']))
        self.db.save_user_lineups(uid, competition_code, league_id, riders)

        return self.utils.success_response()

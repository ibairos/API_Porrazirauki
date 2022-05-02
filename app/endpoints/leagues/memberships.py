from email.policy import default
import hashlib
import json

from flask import request
from flask_restful import Resource, reqparse

from app.database.repository.exception.auth_exceptions import UserNotLoggedInException
from app.database.repository.exception.league_exceptions import UserAlreadyInLeagueException, LeagueNotFoundException, WrongPasswordException
from app.database.repository.league_repository import LeagueRepository
from app.endpoints.endpoint_utils import EndpointUtils

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Memberships(Resource):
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

        memberships = self.db.get_memberships(auth_token)

        external_memberships = list(map(lambda c: c.get_external_model(), memberships))
        return self.utils.success_response(json.dumps(external_memberships))

    def put(self):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        try:
            self.utils.assert_logged_in(auth_token)
        except UserNotLoggedInException as e:
            return e.to_api_output()
        if not request.is_json:
            return self.utils.bad_request()
        print("Input: ", request.json)

        league_id = request.json["league_id"]
        password = hashlib.sha256(dict(request.json).get("password", "").encode('utf-8')).hexdigest()
        try:
            self.db.create_membership(auth_token, league_id, password)
        except UserAlreadyInLeagueException as e:
            return e.to_api_output()
        except LeagueNotFoundException as e:
            return e.to_api_output()
        except WrongPasswordException as e:
            return e.to_api_output()

        return self.utils.success_response()

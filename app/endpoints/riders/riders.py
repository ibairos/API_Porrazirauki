import json

from flask import request
from flask_restful import Resource, reqparse

from app.database import Database
from app.utils import custom_return
from app.utils.logger import Logger

# Request parser
parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')

# Logger
logger = Logger('Riders')


class Riders(Resource):
    @staticmethod
    def get(league, competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/riders", "GET")
        if not database.user_in_league(auth_token, league) or database.competition_started(competition):
            return custom_return(401, "/riders", "GET")
        return json.dumps(database.get_riders_by_league(league, competition, auth_token))

    @staticmethod
    def post(competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/riders", "POST")
        if not request.is_json:
            return custom_return(400, "/riders", "POST")
        try:
            riders = request.json['riders']
        except KeyError:
            return custom_return(400, "/riders", "POST")
        if not database.admin_user(auth_token):
            return custom_return(403, "/riders", "POST")
        if database.save_riders(competition, riders):
            return custom_return(200, "/riders", "POST")
        return custom_return(400, "/riders", "POST")

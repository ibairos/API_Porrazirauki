import json

from flask_restful import Resource, reqparse

from app.database import Database
from app.utils import custom_return
from app.utils.logger import Logger

# Request parser
parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')

# Logger
logger = Logger('Standings')


class Standings(Resource):
    @staticmethod
    def get(league, competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/standings", "GET")
        if not database.user_in_league(auth_token, league):
            return custom_return(401, "/standings", "GET")
        response = dict()
        response['standings'] = database.get_standings(league, competition)
        return json.dumps(response)

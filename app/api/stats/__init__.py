import json

from flask_restful import Resource, reqparse

from app.api.database import Database
from app.api.stats.ideal_team import get_ideal_team
from app.api.utils import custom_return
from app.logger import Logger

# Request parser
parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')

# Logger
logger = Logger()


class Ideal(Resource):
    @staticmethod
    def get(competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/update", "GET")
        return json.dumps(get_ideal_team(database.get_riders(competition)))

    @staticmethod
    def post(competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if not database.admin_user(auth_token):
            return custom_return(403, "/ideal", "POST")
        database.set_ideal_team(competition, get_ideal_team(database.get_riders(competition)))
        return custom_return(200, "/ideal", "POST")

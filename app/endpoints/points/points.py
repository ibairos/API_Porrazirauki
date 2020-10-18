from flask import request
from flask_restful import Resource, reqparse

from app.database import Database
from app.utils import custom_return
from app.utils.logger import Logger

# Request parser
parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')

# Logger
logger = Logger('Points')


class Points(Resource):
    @staticmethod
    def post(competition, stage):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.admin_user(auth_token):
            return custom_return(403, "/points", "POST")
        if not request.is_json:
            return custom_return(400, "/points", "POST")
        try:
            points = request.json['points']
            combativity_rider = request.json['combativity'] if 'combativity' in request.json else ''
        except KeyError:
            return custom_return(400, "/points", "POST")
        if database.save_points(competition, stage, points, combativity_rider=combativity_rider):
            return custom_return(200, "/points", "POST")
        return custom_return(400, "/points", "POST")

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
logger = Logger('Questions')


class Answers(Resource):
    @staticmethod
    def get(league, competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/answers", "GET")
        if not database.user_in_league(auth_token, league) or not database.competition_started(competition):
            return custom_return(401, "/answers", "GET")
        return json.dumps(database.get_answers(league, competition))

    @staticmethod
    def post(league, competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/answers", "POST")
        if not request.is_json:
            return custom_return(400, "/answers", "POST")
        try:
            answers = request.json['answers']
        except KeyError:
            return custom_return(400, "/answers", "POST")
        if not database.user_in_league(auth_token, league) or database.competition_started(competition):
            return custom_return(401, "/answers", "POST")
        if database.save_answers(auth_token, league, competition, answers):
            return custom_return(200, "/answers", "POST")
        return custom_return(400, "/answers", "POST")

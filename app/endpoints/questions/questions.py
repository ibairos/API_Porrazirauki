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


class Questions(Resource):
    @staticmethod
    def get(competition, league=None):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/questions", "GET")
        if league is not None:
            if not database.user_in_league(auth_token, league) or database.competition_started(competition):
                return custom_return(401, "/questions", "GET")
            return json.dumps(database.get_questions_and_answers(league, competition, auth_token))
        else:
            if not database.competition_started(competition):
                return custom_return(401, "/questions", "GET")
            return json.dumps(database.get_questions(competition))

    @staticmethod
    def post(competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/questions", "POST")
        if not request.is_json:
            return custom_return(400, "/questions", "POST")
        try:
            questions = request.json['questions']
        except KeyError:
            return custom_return(400, "/questions", "POST")
        if not database.admin_user(auth_token):
            return custom_return(403, "/questions", "POST")
        if database.save_questions(competition, questions):
            return custom_return(200, "/questions", "POST")
        return custom_return(400, "/questions", "POST")

    @staticmethod
    def put(competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/questions", "POST")
        if not request.is_json:
            return custom_return(400, "/questions", "POST")
        try:
            questions_and_answers = request.json['questions_and_answers']
        except KeyError:
            return custom_return(400, "/questions", "POST")
        if not database.admin_user(auth_token):
            return custom_return(403, "/questions", "POST")
        if database.put_questions(competition, questions_and_answers):
            return custom_return(200, "/questions", "POST")
        return custom_return(400, "/questions", "POST")

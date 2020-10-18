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
logger = Logger('Leagues')


class Leagues(Resource):
    @staticmethod
    def get():
        response = dict()
        database = Database()
        response['leagues'] = database.get_leagues()
        for league in response['leagues']:
            league['members'] = database.get_num_members(league['id'])
        return json.dumps(response)

    @staticmethod
    def post():
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/leagues", "POST")
        if not request.is_json:
            return custom_return(400, "/leagues", "POST")
        try:
            league = request.json['league']
        except KeyError:
            return custom_return(400, "/leagues", "POST")
        if database.create_league(auth_token, league):
            response = dict()
            response['leagues'] = database.get_memberships(auth_token)
            return json.dumps(response)
        return custom_return(409, "/leagues", "POST")

    @staticmethod
    def delete():
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/leagues", "DELETE")
        if not database.admin_user(auth_token):
            return custom_return(401, "/leagues", "DELETE")
        if not request.is_json:
            return custom_return(400, "/leagues", "DELETE")
        try:
            league = request.json['league']
        except KeyError:
            return custom_return(400, "/leagues", "DELETE")
        if database.delete_league(league):
            return custom_return(200, "/leagues", "DELETE")
        return custom_return(409, "/leagues", "DELETE")

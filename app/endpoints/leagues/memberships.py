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


class Memberships(Resource):
    @staticmethod
    def get():
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/memberships", "GET")
        response = dict()
        response['memberships'] = database.get_memberships(auth_token)
        return json.dumps(response)

    @staticmethod
    def post():
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/memberships", "POST")
        if not request.is_json:
            return custom_return(400, "/memberships", "POST")
        try:
            league = request.json['league']
        except KeyError:
            return custom_return(400, "/memberships", "POST")
        if database.create_membership(auth_token, league):
            response = dict()
            response['memberships'] = database.get_memberships(auth_token)
            return json.dumps(response)
        return custom_return(409, "/memberships", "POST")

    @staticmethod
    def delete():
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/memberships", "DELETE")
        if not request.is_json:
            return custom_return(400, "/memberships", "DELETE")
        try:
            league = request.json['league']
        except KeyError:
            return custom_return(400, "/memberships", "DELETE")
        if database.delete_membership(auth_token, league):
            response = dict()
            response['memberships'] = database.get_memberships(auth_token)
            return json.dumps(response)
        return custom_return(409, "/memberships", "DELETE")

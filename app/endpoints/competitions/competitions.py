import json

from flask import request
from flask_restful import Resource, reqparse

from app.database import Database
from app.utils import custom_return

# Request parser
parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Competitions(Resource):
    @staticmethod
    def get():
        response = dict()
        database = Database()
        response['competitions'] = database.get_competitions()
        return json.dumps(response)

    @staticmethod
    def post():
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/competitions", "POST")
        if not database.admin_user(auth_token):
            return custom_return(401, "/competitions", "POST")
        if not request.is_json:
            return custom_return(400, "/competitions", "POST")
        new_competition = dict()
        try:
            new_competition['name'] = request.json['name']
            new_competition['name_eus'] = request.json['name_eus']
            new_competition['year'] = request.json['year']
            new_competition['state'] = request.json['state']
            new_competition['code'] = request.json['code']
        except KeyError:
            return custom_return(400, "/competitions", "POST")
        if database.create_competition(new_competition):
            return custom_return(200, "/competitions", "POST")
        return custom_return(409, "/competitions", "POST")

    @staticmethod
    def put():
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/competitions", "PUT")
        if not database.admin_user(auth_token):
            return custom_return(401, "/competitions", "PUT")
        if not request.is_json:
            return custom_return(400, "/competitions", "PUT")
        mod_competition = dict()
        try:
            mod_competition['state'] = request.json['state']
            mod_competition['code'] = request.json['code']
        except KeyError:
            return custom_return(400, "/competitions", "PUT")
        if database.modify_competition(mod_competition):
            return custom_return(200, "/competitions", "PUT")
        return custom_return(409, "/competitions", "PUT")
import json

from flask import request
from flask_restful import Resource, reqparse

from app.database import Database
from app.utils import custom_return

# Request parser
parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Register(Resource):
    @staticmethod
    def post():
        if not request.is_json:
            return custom_return(400, "/auth/register", "POST")
        obj = dict()
        try:
            obj['name'] = request.json['name']
            obj['email'] = request.json['email']
            obj['method'] = request.json['method']
            obj['uid'] = request.json['uid']
            obj['token'] = request.json['token']
        except KeyError:
            return custom_return(400, "/auth/register", "POST")
        try:
            obj['photo_url'] = request.json['photo_url']
        except KeyError:
            obj['photo_url'] = "null"
        database = Database()
        if database.save_user(obj):
            database.create_membership(obj['token'], "Zirauki")  # TODO scale the whole thing and remove this
            user = database.log_user(obj['token'])
            response = dict()
            response['user'] = user
            return json.dumps(response)
        else:
            return custom_return(409, "/auth/register", "POST")

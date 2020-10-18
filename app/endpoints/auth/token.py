import json

from flask import request
from flask_restful import Resource, reqparse

from app.database import Database
from app.utils import custom_return

# Request parser
parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Token(Resource):
    @staticmethod
    def post():
        # args = parser.parse_args()
        # auth_token = args.get('x-auth-token')
        # if auth_token is None or auth_token == "":
        #     return custom_return(403, "/auth/token", "POST")
        if not request.is_json:
            return custom_return(400, "/auth/token", "POST")
        try:
            new_token = request.json['new_token']
            uid = request.json['uid']
        except KeyError:
            return custom_return(400, "/auth/token", "POST")
        database = Database()
        if True:  # check_uid_token(uid, auth_token):
            database.save_token(uid, new_token)
            response = dict()
            response['new_token'] = new_token
            response['uid'] = uid
            return json.dumps(response)
        # else:
        #    return custom_return(403, "/auth/token", "POST")

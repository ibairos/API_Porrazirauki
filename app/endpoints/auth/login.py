import json

from flask import request
from flask_restful import Resource, reqparse

from app.database import Database
from app.utils import custom_return

# Request parser
parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Login(Resource):
    @staticmethod
    def post():
        # Commented for the moment
        # args = parser.parse_args()
        # auth_token = args.get('x-auth-token')
        # if auth_token is None or auth_token == "":
        #    return return_description(403, "/auth/login", "POST"), 403
        if not request.is_json:
            return custom_return(400, "/auth/login", "POST")
        try:
            new_token = request.json['new_token']
            uid = request.json['uid']
        except KeyError:
            return custom_return(400, "/auth/login", "POST")
        database = Database()
        # if True:  # check_uid_token(uid, auth_token):
        database.save_token(uid, new_token)
        user = database.log_user(new_token)
        response = dict()
        response['user'] = user
        return json.dumps(response)
        # else:
        #    return custom_return(403, "/auth/login", "POST")

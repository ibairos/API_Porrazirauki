from flask_restful import Resource, reqparse

from app.database import Database
from app.utils import custom_return

# Request parser
parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class LogOut(Resource):
    @staticmethod
    def get():
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        if auth_token is None or auth_token == "":
            return custom_return(403, "/auth/logout", "GET")
        database = Database()
        if database.log_out(auth_token):
            return custom_return(200, "/auth/logout", "GET")
        else:
            return custom_return(403, "/auth/logout", "GET")

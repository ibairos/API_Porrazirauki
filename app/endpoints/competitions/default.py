import json

from flask_restful import Resource, reqparse

from app.database import Database
from app.utils import custom_return

# Request parser
parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Default(Resource):
    @staticmethod
    def get():
        response = dict()
        database = Database()
        competitions = database.get_competitions()
        if competitions is not None and len(competitions) != 0:
            response['competitions'] = competitions[0]
            return json.dumps(response)
        else:
            return custom_return(404, "/default", "GET")

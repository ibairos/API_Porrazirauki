import threading

from flask_restful import Resource, reqparse

from app.database import Database
from app.utils import custom_return
from app.utils import get_ideal_team
from app.utils.logger import Logger

# Request parser
parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')

# Logger
logger = Logger('Points')


class Update(Resource):
    @staticmethod
    def get(competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.admin_user(auth_token):
            return custom_return(403, "/update", "GET")
        if database.update_points(competition) \
                and database.set_ideal_team(competition, get_ideal_team(database.get_riders(competition))):
            return custom_return(200, "/update", "GET")
        return custom_return(400, "/update", "GET")

    @staticmethod
    def post(competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.admin_user(auth_token):
            return custom_return(403, "/update", "GET")

        threading.Thread(name='scraper_%s' % competition, target=database.add_points_scraper,
                         kwargs={"logger": logger, "competition_code": competition}).start()

        return custom_return(200, "/update", "GET")

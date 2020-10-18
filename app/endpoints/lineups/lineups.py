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
logger = Logger('Lineups')


class Lineups(Resource):
    @staticmethod
    def get(league, competition, stage=None):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/lineups", "GET")
        if not database.user_in_league(auth_token, league) or not database.competition_started(competition):
            return custom_return(401, "/lineups", "GET")
        response = dict()
        response['lineups'] = database.get_lineups(league, competition) if stage is None \
            else database.get_lineups_by_stage(league, competition, stage)
        return json.dumps(response)

    @staticmethod
    def post(league, competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/lineups", "POST")
        if not request.is_json:
            logger.debug("Request is not JSON")
            return custom_return(400, "/lineups", "POST")
        try:
            logger.debug("Getting lineups")
            logger.debug("Request: " + json.dumps(request.json))
            lineups = request.json['lineups']
            logger.debug("Lineups: " + json.dumps(lineups))
        except KeyError:
            logger.debug("No lineups key")
            return custom_return(400, "/lineups", "POST")
        logger.debug("Checking access")
        if not database.user_in_league(auth_token, league) or database.competition_started(competition):
            return custom_return(401, "/lineups", "POST")
        logger.debug("User in league and competition not started")
        if database.save_lineups(logger, auth_token, league, competition, lineups):
            return custom_return(200, "/lineups", "POST")
        else:
            logger.debug("Error saving lineups")
            return custom_return(400, "/lineups", "POST")

import json

from flask import request
from flask_restful import Resource, reqparse

from app.api.database import Database
from app.api.stats import get_ideal_team
from app.api.utils import custom_return
from app.logger import Logger
import threading


# Request parser
parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')

# Logger
logger = Logger()


####################
#  Authentication  #
####################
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
        if True:  # check_uid_token(uid, auth_token):
            database.save_token(uid, new_token)
            user = database.log_user(new_token)
            response = dict()
            response['user'] = user
            return json.dumps(response)
        # else:
        #    return custom_return(403, "/auth/login", "POST")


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


####################
#     General      #
####################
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
        if database.save_lineups(auth_token, league, competition, lineups):
            return custom_return(200, "/lineups", "POST")
        else:
            logger.debug("Error saving lineups")
            return custom_return(400, "/lineups", "POST")


class Riders(Resource):
    @staticmethod
    def get(league, competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/riders", "GET")
        if not database.user_in_league(auth_token, league) or database.competition_started(competition):
            return custom_return(401, "/riders", "GET")
        return json.dumps(database.get_riders_by_league(league, competition, auth_token))

    @staticmethod
    def post(competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/riders", "POST")
        if not request.is_json:
            return custom_return(400, "/riders", "POST")
        try:
            riders = request.json['riders']
        except KeyError:
            return custom_return(400, "/riders", "POST")
        if not database.admin_user(auth_token):
            return custom_return(403, "/riders", "POST")
        if database.save_riders(competition, riders):
            return custom_return(200, "/riders", "POST")
        return custom_return(400, "/riders", "POST")


class Questions(Resource):
    @staticmethod
    def get(competition, league=None):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/questions", "GET")
        if league is not None:
            if not database.user_in_league(auth_token, league) or database.competition_started(competition):
                return custom_return(401, "/questions", "GET")
            return json.dumps(database.get_questions_and_answers(league, competition, auth_token))
        else:
            if not database.competition_started(competition):
                return custom_return(401, "/questions", "GET")
            return json.dumps(database.get_questions(competition))

    @staticmethod
    def post(competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/questions", "POST")
        if not request.is_json:
            return custom_return(400, "/questions", "POST")
        try:
            questions = request.json['questions']
        except KeyError:
            return custom_return(400, "/questions", "POST")
        if not database.admin_user(auth_token):
            return custom_return(403, "/questions", "POST")
        if database.save_questions(competition, questions):
            return custom_return(200, "/questions", "POST")
        return custom_return(400, "/questions", "POST")

    @staticmethod
    def put(competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/questions", "POST")
        if not request.is_json:
            return custom_return(400, "/questions", "POST")
        try:
            questions_and_answers = request.json['questions_and_answers']
        except KeyError:
            return custom_return(400, "/questions", "POST")
        if not database.admin_user(auth_token):
            return custom_return(403, "/questions", "POST")
        if database.put_questions(competition, questions_and_answers):
            return custom_return(200, "/questions", "POST")
        return custom_return(400, "/questions", "POST")


class Answers(Resource):
    @staticmethod
    def get(league, competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/answers", "GET")
        if not database.user_in_league(auth_token, league) or not database.competition_started(competition):
            return custom_return(401, "/answers", "GET")
        return json.dumps(database.get_answers(league, competition))

    @staticmethod
    def post(league, competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/answers", "POST")
        if not request.is_json:
            return custom_return(400, "/answers", "POST")
        try:
            answers = request.json['answers']
        except KeyError:
            return custom_return(400, "/answers", "POST")
        if not database.user_in_league(auth_token, league) or database.competition_started(competition):
            return custom_return(401, "/answers", "POST")
        if database.save_answers(auth_token, league, competition, answers):
            return custom_return(200, "/answers", "POST")
        return custom_return(400, "/answers", "POST")


class Standings(Resource):
    @staticmethod
    def get(league, competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/standings", "GET")
        if not database.user_in_league(auth_token, league):
            return custom_return(401, "/standings", "GET")
        response = dict()
        response['standings'] = database.get_standings(league, competition)
        return json.dumps(response)


class Points(Resource):
    @staticmethod
    def post(competition, stage):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.admin_user(auth_token):
            return custom_return(403, "/points", "POST")
        if not request.is_json:
            return custom_return(400, "/points", "POST")
        try:
            points = request.json['points']
            combativity_rider = request.json['combativity'] if 'combativity' in request.json else ''
        except KeyError:
            return custom_return(400, "/points", "POST")
        if database.save_points(competition, stage, points, combativity_rider=combativity_rider):
            return custom_return(200, "/points", "POST")
        return custom_return(400, "/points", "POST")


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
                         kwargs={"competition_code": competition}).start()

        return custom_return(200, "/update", "GET")


class Stats(Resource):
    @staticmethod
    def get(competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        database = Database()
        if auth_token is None or auth_token == "" or not database.valid_token(auth_token):
            return custom_return(403, "/stats", "GET")

        riders = database.get_rider_stats(competition)

        return json.dumps({"riders": riders})

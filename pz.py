from operator import itemgetter
from flask import Flask, request
from flask_restful import Api, Resource, reqparse
from flask_restful.utils import cors
import pymysql
import json
from logger import Logger

######################
#                    #
#   INITIALIZATION   #
#                    #
######################

# App initialization
from scraper import Scraper

app = Flask(__name__)
api = Api(app)

# Request parser
parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')

# logger
logger = Logger()


#################
#               #
#   FUNCTIONS   #
#               #
#################

def get_db_connection():
    connection = pymysql.connect(host='localhost',
                                 user='pi',
                                 password='***REMOVED***',
                                 db='porrazirauki',
                                 charset='utf8mb4',
                                 cursorclass=pymysql.cursors.DictCursor)
    return connection


def competition_started(connection, competition):
    with connection.cursor() as cursor:
        sql = "SELECT * FROM competitions WHERE code=%s AND (state='started' OR state='finished')"
        cursor.execute(sql, (competition,))
        result = cursor.fetchone()
        if result is not None:
            return True
        return False


def user_in_league(connection, token, league):
    with connection.cursor() as cursor:
        sql = "SELECT id FROM memberships WHERE " \
              "user_id IN (SELECT id FROM users WHERE token=%s) AND league_id IN (SELECT id FROM leagues WHERE name=%s)"
        cursor.execute(sql, (token, league))
        result = cursor.fetchone()
        if result is not None:
            return True
        return False


def admin_user(connection, token):
    with connection.cursor() as cursor:
        sql = "SELECT * FROM users WHERE token=%s AND id=2"
        cursor.execute(sql, (token,))
        result = cursor.fetchone()
        if result is not None:
            return True
        return False


def check_uid_token(connection, uid, auth_token):
    with connection.cursor() as cursor:
        sql = "SELECT * FROM users WHERE uid=%s AND token=%s"
        cursor.execute(sql, (uid, auth_token))
        result = cursor.fetchone()
        if result is not None:
            return True
        return False


def valid_token(connection, token):
    with connection.cursor() as cursor:
        sql = "SELECT id FROM users WHERE token=%s"
        cursor.execute(sql, (token,))
        result = cursor.fetchone()
        if result is not None:
            return True
        return False


def save_token(connection, uid, new_token):
    with connection.cursor() as cursor:
        sql = "UPDATE users SET token=%s WHERE uid=%s"
        cursor.execute(sql, (new_token, uid))
        connection.commit()


def save_user(connection, obj):
    with connection.cursor() as cursor:
        sql = "SELECT id FROM users WHERE uid=%s"
        cursor.execute(sql, (obj['uid']))
        result = cursor.fetchone()
        if result is not None:
            return False
        sql = "INSERT INTO users (name, email, method, photo_url, uid, token, sign_up_date, sign_in_date) " \
              "VALUES (%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP , CURRENT_TIMESTAMP )"
        cursor.execute(sql, (obj['name'], obj['email'], obj['method'], obj['photo_url'],
                             obj['uid'], obj['token']))
        connection.commit()
        return True


def log_user(connection, token):
    with connection.cursor() as cursor:
        sql = "UPDATE users SET sign_in_date=CURRENT_TIMESTAMP WHERE token=%s"
        cursor.execute(sql, (token,))
        sql = "UPDATE leagues SET last_sign_in_date=CURRENT_TIMESTAMP WHERE id IN (SELECT league_id FROM memberships WHERE user_id IN (SELECT id FROM users WHERE token=%s))"
        cursor.execute(sql, (token,))
        connection.commit()
        sql = "SELECT * FROM users WHERE token=%s"
        cursor.execute(sql, (token,))
        return cursor.fetchone()


def log_out(connection, auth_token):
    with connection.cursor() as cursor:
        sql = "UPDATE users SET token=%s WHERE token=%s"
        cursor.execute(sql, ("", auth_token))
        connection.commit()
        return True


def get_competitions(connection):
    with connection.cursor() as cursor:
        sql = "SELECT * FROM competitions ORDER BY id DESC"
        cursor.execute(sql)
        result = cursor.fetchall()
        return result


def create_competition(connection, parameters):
    with connection.cursor() as cursor:
        sql = "SELECT id FROM competitions WHERE code=%s"
        cursor.execute(sql, (parameters['code'],))
        result = cursor.fetchone()
        if result is not None:
            return False
        sql = "INSERT INTO competitions (name, year, state, code) VALUES (%s, %s, %s, %s)"
        cursor.execute(sql, (parameters['name'], parameters['year'], parameters['state'], parameters['code']))
        connection.commit()
        return True


def modify_competition(connection, parameters):
    with connection.cursor() as cursor:
        sql = "SELECT id FROM competitions WHERE code=%s"
        cursor.execute(sql, (parameters['code'],))
        result = cursor.fetchone()
        if result is None:
            return False
        sql = "UPDATE competitions SET state=%s WHERE code=%s"
        cursor.execute(sql, (parameters['state'], parameters['code']))
        connection.commit()
        return True


def get_memberships(connection, token):
    with connection.cursor() as cursor:
        sql = "SELECT * FROM leagues WHERE id IN (" \
              "SELECT league_id FROM memberships WHERE user_id IN (" \
              "SELECT id FROM users WHERE token=%s)) " \
              "ORDER BY id ASC"
        cursor.execute(sql, (token,))
        result = cursor.fetchall()
        return result


def create_membership(connection, token, league):
    with connection.cursor() as cursor:
        sql = "SELECT id FROM memberships " \
              "WHERE user_id " \
              "IN (SELECT id FROM users WHERE token=%s) AND league_id IN (SELECT id FROM leagues WHERE name=%s)"
        cursor.execute(sql, (token, league))
        result = cursor.fetchone()
        if result is not None:
            return False
        sql = "SELECT id FROM leagues WHERE name=%s"
        cursor.execute(sql, (league,))
        league_id = cursor.fetchone()
        if league_id is None:
            return False
        sql = "INSERT INTO memberships (user_id, league_id) " \
              "VALUES ((SELECT id FROM users WHERE token=%s), %s)"
        cursor.execute(sql, (token, league_id['id']))
        connection.commit()
        return True


def delete_membership(connection, token, league):
    with connection.cursor() as cursor:
        sql = "SELECT id FROM memberships " \
              "WHERE user_id " \
              "IN (SELECT id FROM users WHERE token=%s) AND league_id IN (SELECT id FROM leagues WHERE name=%s)"
        cursor.execute(sql, (token, league))
        result = cursor.fetchone()
        if result is None:
            return False
        sql = "DELETE FROM memberships " \
              "WHERE user_id=(SELECT id FROM users WHERE token=%s) AND league_id=(SELECT id FROM leagues WHERE name=%s)"
        cursor.execute(sql, (token, league))
        connection.commit()
        return True


def get_leagues(connection):
    with connection.cursor() as cursor:
        sql = "SELECT * FROM leagues"
        cursor.execute(sql)
        result = cursor.fetchall()
        return result


def create_league(connection, token, name):
    with connection.cursor() as cursor:
        sql = "SELECT id FROM leagues WHERE name=%s"
        cursor.execute(sql, (name,))
        result = cursor.fetchone()
        if result is not None:
            return False
        sql = "INSERT INTO leagues (name, creation_date, last_sign_in_date) " \
              "VALUES (%s, CURRENT_TIMESTAMP , CURRENT_TIMESTAMP)"
        cursor.execute(sql, (name,))
        sql = "INSERT INTO memberships (user_id, league_id) " \
              "VALUES ((SELECT id FROM users WHERE token=%s), (SELECT id FROM leagues WHERE name=%s))"
        cursor.execute(sql, (token, name))
        connection.commit()
        return True


def delete_league(connection, name):
    with connection.cursor() as cursor:
        sql = "SELECT id FROM leagues WHERE name=%s"
        cursor.execute(sql, (name,))
        result = cursor.fetchone()
        if result is None:
            return False
        sql = "DELETE FROM memberships " \
              "WHERE league_id=(SELECT id FROM leagues WHERE name=%s)"
        cursor.execute(sql, (name,))
        sql = "DELETE FROM answers " \
              "WHERE league_id=(SELECT id FROM leagues WHERE name=%s)"
        cursor.execute(sql, (name,))
        sql = "DELETE FROM lineups " \
              "WHERE league_id=(SELECT id FROM leagues WHERE name=%s)"
        cursor.execute(sql, (name,))
        sql = "DELETE FROM leagues WHERE name=%s"
        cursor.execute(sql, (name,))
        connection.commit()
        return True


def get_lineups(connection, league, competition):
    with connection.cursor() as cursor:
        sql = "SELECT users.id, users.name, riders.name AS rider_name, riders.team, riders.value, riders.points FROM users " \
              "JOIN riders JOIN lineups ON (lineups.user_id = users.id AND lineups.rider_id = riders.id) " \
              "WHERE lineups.league_id IN (SELECT id FROM leagues WHERE name=%s) " \
              "AND lineups.competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
              "ORDER BY users.id ASC, riders.value DESC"
        cursor.execute(sql, (league, competition))
        result = cursor.fetchall()
        return result


def save_lineups(connection, token, league, competition, lineups):
    with connection.cursor() as cursor:
        budget = 0
        for lineup in lineups:
            sql = "SELECT value FROM riders WHERE id=%s"
            cursor.execute(sql, (lineup['id'],))
            result = cursor.fetchone()
            if result is not None:
                budget += result['value']
            else:
                logger.debug("Rider not found. ID = " + str(lineup['id']))
                return False
        if budget >= 150.1:
            logger.debug("Budget exceeded: " + str(budget))
            return False
        elif len(lineups) != 12:
            logger.debug("Wrong number of riders: " + str(len(lineups)))
            return False
        sql = "DELETE FROM lineups WHERE " \
              "user_id IN (SELECT id FROM users WHERE token=%s) AND " \
              "league_id IN (SELECT id FROM leagues WHERE name=%s) AND " \
              "competition_id IN (SELECT id FROM competitions WHERE code=%s)"
        cursor.execute(sql, (token, league, competition))
        for lineup in lineups:
            sql = "INSERT INTO lineups (user_id, rider_id, league_id, competition_id) VALUES (" \
                  "(SELECT id FROM users WHERE token=%s), %s, (SELECT id FROM leagues WHERE name=%s), " \
                  "(SELECT id FROM competitions WHERE code=%s))"
            cursor.execute(sql, (token, lineup['id'], league, competition))
        connection.commit()
        return True


def get_riders(connection, league, competition, token):
    with connection.cursor() as cursor:
        response = {}
        sql = "SELECT id, name, team, value FROM riders " \
              "WHERE competition_id IN (SELECT id FROM competitions WHERE code=%s)" \
              "ORDER BY id ASC"
        cursor.execute(sql, (competition,))
        response['all_riders'] = cursor.fetchall()
        sql = "SELECT riders.id, riders.name, riders.team, riders.value " \
              "FROM riders JOIN lineups " \
              "ON riders.id=lineups.rider_id " \
              "WHERE lineups.user_id IN (SELECT id FROM users WHERE token=%s) " \
              "AND lineups.competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
              "AND lineups.league_id IN (   SELECT id FROM leagues WHERE name=%s)" \
              "ORDER BY riders.id ASC"
        cursor.execute(sql, (token, competition, league))
        response['my_riders'] = cursor.fetchall()
        return response


def save_riders(connection, competition, riders):
    with connection.cursor() as cursor:
        sql = "SELECT lineups.id, lineups.rider_id, lineups.user_id, lineups.league_id, riders.name " \
              "FROM lineups JOIN riders ON lineups.rider_id = riders.id " \
              "WHERE lineups.competition_id=%s ORDER BY lineups.user_id ASC"
        cursor.execute(sql, (competition,))
        backup = cursor.fetchall()
        sql = "DELETE FROM lineups WHERE " \
              "competition_id IN (SELECT id FROM competitions WHERE code=%s)"
        cursor.execute(sql, (competition,))
        sql = "DELETE FROM riders WHERE " \
              "competition_id IN (SELECT id FROM competitions WHERE code=%s)"
        cursor.execute(sql, (competition,))

        for rider in riders:
            sql = "INSERT INTO riders (competition_id, name, team, value, points) VALUES (" \
                  "(SELECT id FROM competitions WHERE code=%s), %s, %s, %s, 0)"
            cursor.execute(sql, (competition, rider['name'], rider['team'], rider['value']))
        connection.commit()

        for lineup in backup:
            sql = "INSERT INTO lineups (league_id, competition_id, rider_id, user_id) VALUES (" \
                  "%s, (SELECT id FROM competitions WHERE code=%s), " \
                  "(SELECT id FROM riders WHERE name=%s AND competition_id IN " \
                  "(SELECT id FROM competitions WHERE code=%s)), %s)"
            cursor.execute(sql, (lineup['league_id'], competition, lineup['name'], competition, lineup['user_id']))
        connection.commit()
        return True


def save_questions(connection, competition, questions):
    with connection.cursor() as cursor:
        for question in questions:
            sql = "INSERT INTO questions (competition_id, question, answer_1, answer_2, answer_3, state, answer) " \
                  "VALUES ((SELECT id FROM competitions WHERE code=%s), %s, %s, %s, %s, 'not_answered', 0)"
            cursor.execute(sql, (competition, question['question'], question['answer_1'],
                                 question['answer_2'], question['answer_3']))
        connection.commit()
        return True


def get_questions(connection, league, competition, token):
    with connection.cursor() as cursor:
        response = {}
        sql = "SELECT id, question, answer_1, answer_2, answer_3, state FROM questions " \
              "WHERE competition_id IN (SELECT id FROM competitions WHERE code=%s)" \
              "ORDER BY id ASC"
        cursor.execute(sql, (competition,))
        response['questions'] = cursor.fetchall()
        sql = "SELECT question_id, answer FROM answers WHERE " \
              "user_id IN (SELECT id FROM users WHERE token=%s) AND " \
              "competition_id IN (SELECT id FROM competitions WHERE code=%s) AND " \
              "league_id IN (SELECT id FROM leagues WHERE name=%s) " \
              "ORDER BY question_id ASC"
        cursor.execute(sql, (token, competition, league))
        response['answers'] = cursor.fetchall()
        return response


def get_answers(connection, league, competition):
    with connection.cursor() as cursor:
        result = {}
        sql = "SELECT id, question, answer_1, answer_2, answer_3, state, answer FROM questions " \
              "WHERE competition_id IN (SELECT id FROM competitions WHERE code=%s)" \
              "ORDER BY id ASC"
        cursor.execute(sql, (competition,))
        result['questions'] = cursor.fetchall()
        sql = "SELECT user_id, users.name AS username, question_id, answer FROM answers " \
              "JOIN users ON (answers.user_id = users.id) " \
              "WHERE answers.competition_id IN (SELECT id FROM competitions WHERE code=%s) AND " \
              "answers.league_id IN (SELECT id FROM leagues WHERE name=%s) " \
              "ORDER BY question_id ASC "
        cursor.execute(sql, (competition, league))
        result['answers'] = cursor.fetchall()
        return result


def save_answers(connection, token, league, competition, answers):
    with connection.cursor() as cursor:
        sql = "DELETE FROM answers WHERE " \
              "user_id IN (SELECT id FROM users WHERE token=%s) AND " \
              "league_id IN (SELECT id FROM leagues WHERE name=%s) AND " \
              "competition_id IN (SELECT id FROM competitions WHERE code=%s)"
        cursor.execute(sql, (token, league, competition))
        for answer in answers:
            sql = "INSERT INTO answers (user_id, question_id, league_id, competition_id, answer) " \
                  "VALUES (" \
                  "(SELECT id FROM users WHERE token=%s), " \
                  "%s, " \
                  "(SELECT id FROM leagues WHERE name=%s), " \
                  "(SELECT id FROM competitions WHERE code=%s), " \
                  "%s)"
            cursor.execute(sql, (token, answer['question_id'], league, competition, answer['answer']))
        connection.commit()
        return True


def get_points(connection, competition):
    with connection.cursor() as cursor:
        sql = "SELECT rider_id, competition_id, stage, points FROM points " \
              "WHERE competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
              "ORDER BY rider_id ASC"

        cursor.execute(sql, (competition,))
        result = cursor.fetchall()
        return result


def delete_points(connection, competition):
    with connection.cursor() as cursor:
        sql = "UPDATE riders SET points = 0 WHERE " \
              "competition_id IN (SELECT id FROM competitions WHERE code=%s)"
        cursor.execute(sql, (competition,))

        return True


def update_points(connection, competition):
    with connection.cursor() as cursor:
        points = get_points(connection, competition)
        riders_and_points = []
        for point in points:
            found = False
            for rider_and_points in riders_and_points:
                if point['rider_id'] == rider_and_points['rider_id']:
                    rider_and_points['points'] += point['points']
                    found = True
            if not found:
                rider_and_points = dict()
                rider_and_points['rider_id'] = point['rider_id']
                rider_and_points['points'] = point['points']
                riders_and_points.append(rider_and_points)

        if delete_points(connection, competition):
            for rider in riders_and_points:
                sql = "UPDATE riders SET points=%s WHERE id=%s"
                cursor.execute(sql, (rider['points'], rider['rider_id']))
                connection.commit()
        else:
            return False

        return True


def add_points(connection, competition):
    current_competition = get_competitions(connection)[0]
    last_index = current_competition['last_index']
    year = current_competition['year']
    scraper = Scraper(logger)
    riders_and_points = scraper.get_points(current_competition['name_eus'], last_index, year)

    if riders_and_points is None:
        return False

    last_stage = get_last_stage(connection, competition)

    if last_stage == -1:
        stage = 1
    elif last_stage == 21:
        stage = 0
    elif last_stage == 0:
        return False
    else:
        stage = last_stage + 1

    if save_points(connection, competition, stage, riders_and_points):
        save_last_index(connection, competition, last_index + 1)
        return True
    else:
        return False


def get_last_stage(connection, competition):
    with connection.cursor() as cursor:
        sql = "SELECT stage FROM points " \
              "WHERE competition_id = (SELECT id FROM competitions WHERE code=%s) " \
              "ORDER BY stage DESC"
        cursor.execute(sql, (competition,))
        stages = cursor.fetchall()

        if len(stages) <= 0:
            return -1

        if stages[0]['stage'] < 21:
            return stages[0]['stage']
        elif stages[len(stages) - 1]['stage'] == 0:
            return 0
        else:
            return 21


def save_last_index(connection, competition, last_index):
    with connection.cursor() as cursor:
        sql = "UPDATE competitions SET last_index = %s " \
              "WHERE code = %s"
        cursor.execute(sql, (last_index, competition))
        connection.commit()
        return True


def get_standings(connection, league, competition):
    lineups = get_lineups(connection, league, competition)
    answers = get_answers(connection, league, competition)
    standings = []
    for lineup in lineups:
        if len(standings) == 0 or lineup['id'] != standings[len(standings) - 1]['id']:
            standing = dict()
            standing['id'] = lineup['id']
            standing['name'] = lineup['name']
            standing['points'] = lineup['points']
            standing['value'] = lineup['value']
            standings.append(standing)
        else:
            standings[len(standings) - 1]['points'] += lineup['points']
            standings[len(standings) - 1]['value'] += lineup['value']
    for standing in standings:
        for answer in answers['answers']:
            if answer['user_id'] == standing['id']:
                for question in answers['questions']:
                    if question['id'] == answer['question_id']:
                        if answer['answer'] == question['answer']:
                            standing['points'] += 50
                        break
    standings_ordered = sorted(standings, key=itemgetter('points'), reverse=True)

    return standings_ordered


def save_points(connection, competition, stage, points):
    with connection.cursor() as cursor:
        for point in points:
            sql = "INSERT INTO points (rider_id, competition_id, stage, points) " \
                  "VALUES (" \
                  "(SELECT id FROM riders WHERE name=%s AND " \
                  "competition_id = (SELECT id FROM competitions WHERE code=%s)), " \
                  "(SELECT id FROM competitions WHERE code=%s), %s, %s)"
            cursor.execute(sql, (point['name'], competition, competition, stage, point['points']))
        connection.commit()
        return True


def get_members_number(connection, league_id):
    with connection.cursor() as cursor:
        sql = "SELECT * FROM memberships WHERE league_id=%s"
        cursor.execute(sql, (league_id,))
        result = cursor.fetchall()
        return len(result)


def return_description(code, endpoint, method):
    response = dict()
    if code == 400:
        response['description'] = "Bad request."
    elif code == 401:
        response['description'] = "Unauthorized."
    elif code == 403:
        response['description'] = "Forbidden."
    elif code == 404:
        response['description'] = "Resource not found."
    elif code == 409:
        if endpoint == "/auth/register":
            response['description'] = "User already exists."
        elif endpoint == "/memberships":
            if method == "POST":
                response['description'] = "User already member of this league or league does not exist."
            elif method == "DELETE":
                response['description'] = "User is not member of this league."
        elif endpoint == "/competitions":
            if method == "POST":
                response['description'] = "Competition already exists."
            elif method == "DELETE":
                response['description'] = "Competition does not exist."
        elif endpoint == "/leagues":
            if method == "POST":
                response['description'] = "League already exists."
            elif method == "DELETE":
                response['description'] = "League does not exist."
    return json.dumps(response)


####################
#                  #
#   WEB SERVICES   #
#                  #
####################

class Token(Resource):
    def post(self):
        # args = parser.parse_args()
        # auth_token = args.get('x-auth-token')
        # if auth_token is None or auth_token == "":
        #     return return_description(403, "/auth/token", "POST"), 403
        if not request.is_json:
            return return_description(400, "/auth/token", "POST"), 400
        try:
            new_token = request.json['new_token']
            uid = request.json['uid']
        except KeyError:
            return return_description(400, "/auth/token", "POST"), 400
        connection = get_db_connection()
        try:
            if True:  # check_uid_token(connection, uid, auth_token):
                save_token(connection, uid, new_token)
                response = dict()
                response['new_token'] = new_token
                response['uid'] = uid
                return json.dumps(response), 200
            # else:
            #    return return_description(403, "/auth/token", "POST"), 403
        finally:
            connection.close()


class Register(Resource):
    def post(self):
        if not request.is_json:
            return return_description(400, "/auth/register", "POST"), 400
        obj = dict()
        try:
            obj['name'] = request.json['name']
            obj['email'] = request.json['email']
            obj['method'] = request.json['method']
            obj['uid'] = request.json['uid']
            obj['token'] = request.json['token']
        except KeyError:
            return return_description(400, "/auth/register", "POST"), 400
        try:
            obj['photo_url'] = request.json['photo_url']
        except KeyError:
            obj['photo_url'] = "null"
        connection = get_db_connection()
        try:
            if save_user(connection, obj):
                user = log_user(connection, obj['token'])
                response = dict()
                response['user'] = user
                return json.dumps(response), 200
            else:
                return return_description(409, "/auth/register", "POST"), 409
        finally:
            connection.close()


class Login(Resource):
    def post(self):
        # Commented for the moment
        # args = parser.parse_args()
        # auth_token = args.get('x-auth-token')
        # if auth_token is None or auth_token == "":
        #    return return_description(403, "/auth/login", "POST"), 403
        if not request.is_json:
            return return_description(400, "/auth/login", "POST"), 400
        try:
            new_token = request.json['new_token']
            uid = request.json['uid']
        except KeyError:
            return return_description(400, "/auth/login", "POST"), 400
        connection = get_db_connection()
        try:
            if True:  # check_uid_token(uid, auth_token):
                save_token(connection, uid, new_token)
                user = log_user(connection, new_token)
                response = dict()
                response['user'] = user
                return json.dumps(response), 200
            # else:
            #    return return_description(403, "/auth/login", "POST"), 403
        finally:
            connection.close()


class LogOut(Resource):
    def get(self):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        if auth_token is None or auth_token == "":
            return return_description(403, "/auth/logout", "GET"), 403
        connection = get_db_connection()
        try:
            if log_out(connection, auth_token):
                return return_description(200, "/auth/logout", "GET"), 200
            else:
                return return_description(403, "/auth/logout", "GET"), 403
        finally:
            connection.close()


class Competitions(Resource):
    def get(self):
        response = dict()
        connection = get_db_connection()
        try:
            response['competitions'] = get_competitions(connection)
            return json.dumps(response), 200
        finally:
            connection.close()

    def post(self):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        connection = get_db_connection()
        try:
            if auth_token is None or auth_token == "" or not valid_token(connection, auth_token):
                return return_description(403, "/competitions", "POST"), 403
            if not admin_user(connection, auth_token):
                return return_description(401, "/competitions", "POST"), 401
            if not request.is_json:
                return return_description(400, "/competitions", "POST"), 400
            obj = dict()
            try:
                obj['name'] = request.json['name']
                obj['year'] = request.json['year']
                obj['state'] = request.json['state']
                obj['code'] = request.json['code']
            except KeyError:
                return return_description(400, "/competitions", "POST"), 400
            if create_competition(connection, obj):
                return return_description(200, "/competitions", "POST"), 200
            return return_description(409, "/competitions", "POST"), 409
        finally:
            connection.close()

    def put(self):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        connection = get_db_connection()
        try:
            if auth_token is None or auth_token == "" or not valid_token(connection, auth_token):
                return return_description(403, "/competitions", "PUT"), 403
            if not admin_user(connection, auth_token):
                return return_description(401, "/competitions", "PUT"), 401
            if not request.is_json:
                return return_description(400, "/competitions", "PUT"), 400
            obj = dict()
            try:
                obj['state'] = request.json['state']
                obj['code'] = request.json['code']
            except KeyError:
                return return_description(400, "/competitions", "PUT"), 400
            if modify_competition(connection, obj):
                return return_description(200, "/competitions", "PUT"), 200
            return return_description(409, "/competitions", "PUT"), 409
        finally:
            connection.close()


class Memberships(Resource):
    def get(self):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        connection = get_db_connection()
        try:
            if auth_token is None or auth_token == "" or not valid_token(connection, auth_token):
                return return_description(403, "/memberships", "GET"), 403
            response = dict()
            response['memberships'] = get_memberships(connection, auth_token)
            return json.dumps(response), 200
        finally:
            connection.close()

    def post(self):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        connection = get_db_connection()
        try:
            if auth_token is None or auth_token == "" or not valid_token(connection, auth_token):
                return return_description(403, "/memberships", "POST"), 403
            if not request.is_json:
                return return_description(400, "/memberships", "POST"), 400
            try:
                league = request.json['league']
            except KeyError:
                return return_description(400, "/memberships", "POST"), 400
            if create_membership(connection, auth_token, league):
                response = dict()
                response['memberships'] = get_memberships(connection, auth_token)
                return json.dumps(response), 200
            return return_description(409, "/memberships", "POST"), 409

        finally:
            connection.close()

    def delete(self):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        connection = get_db_connection()
        try:
            if auth_token is None or auth_token == "" or not valid_token(connection, auth_token):
                return return_description(403, "/memberships", "DELETE"), 403
            if not request.is_json:
                return return_description(400, "/memberships", "DELETE"), 400
            try:
                league = request.json['league']
            except KeyError:
                return return_description(400, "/memberships", "DELETE"), 400
            if delete_membership(connection, auth_token, league):
                response = dict()
                response['memberships'] = get_memberships(connection, auth_token)
                return json.dumps(response), 200
            return return_description(409, "/memberships", "DELETE"), 409
        finally:
            connection.close()


class Leagues(Resource):
    def get(self):
        response = dict()
        connection = get_db_connection()
        try:
            response['leagues'] = get_leagues(connection)
            for league in response['leagues']:
                league['members'] = get_members_number(connection, league['id'])
            return json.dumps(response), 200
        finally:
            connection.close()

    def post(self):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        connection = get_db_connection()
        try:
            if auth_token is None or auth_token == "" or not valid_token(connection, auth_token):
                return return_description(403, "/leagues", "POST"), 403
            if not request.is_json:
                return return_description(400, "/leagues", "POST"), 400
            try:
                league = request.json['league']
            except KeyError:
                return return_description(400, "/leagues", "POST"), 400
            if create_league(connection, auth_token, league):
                response = dict()
                response['leagues'] = get_memberships(connection, auth_token)
                return json.dumps(response), 200
            return return_description(409, "/leagues", "POST"), 409
        finally:
            connection.close()

    def delete(self):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        connection = get_db_connection()
        try:
            if auth_token is None or auth_token == "" or not valid_token(connection, auth_token):
                return return_description(403, "/leagues", "DELETE"), 403
            if not admin_user(connection, auth_token):
                return return_description(401, "/leagues", "DELETE"), 401
            if not request.is_json:
                return return_description(400, "/leagues", "DELETE"), 400
            try:
                league = request.json['league']
            except KeyError:
                return return_description(400, "/leagues", "DELETE"), 400
            if delete_league(connection, league):
                return return_description(200, "/leagues", "DELETE"), 200
            return return_description(409, "/leagues", "DELETE"), 409
        finally:
            connection.close()


class Lineups(Resource):
    def get(self, league, competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        connection = get_db_connection()
        try:
            if auth_token is None or auth_token == "" or not valid_token(connection, auth_token):
                return return_description(403, "/lineups", "GET"), 403
            if not user_in_league(connection, auth_token, league) or not competition_started(connection, competition):
                return return_description(401, "/lineups", "GET"), 401
            response = dict()
            response['lineups'] = get_lineups(connection, league, competition)
            return json.dumps(response), 200
        finally:
            connection.close()

    def post(self, league, competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        connection = get_db_connection()
        try:
            if auth_token is None or auth_token == "" or not valid_token(connection, auth_token):
                return return_description(403, "/lineups", "POST"), 403
            if not request.is_json:
                logger.debug("Request is not JSON")
                return return_description(400, "/lineups", "POST"), 400
            try:
                logger.debug("Getting lineups")
                logger.debug("Request: " + json.dumps(request))
                lineups = request.json['lineups']
                logger.debug("Lineups: " + json.dumps(lineups))
            except KeyError:
                logger.debug("No lineups key")
                return return_description(400, "/lineups", "POST"), 400
            logger.debug("Checking access")
            if not user_in_league(connection, auth_token, league) or competition_started(connection, competition):
                return return_description(401, "/lineups", "POST"), 401
            logger.debug("User in league and competition not started")
            if save_lineups(connection, auth_token, league, competition, lineups):
                return return_description(200, "/lineups", "POST")
            else:
                logger.debug("Error saving lineups")
                return return_description(400, "/lineups", "POST"), 400
        finally:
            connection.close()


class Riders(Resource):
    def get(self, league, competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        connection = get_db_connection()
        try:
            if auth_token is None or auth_token == "" or not valid_token(connection, auth_token):
                return return_description(403, "/riders", "GET"), 403
            if not user_in_league(connection, auth_token, league) or competition_started(connection, competition):
                return return_description(401, "/riders", "GET"), 401
            return json.dumps(get_riders(connection, league, competition, auth_token)), 200
        finally:
            connection.close()

    def post(self, league, competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        connection = get_db_connection()
        try:
            if auth_token is None or auth_token == "" or not valid_token(connection, auth_token):
                return return_description(403, "/riders", "POST"), 403
            if not request.is_json:
                return return_description(400, "/riders", "POST"), 400
            try:
                riders = request.json['riders']
            except KeyError:
                return return_description(400, "/riders", "POST"), 400
            if not admin_user(connection, auth_token):
                return return_description(403, "/riders", "POST"), 403
            if save_riders(connection, competition, riders):
                return return_description(200, "/riders", "POST")
            return return_description(400, "/riders", "POST"), 400
        finally:
            connection.close()


class Questions(Resource):
    def get(self, league, competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        connection = get_db_connection()
        try:
            if auth_token is None or auth_token == "" or not valid_token(connection, auth_token):
                return return_description(403, "/questions", "GET"), 403
            if not user_in_league(connection, auth_token, league) or competition_started(connection, competition):
                return return_description(401, "/questions", "GET"), 401
            return json.dumps(get_questions(connection, league, competition, auth_token)), 200
        finally:
            connection.close()

    def post(self, league, competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        connection = get_db_connection()
        try:
            if auth_token is None or auth_token == "" or not valid_token(connection, auth_token):
                return return_description(403, "/questions", "POST"), 403
            if not request.is_json:
                return return_description(400, "/questions", "POST"), 400
            try:
                questions = request.json['questions']
            except KeyError:
                return return_description(400, "/questions", "POST"), 400
            if not admin_user(connection, auth_token):
                return return_description(403, "/questions", "POST"), 403
            if save_questions(connection, competition, questions):
                return return_description(200, "/questions", "POST")
            return return_description(400, "/questions", "POST"), 400
        finally:
            connection.close()


class Answers(Resource):
    def get(self, league, competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        connection = get_db_connection()
        try:
            if auth_token is None or auth_token == "" or not valid_token(connection, auth_token):
                return return_description(403, "/answers", "GET"), 403
            if not user_in_league(connection, auth_token, league) or not competition_started(connection, competition):
                return return_description(401, "/answers", "GET"), 401
            return json.dumps(get_answers(connection, league, competition)), 200
        finally:
            connection.close()

    def post(self, league, competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        connection = get_db_connection()
        try:
            if auth_token is None or auth_token == "" or not valid_token(connection, auth_token):
                return return_description(403, "/answers", "POST"), 403
            if not request.is_json:
                return return_description(400, "/answers", "POST"), 400
            try:
                answers = request.json['answers']
            except KeyError:
                return return_description(400, "/answers", "POST"), 400
            if not user_in_league(connection, auth_token, league) or competition_started(connection, competition):
                return return_description(401, "/answers", "POST"), 401
            if save_answers(connection, auth_token, league, competition, answers):
                return return_description(200, "/answers", "POST")
            return return_description(400, "/answers", "POST"), 400
        finally:
            connection.close()


class Standings(Resource):
    def get(self, league, competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        connection = get_db_connection()
        try:
            if auth_token is None or auth_token == "" or not valid_token(connection, auth_token):
                return return_description(403, "/standings", "GET"), 403
            if not user_in_league(connection, auth_token, league):
                return return_description(401, "/standings", "GET"), 401
            response = dict()
            response['standings'] = get_standings(connection, league, competition)
            return json.dumps(response), 200
        finally:
            connection.close()


class Default(Resource):
    def get(self):
        response = dict()
        connection = get_db_connection()
        try:
            competitions = get_competitions(connection)
            if competitions is not None and len(competitions) != 0:
                response['competitions'] = competitions[0]
                return json.dumps(response), 200
            else:
                return return_description(404, "/default", "GET"), 404
        finally:
            connection.close()


class Update(Resource):
    def get(self, competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        connection = get_db_connection()
        try:
            if auth_token is None or auth_token == "" or not admin_user(connection, auth_token):
                return return_description(403, "/update", "GET"), 403
            if update_points(connection, competition):
                return return_description(200, "/update", "GET")
            return return_description(400, "/update", "GET"), 400
        finally:
            connection.close()

    def post(self, competition):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        connection = get_db_connection()
        try:
            if auth_token is None or auth_token == "" or not admin_user(connection, auth_token):
                return return_description(403, "/update", "GET"), 403
            if add_points(connection, competition) and update_points(connection, competition):
                return return_description(200, "/update", "GET")
            return return_description(400, "/update", "GET"), 400
        finally:
            connection.close()


class Points(Resource):
    def post(self, competition, stage):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        connection = get_db_connection()
        try:
            if auth_token is None or auth_token == "" or not admin_user(connection, auth_token):
                return return_description(403, "/points", "POST"), 403
            if not request.is_json:
                return return_description(400, "/points", "POST"), 400
            try:
                points = request.json['points']
            except KeyError:
                return return_description(400, "/points", "POST"), 400
            if save_points(connection, competition, stage, points):
                return return_description(200, "/points", "POST")
            return return_description(400, "/points", "POST"), 400
        finally:
            connection.close()


# Auth endpoints
api.add_resource(Token, "/auth/token")
api.add_resource(Register, "/auth/register")
api.add_resource(Login, "/auth/login")
api.add_resource(LogOut, "/auth/logout")

# Other endpoints
api.add_resource(Competitions, "/competitions")
api.add_resource(Memberships, "/memberships")
api.add_resource(Leagues, "/leagues")
api.add_resource(Lineups, "/lineups/<string:league>/<string:competition>")
api.add_resource(Riders, "/riders/<string:league>/<string:competition>")
api.add_resource(Questions, "/questions/<string:league>/<string:competition>")
api.add_resource(Answers, "/answers/<string:league>/<string:competition>")
api.add_resource(Standings, "/standings/<string:league>/<string:competition>")
api.add_resource(Points, "/points/<string:competition>/<int:stage>")
api.add_resource(Update, "/update/<string:competition>")
api.add_resource(Default, "/default")

app.run(debug=True, port='5000', host='0.0.0.0', threaded=True)

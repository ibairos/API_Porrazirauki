import os
from operator import itemgetter

import pymysql
from deprecated import deprecated

from app.utils import get_points_scraper, Logger


class Database(object):
    def __init__(self):
        self.connection = self.get_db_connection()

    @staticmethod
    def get_db_connection():
        connection = pymysql.connect(host=os.environ.get('DB_HOST'),
                                     user=os.environ.get('DB_USER'),
                                     password=os.environ.get('DB_PWD'),
                                     db=os.environ.get('DB_NAME'),
                                     charset=os.environ.get('DB_CHARSET'),
                                     cursorclass=pymysql.cursors.DictCursor)
        return connection

    def save_token(self, uid, new_token):
        with self.connection.cursor() as cursor:
            sql = "UPDATE users " \
                  "SET token=%s " \
                  "WHERE uid=%s"
            cursor.execute(sql, (new_token, uid))
            self.connection.commit()

    def save_user(self, user):
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM users " \
                  "WHERE uid=%s"
            cursor.execute(sql, (user['uid']))
            result = cursor.fetchone()
            if result is not None:
                return False
            sql = "INSERT INTO users " \
                  "(name, email, method, photo_url, uid, token, sign_up_date, sign_in_date) " \
                  "VALUES " \
                  "(%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP , CURRENT_TIMESTAMP )"
            cursor.execute(sql, (user['name'], user['email'], user['method'], user['photo_url'],
                                 user['uid'], user['token']))
            self.connection.commit()
            return True

    def log_user(self, token):
        with self.connection.cursor() as cursor:
            sql = "UPDATE users " \
                  "SET sign_in_date=CURRENT_TIMESTAMP " \
                  "WHERE token=%s"
            cursor.execute(sql, (token,))
            sql = "UPDATE leagues " \
                  "SET last_sign_in_date=CURRENT_TIMESTAMP " \
                  "WHERE id IN " \
                  "(SELECT league_id FROM memberships WHERE user_id IN (SELECT id FROM users WHERE token=%s))"
            cursor.execute(sql, (token,))
            self.connection.commit()
            sql = "SELECT name, email, token " \
                  "FROM users " \
                  "WHERE token=%s"
            cursor.execute(sql, (token,))
            return cursor.fetchone()

    def log_out(self, auth_token):
        with self.connection.cursor() as cursor:
            sql = "UPDATE users " \
                  "SET token=%s " \
                  "WHERE token=%s"
            cursor.execute(sql, ("", auth_token))
            self.connection.commit()
            return True

    @deprecated
    def check_uid_token(self, uid, auth_token):
        # TODO implement new secure login. Look at https://firebase.google.com/docs/functions/use-cases
        with self.connection.cursor() as cursor:
            sql = "SELECT * " \
                  "FROM users " \
                  "WHERE uid=%s AND token=%s"
            cursor.execute(sql, (uid, auth_token))
            result = cursor.fetchone()
            if result is not None:
                return True
            return False

    def get_competitions(self):
        with self.connection.cursor() as cursor:
            sql = "SELECT name, year, state, code, last_index, name_eus, tropela_url, last_stage, updating " \
                  "FROM competitions " \
                  "ORDER BY id DESC"
            cursor.execute(sql)
            result = cursor.fetchall()
            return result

    def valid_token(self, token):
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM users " \
                  "WHERE token=%s"
            cursor.execute(sql, (token,))
            result = cursor.fetchone()
            if result is not None:
                return True
            return False

    def admin_user(self, token):
        with self.connection.cursor() as cursor:
            sql = "SELECT * " \
                  "FROM users " \
                  "WHERE token=%s AND id=2"
            cursor.execute(sql, (token,))
            result = cursor.fetchone()
            if result is not None:
                return True
            return False

    def create_competition(self, new_competition):
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM competitions " \
                  "WHERE code=%s"
            cursor.execute(sql, (new_competition['code'],))
            result = cursor.fetchone()
            if result is not None:
                return False
            sql = "INSERT INTO competitions " \
                  "(name, year, state, code, name_eus) " \
                  "VALUES " \
                  "(%s, %s, %s, %s, %s)"
            cursor.execute(sql, (
                new_competition['name'], new_competition['year'],
                new_competition['state'], new_competition['code'],
                new_competition['name_eus']
            ))
            self.connection.commit()
            return True

    def modify_competition(self, parameters):
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM competitions " \
                  "WHERE code=%s"
            cursor.execute(sql, (parameters['code'],))
            result = cursor.fetchone()
            if result is None:
                return False
            sql = "UPDATE competitions " \
                  "SET state=%s " \
                  "WHERE code=%s"
            cursor.execute(sql, (parameters['state'], parameters['code']))
            self.connection.commit()
            return True

    def get_memberships(self, token):
        with self.connection.cursor() as cursor:
            sql = "SELECT * " \
                  "FROM leagues " \
                  "WHERE id IN (" \
                  "SELECT league_id FROM memberships WHERE user_id IN (" \
                  "SELECT id FROM users WHERE token=%s)) " \
                  "ORDER BY id ASC"
            cursor.execute(sql, (token,))
            result = cursor.fetchall()
            return result

    def create_membership(self, token, league):
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM memberships " \
                  "WHERE user_id " \
                  "IN (SELECT id FROM users WHERE token=%s) AND league_id IN (SELECT id FROM leagues WHERE name=%s)"
            cursor.execute(sql, (token, league))
            result = cursor.fetchone()
            if result is not None:
                return False
            sql = "SELECT id " \
                  "FROM leagues " \
                  "WHERE name=%s"
            cursor.execute(sql, (league,))
            league_id = cursor.fetchone()
            if league_id is None:
                return False
            sql = "INSERT INTO memberships " \
                  "(user_id, league_id) " \
                  "VALUES " \
                  "((SELECT id FROM users WHERE token=%s), %s)"
            cursor.execute(sql, (token, league_id['id']))
            self.connection.commit()
            return True

    def delete_membership(self, token, league):
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM memberships " \
                  "WHERE user_id " \
                  "IN (SELECT id FROM users WHERE token=%s) AND league_id IN (SELECT id FROM leagues WHERE name=%s)"
            cursor.execute(sql, (token, league))
            result = cursor.fetchone()
            if result is None:
                return False
            sql = "DELETE FROM memberships " \
                  "WHERE user_id=(SELECT id FROM users WHERE token=%s) AND league_id=(SELECT id FROM leagues WHERE name=%s)"
            cursor.execute(sql, (token, league))
            self.connection.commit()
            return True

    def get_leagues(self):
        with self.connection.cursor() as cursor:
            sql = "SELECT * FROM leagues"
            cursor.execute(sql)
            result = cursor.fetchall()
            return result

    def create_league(self, token, name):
        with self.connection.cursor() as cursor:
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
            self.connection.commit()
            return True

    def delete_league(self, name):
        with self.connection.cursor() as cursor:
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
            self.connection.commit()
            return True

    def get_num_members(self, league_id):
        with self.connection.cursor() as cursor:
            sql = "SELECT * FROM memberships WHERE league_id=%s"
            cursor.execute(sql, (league_id,))
            result = cursor.fetchall()
            return len(result)

    def competition_started(self, competition):
        with self.connection.cursor() as cursor:
            sql = "SELECT * FROM competitions WHERE code=%s AND (state='started' OR state='finished')"
            cursor.execute(sql, (competition,))
            result = cursor.fetchone()
            if result is not None:
                return True
            return False

    def user_in_league(self, token, league):
        with self.connection.cursor() as cursor:
            sql = "SELECT id FROM memberships WHERE " \
                  "user_id IN (SELECT id FROM users WHERE token=%s) AND league_id IN (SELECT id FROM leagues WHERE name=%s)"
            cursor.execute(sql, (token, league))
            result = cursor.fetchone()
            if result is not None:
                return True
            return False

    def get_lineups(self, league, competition):
        with self.connection.cursor() as cursor:
            sql = "SELECT users.id, users.name, riders.name AS rider_name, riders.team, riders.value, riders.points, riders.ideal as ideal " \
                  "FROM users " \
                  "JOIN riders JOIN lineups ON (lineups.user_id = users.id AND lineups.rider_id = riders.id) " \
                  "WHERE lineups.league_id IN (SELECT id FROM leagues WHERE name=%s) " \
                  "AND lineups.competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
                  "ORDER BY users.id ASC, riders.value DESC"
            cursor.execute(sql, (league, competition))
            result = cursor.fetchall()
            return result

    def get_lineups_by_stage(self, league, competition, stage):
        with self.connection.cursor() as cursor:
            sql = "SELECT users.id, users.name, riders.id as rider_id, riders.name AS rider_name, riders.team, riders.value, 0 as points " \
                  "FROM users " \
                  "JOIN riders JOIN lineups ON (lineups.user_id = users.id AND lineups.rider_id = riders.id) " \
                  "WHERE lineups.league_id IN (SELECT id FROM leagues WHERE name=%s) " \
                  "AND lineups.competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
                  "ORDER BY users.id ASC, riders.value DESC"
            cursor.execute(sql, (league, competition))
            result = cursor.fetchall()
            sql = "SELECT riders.id as rider_id, points.points " \
                  "FROM " \
                  "	riders JOIN points " \
                  "ON " \
                  "	riders.id = points.rider_id " \
                  "WHERE " \
                  "	points.competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
                  "	AND stage=%s " \
                  "ORDER BY " \
                  "	riders.value DESC;"
            cursor.execute(sql, (competition, stage))
            points = cursor.fetchall()
            for lineup in result:
                lineup['points'] += sum([point['points'] if lineup['rider_id'] == point['rider_id'] else 0 for point in
                                         points])
            return result

    def save_lineups(self, logger: Logger, token, league, competition, lineups):
        with self.connection.cursor() as cursor:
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
            self.connection.commit()
            return True

    def get_riders(self, competition):
        with self.connection.cursor() as cursor:
            sql = "SELECT name, team, value, points, ideal FROM riders " \
                  "WHERE competition_id IN (SELECT id FROM competitions WHERE code=%s)" \
                  "ORDER BY points DESC"
            cursor.execute(sql, (competition,))
            response = cursor.fetchall()
            return response

    def get_riders_by_league(self, league, competition, token):
        with self.connection.cursor() as cursor:
            response = {}
            sql = "SELECT id, name, team, value FROM riders " \
                  "WHERE competition_id IN (SELECT id FROM competitions WHERE code=%s)" \
                  "ORDER BY value DESC"
            cursor.execute(sql, (competition,))
            response['all_riders'] = cursor.fetchall()
            sql = "SELECT riders.id, riders.name, riders.team, riders.value " \
                  "FROM riders JOIN lineups " \
                  "ON riders.id=lineups.rider_id " \
                  "WHERE lineups.user_id IN (SELECT id FROM users WHERE token=%s) " \
                  "AND lineups.competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
                  "AND lineups.league_id IN (   SELECT id FROM leagues WHERE name=%s)" \
                  "ORDER BY riders.value DESC"
            cursor.execute(sql, (token, competition, league))
            response['my_riders'] = cursor.fetchall()
            return response

    def get_rider_stats(self, competition):
        with self.connection.cursor() as cursor:
            sql = "SELECT " \
                  " riders.id as riderid, " \
                  " competition_id as comp_id, " \
                  " name, " \
                  " team, " \
                  " value, " \
                  " points, " \
                  " ideal, " \
                  " CAST((" \
                  "     (SELECT COUNT(*) " \
                  "     FROM riders JOIN lineups " \
                  "     ON riders.id = lineups.rider_id " \
                  "     WHERE riders.id = riderid) " \
                  "     / " \
                  "     (SELECT COUNT(*)/12 " \
                  "     FROM users JOIN lineups " \
                  "     ON users.id = lineups.user_id " \
                  "     WHERE competition_id = comp_id) * 100 " \
                  " ) AS FLOAT) as percentage " \
                  "FROM riders " \
                  "WHERE competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
                  "ORDER BY id ASC"
            cursor.execute(sql, (competition,))
            return cursor.fetchall()

    def save_riders(self, competition, riders):
        with self.connection.cursor() as cursor:
            sql = "SELECT lineups.id, lineups.rider_id, lineups.user_id, lineups.league_id, riders.name " \
                  "FROM lineups JOIN riders " \
                  "ON lineups.rider_id = riders.id " \
                  "WHERE lineups.competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
                  "ORDER BY lineups.user_id ASC, riders.value DESC"
            cursor.execute(sql, (competition,))
            backup = cursor.fetchall()

            sql = "DELETE FROM lineups WHERE " \
                  "competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            cursor.execute(sql, (competition,))
            sql = "DELETE FROM riders WHERE " \
                  "competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            cursor.execute(sql, (competition,))

            for rider in riders:
                sql = "INSERT INTO riders " \
                      "(competition_id, name, team, value, points) " \
                      "VALUES " \
                      "((SELECT id FROM competitions WHERE code=%s), %s, %s, %s, 0)"
                cursor.execute(sql, (competition, rider['name'], rider['team'], rider['value']))
            self.connection.commit()

            for lineup in backup:
                sql = "INSERT INTO lineups " \
                      "(league_id, competition_id, rider_id, user_id) " \
                      "VALUES " \
                      "(%s, (SELECT id FROM competitions WHERE code=%s), " \
                      "(SELECT id FROM riders WHERE name=%s AND competition_id IN " \
                      "(SELECT id FROM competitions WHERE code=%s)), %s)"
                cursor.execute(sql, (lineup['league_id'], competition, lineup['name'], competition, lineup['user_id']))
            self.connection.commit()
            return True

    def get_questions(self, competition):
        with self.connection.cursor() as cursor:
            sql = "SELECT id, question, answer_1, answer_2, answer_3, state FROM questions " \
                  "WHERE competition_id IN (SELECT id FROM competitions WHERE code=%s)" \
                  "ORDER BY id ASC"
            cursor.execute(sql, (competition,))
            return cursor.fetchall()

    def get_questions_and_answers(self, league, competition, token):
        with self.connection.cursor() as cursor:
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

    def save_questions(self, competition, questions):
        with self.connection.cursor() as cursor:
            for question in questions:
                sql = "INSERT INTO questions (competition_id, question, answer_1, answer_2, answer_3, state, answer) " \
                      "VALUES ((SELECT id FROM competitions WHERE code=%s), %s, %s, %s, %s, 'not_answered', 0)"
                cursor.execute(sql, (competition, question['question'], question['answer_1'],
                                     question['answer_2'], question['answer_3']))
            self.connection.commit()
            return True

    def put_questions(self, competition, questions_and_answers):
        with self.connection.cursor() as cursor:
            for q_and_a in questions_and_answers:
                sql = "UPDATE questions " \
                      "SET " \
                      " answer=%s, state='answered' " \
                      "WHERE " \
                      " id=%s" \
                      " AND competition_id IN (SELECT id FROM competitions WHERE code=%s)"
                cursor.execute(sql, (q_and_a['answer'], q_and_a['question_id'], competition))
            self.connection.commit()
            return True

    def get_answers(self, league, competition):
        with self.connection.cursor() as cursor:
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
                  "ORDER BY user_id ASC, question_id ASC"
            cursor.execute(sql, (competition, league))
            result['answers'] = cursor.fetchall()
            return result

    def save_answers(self, token, league, competition, answers):
        with self.connection.cursor() as cursor:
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
            self.connection.commit()
            return True

    def get_standings(self, league, competition):
        lineups = self.get_lineups(league, competition)
        answers = self.get_answers(league, competition)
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

    def save_points(self, competition, stage, points, combativity_rider=''):
        with self.connection.cursor() as cursor:
            for point in points:
                sql = "INSERT INTO points " \
                      "(rider_id, competition_id, stage, points) " \
                      "VALUES (" \
                      "(SELECT id FROM riders WHERE name=%s AND " \
                      "competition_id = (SELECT id FROM competitions WHERE code=%s)), " \
                      "(SELECT id FROM competitions WHERE code=%s), %s, %s)"
                cursor.execute(sql, (self.remove_special_chars(point['name']), competition, competition, stage,
                                     point['points']))
            if combativity_rider != '':
                sql = "INSERT INTO points " \
                      "(rider_id, competition_id, stage, points) " \
                      "VALUES (" \
                      "(SELECT id FROM riders WHERE name=%s AND " \
                      "competition_id = (SELECT id FROM competitions WHERE code=%s)), " \
                      "(SELECT id FROM competitions WHERE code=%s), %s, %s)"
                cursor.execute(sql, (self.remove_special_chars(combativity_rider), competition, competition, stage, 25))
            if points is not None and len(points) > 0:
                sql = "UPDATE competitions " \
                      "SET last_index=last_index + 1 " \
                      "WHERE code=%s AND last_index != 0"
                cursor.execute(sql, (competition,))
                sql = "UPDATE porrazirauki.competitions " \
                      "SET last_stage= CASE " \
                      " WHEN last_stage=-1 THEN 1 " \
                      " WHEN last_stage=21 THEN 0 " \
                      " WHEN last_stage>0 THEN last_stage + 1 " \
                      " ELSE 0 " \
                      "END " \
                      "WHERE code=%s"
                cursor.execute(sql, (competition,))
            self.connection.commit()
            return True

    def update_points(self, competition):
        with self.connection.cursor() as cursor:
            points = self.get_points(competition)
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

            if self.delete_points(competition):
                for rider in riders_and_points:
                    sql = "UPDATE riders SET points=%s WHERE id=%s"
                    cursor.execute(sql, (rider['points'], rider['rider_id']))
                    self.connection.commit()
            else:
                return False

            return True

    def add_points_scraper(self, logger: Logger, competition_code: str):
        logger.info("Updating points with scraper for competition: {}".format(competition_code))
        competition = None
        for comp in self.get_competitions():
            if comp['code'] == competition_code:
                competition = comp
                break
        self.set_updating_scraper(competition_code, True)
        try:
            points = get_points_scraper(logger, competition['tropela_url'], competition['last_index'])
        except Exception as e:
            self.set_updating_scraper(competition_code, False)
            logger.error("Error updating the points with the scraper", e)
            return

        logger.info("{}".format(points))

        if points is None or len(points) == 0:
            self.set_updating_scraper(competition_code, False)
            return False

        last_stage = self.get_last_stage(competition_code)

        logger.info("Last stage: %s" % last_stage)

        if last_stage == -1:
            stage = 1
        elif last_stage == 21:
            stage = 0
        elif last_stage == 0:
            return False
        else:
            stage = last_stage + 1

        self.save_points(competition_code, stage, points)
        self.set_updating_scraper(competition_code, False)
        return

    def set_updating_scraper(self, competition: str, updating: bool):
        with self.connection.cursor() as cursor:
            sql = "UPDATE competitions " \
                  "SET updating=%s " \
                  "WHERE code=%s"
            cursor.execute(sql, (updating, competition))
            self.connection.commit()
            return

    def get_points(self, competition):
        with self.connection.cursor() as cursor:
            sql = "SELECT rider_id, competition_id, stage, points " \
                  "FROM points " \
                  "WHERE competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
                  "ORDER BY rider_id ASC"

            cursor.execute(sql, (competition,))
            result = cursor.fetchall()
            return result

    def get_points_by_stage(self, competition, stage):
        with self.connection.cursor() as cursor:
            sql = "SELECT rider_id, competition_id, stage, points " \
                  "FROM points " \
                  "WHERE competition_id IN (SELECT id FROM competitions WHERE code=%s) AND stage=%s " \
                  "ORDER BY rider_id ASC"

            cursor.execute(sql, (competition, stage))
            result = cursor.fetchall()
            return result

    def delete_points(self, competition):
        with self.connection.cursor() as cursor:
            sql = "UPDATE riders " \
                  "SET points = 0 " \
                  "WHERE competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            cursor.execute(sql, (competition,))
            return True

    def get_last_stage(self, competition):
        with self.connection.cursor() as cursor:
            sql = "SELECT stage " \
                  "FROM points " \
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

    def set_ideal_team(self, competition: str, riders: list):
        with self.connection.cursor() as cursor:
            sql = "UPDATE " \
                  " riders " \
                  "SET " \
                  " ideal=0 " \
                  "WHERE " \
                  " competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            cursor.execute(sql, (competition,))
            for rider in riders:
                sql = "UPDATE " \
                      " riders " \
                      "SET" \
                      " ideal=1 " \
                      "WHERE " \
                      " name = %s " \
                      " AND competition_id IN (SELECT id FROM competitions WHERE code=%s)"
                cursor.execute(sql, (rider['name'], competition))
            self.connection.commit()
            return

    @staticmethod
    def remove_special_chars(original: str) -> str:
        special_chars = "ýãńòøöîšüçčžłëäņáàéèíìóòúù"
        replace_chars = "yanoooisucczleanaaeeiioouu"
        return original.translate(str.maketrans(special_chars, replace_chars))

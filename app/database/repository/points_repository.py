from app.database import DBAdapter
from . import CompetitionRepository, RidersPollRepository, QuestionsPollRepository
from operator import itemgetter


class PointsRepository(object):
    def __init__(self, competition_repository: CompetitionRepository, questions_poll_repository: QuestionsPollRepository, riders_poll_repository: RidersPollRepository):
        self.connection = DBAdapter().connection
        self.competition_repository = competition_repository
        self.questions_poll_repository = questions_poll_repository
        self.riders_poll_repository = riders_poll_repository

    def get_standings(self, league, competition):
        lineups = self.riders_poll_repository.get_lineups(league, competition)
        answers = self.questions_poll_repository.get_answers(league, competition)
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

    def add_points_scraper(self, competition_code: str):
        competition = None
        for comp in self.competition_repository.get_competitions():
            if comp['code'] == competition_code:
                competition = comp
                break
        self.set_updating_scraper(competition_code, True)
        try:
            points = get_points_scraper(competition['tropela_url'], competition['last_index'])
        except Exception as e:
            self.set_updating_scraper(competition_code, False)
            return

        if points is None or len(points) == 0:
            self.set_updating_scraper(competition_code, False)
            return False

        last_stage = self.get_last_stage(competition_code)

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
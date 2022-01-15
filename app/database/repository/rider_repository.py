from app.database import DBAdapter


class RidersRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection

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
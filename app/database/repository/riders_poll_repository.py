from app.database import DBAdapter


class RidersPollRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection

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

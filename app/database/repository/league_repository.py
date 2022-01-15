from app.database import DBAdapter


class LeagueRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection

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

    def get_num_members(self, league_id):
        with self.connection.cursor() as cursor:
            sql = "SELECT * FROM memberships WHERE league_id=%s"
            cursor.execute(sql, (league_id,))
            result = cursor.fetchall()
            return len(result)

    def user_in_league(self, token, league):
        with self.connection.cursor() as cursor:
            sql = "SELECT id FROM memberships WHERE " \
                  "user_id IN (SELECT id FROM users WHERE token=%s) AND league_id IN (SELECT id FROM leagues WHERE name=%s)"
            cursor.execute(sql, (token, league))
            result = cursor.fetchone()
            if result is not None:
                return True
            return False

from app.database import DBAdapter
from app.database.repository.exception import UserAlreadyInLeagueException, LeagueNotFoundException
from app.model import League


class LeagueRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection

    def get_leagues(self) -> list[League]:
        with self.connection.cursor() as cursor:
            sql = "SELECT * FROM leagues"
            cursor.execute(sql)
            return list(map(lambda c: League.from_db_object(c), cursor.fetchall()))

    def get_memberships(self, token: str) -> list[League]:
        with self.connection.cursor() as cursor:
            sql = "SELECT * " \
                  "FROM leagues " \
                  "WHERE id IN (" \
                  "SELECT league_id FROM user_memberships WHERE user_id IN (" \
                  "SELECT id FROM users WHERE token=%s)) " \
                  "ORDER BY id ASC"
            cursor.execute(sql, (token,))
            return list(map(lambda c: League.from_db_object(c), cursor.fetchall()))

    def create_membership(self, token: str, league_id: int) -> None:
        with self.connection.cursor() as cursor:
            if self.user_in_league(token, league_id):
                raise UserAlreadyInLeagueException()
            if not self.league_exists(league_id):
                raise LeagueNotFoundException()
            sql = "INSERT INTO user_memberships " \
                  "(user_id, league_id) " \
                  "VALUES " \
                  "((SELECT id FROM users WHERE token=%s), %s)"
            cursor.execute(sql, (token, league_id))
            self.connection.commit()

    def user_in_league(self, token: str, league_id: int) -> bool:
        with self.connection.cursor() as cursor:
            if not self.league_exists(league_id):
                raise LeagueNotFoundException()
            sql = "SELECT id " \
                  "FROM user_memberships " \
                  "WHERE " \
                  "user_id IN (SELECT id FROM users WHERE token=%s) " \
                  "AND league_id=%s"
            cursor.execute(sql, (token, league_id))
            return cursor.fetchone() is not None

    def league_exists(self, league_id: int) -> bool:
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM leagues " \
                  "WHERE id=%s"
            cursor.execute(sql, (league_id,))
            return cursor.fetchone() is not None

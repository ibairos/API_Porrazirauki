from app.database import DBAdapter
from app.database.repository.exception import UserAlreadyInLeagueException, LeagueNotFoundException, \
    LeagueAlreadyExistsException
from app.database.repository.exception.league_exceptions import WrongPasswordException
from app.model import League


class LeagueRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection

    def get_leagues(self) -> list[League]:
        with self.connection.cursor() as cursor:
            sql = "SELECT * FROM leagues"
            cursor.execute(sql)
            return list(map(lambda c: League.from_db_object(c), cursor.fetchall()))

    def get_league(self, league_id: int) -> League:
        with self.connection.cursor() as cursor:
            sql = "SELECT * FROM leagues WHERE id=%s"
            cursor.execute(sql, (league_id,))
            return League.from_db_object(cursor.fetchone())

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

    def get_user_membership(self, token: str, league_id: int) -> int:
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM user_memberships " \
                  "WHERE " \
                  "  user_id IN (SELECT id FROM users WHERE token=%s)" \
                  "  AND league_id=%s"
            cursor.execute(sql, (token, league_id))
            return cursor.fetchone()["id"]

    def create_membership(self, token: str, league_id: int, password: str) -> None:
        if self.user_in_league(token, league_id):
            raise UserAlreadyInLeagueException()
        if not self.league_exists(league_id):
            raise LeagueNotFoundException()
        if not self.user_authorized_to_join(league_id, password):
            raise WrongPasswordException()
        self.add_membership(token, league_id)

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

    def league_exists_by_name(self, name: str) -> bool:
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM leagues " \
                  "WHERE name=%s"
            cursor.execute(sql, (name,))
            return cursor.fetchone() is not None

    def create_league(self, token: str, new_league: League) -> int:
        if self.league_exists_by_name(new_league.name):
            raise LeagueAlreadyExistsException()
        with self.connection.cursor() as cursor:
            sql = "INSERT INTO leagues " \
                  "(name, private, password, members, creation_date, last_sign_in_date) " \
                  "VALUES " \
                  "(%s, %s, %s, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
            cursor.execute(sql, (new_league.name, new_league.private, new_league.password))
            self.connection.commit()
            league_id: int = cursor.lastrowid
            self.create_membership(token, league_id, new_league.password)
            return league_id

    def add_membership(self, token: str, league_id: int) -> None:
        with self.connection.cursor() as cursor:
            sql = "INSERT INTO user_memberships " \
                  "(user_id, league_id) " \
                  "VALUES " \
                  "((SELECT id FROM users WHERE token=%s), %s)"
            cursor.execute(sql, (token, league_id))
            self.connection.commit()

    def user_authorized_to_join(self, league_id: int, password: str) -> bool:
        league_to_join = self.get_league(league_id)
        if league_to_join.private and password != league_to_join.password:
            return False
        return True

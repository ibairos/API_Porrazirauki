import pymysql

from app.database import DBAdapter
from app.database.repository.exception import UserExistsException
from app.model import User


class AuthRepository(object):
    def __init__(self):
        self.connection: pymysql.Connection = DBAdapter().connection

    def create_user(self, user: User) -> None:
        if self.user_exists(user.uid):
            raise UserExistsException
        with self.connection.cursor() as cursor:
            sql = "INSERT INTO users " \
                  "(name, email, method, photo_url, uid, token, sign_up_date, sign_in_date) " \
                  "VALUES " \
                  "(%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
            cursor.execute(sql, (user.name, user.email, user.method, user.photo_url, user.uid, user.token))
            self.connection.commit()
        self.log_user(user.token)

    def log_user(self, token: str) -> None:
        with self.connection.cursor() as cursor:
            sql = "UPDATE users " \
                  "SET sign_in_date=CURRENT_TIMESTAMP " \
                  "WHERE token=%s"
            cursor.execute(sql, (token,))
            sql = "UPDATE leagues " \
                  "SET last_sign_in_date=CURRENT_TIMESTAMP " \
                  "WHERE id IN " \
                  "(SELECT league_id FROM user_memberships WHERE user_id IN (SELECT id FROM users WHERE token=%s))"
            cursor.execute(sql, (token,))
            self.connection.commit()

    def get_user(self, token: str) -> User:
        with self.connection.cursor() as cursor:
            sql = "SELECT name, email, token " \
                  "FROM users " \
                  "WHERE token=%s"
            cursor.execute(sql, (token,))
            return User.from_db_object(cursor.fetchone())

    def valid_token(self, token: str) -> bool:
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM users " \
                  "WHERE token=%s"
            cursor.execute(sql, (token,))
            result = cursor.fetchone()
            return result is not None

    def admin_user(self, token: str) -> bool:
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM users " \
                  "WHERE token=%s AND id=1"
            cursor.execute(sql, (token,))
            result = cursor.fetchone()
            return result is not None

    def set_token(self, uid: str, new_token: str) -> None:
        with self.connection.cursor() as cursor:
            sql = "UPDATE users SET token=%s WHERE uid=%s"
            cursor.execute(sql, (new_token, uid))
            self.connection.commit()
        self.log_user(new_token)

    def has_empty_token(self, uid: str) -> bool:
        with self.connection.cursor() as cursor:
            sql = "SELECT token FROM users WHERE uid=%s AND token=''"
            cursor.execute(sql, (uid,))
            return len(cursor.fetchall()) > 0

    def user_exists(self, uid: str) -> bool:
        with self.connection.cursor() as cursor:
            sql = "SELECT id FROM users WHERE uid=%s"
            cursor.execute(sql, (uid,))
            return len(cursor.fetchall()) > 0

    def get_users(self, league_id: int) -> list[User]:
        with self.connection.cursor() as cursor:
            sql = "SELECT name, email, uid " \
                  "FROM users JOIN user_memberships " \
                  "ON users.id = user_memberships.id " \
                  "WHERE user_memberships.league_id=%s"
            cursor.execute(sql, (league_id,))
            return list(map(lambda c: User.from_db_object(c), cursor.fetchall()))

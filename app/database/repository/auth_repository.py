import pymysql

from app.database import DBAdapter
from deprecated import deprecated

from app.database.repository.exception import UserExistsException


class AuthRepository(object):
    def __init__(self):
        self.connection: pymysql.Connection = DBAdapter().connection

    def put_token(self, uid: str, new_token: str) -> None:
        with self.connection.cursor() as cursor:
            sql = "UPDATE users " \
                  "SET token=%s " \
                  "WHERE uid=%s"
            cursor.execute(sql, (new_token, uid))
            self.connection.commit()

    def create_user(self, user: dict) -> dict:
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM users " \
                  "WHERE uid=%s"
            cursor.execute(sql, (user['uid']))
            result = cursor.fetchone()
            if result is not None:
                raise UserExistsException
            sql = "INSERT INTO users " \
                  "(name, email, method, photo_url, uid, token, sign_up_date, sign_in_date) " \
                  "VALUES " \
                  "(%s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
            cursor.execute(sql, (user['name'], user['email'], user['method'], user['photo_url'], user['uid'],
                                 user['token']))
            self.connection.commit()
        return self.get_user(user['token'])

    def log_user(self, token: str) -> None:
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

    def get_user(self, token: str) -> dict:
        with self.connection.cursor() as cursor:
            sql = "SELECT name, email, token " \
                  "FROM users " \
                  "WHERE token=%s"
            cursor.execute(sql, (token,))
            return cursor.fetchone()

    def log_out(self, token: str) -> None:
        with self.connection.cursor() as cursor:
            sql = "UPDATE users " \
                  "SET token=%s " \
                  "WHERE token=%s"
            cursor.execute(sql, ("", token))
            self.connection.commit()

    @deprecated
    def valid_credentials(self, uid: str, auth_token: str) -> bool:
        # TODO implement new secure login. Look at https://firebase.google.com/docs/functions/use-cases
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM users " \
                  "WHERE uid=%s AND token=%s"
            cursor.execute(sql, (uid, auth_token))
            result = cursor.fetchone()
            return result is not None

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
                  "WHERE token=%s AND id=2"
            cursor.execute(sql, (token,))
            result = cursor.fetchone()
            return result is not None

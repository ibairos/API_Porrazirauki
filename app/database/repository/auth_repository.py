from typing import Optional

import pymysql
from firebase_admin import auth
from firebase_admin.auth import InvalidIdTokenError, ExpiredIdTokenError, RevokedIdTokenError, UserDisabledError, \
    CertificateFetchError

from app.database import DBAdapter
from app.database.repository.exception import UserExistsException
from app.model import User
from app.utils.logger import Logger

# A session ends after this many days without a visit.
SESSION_DAYS = 90


class AuthRepository(object):
    def __init__(self):
        self.connection: pymysql.Connection = DBAdapter().connection
        self.logger = Logger(__name__)

    def create_user(self, user: User, auth_token: str) -> None:
        if self.user_exists(user.uid):
            raise UserExistsException
        with self.connection.cursor() as cursor:
            sql = "INSERT INTO users " \
                  "(name, email, method, photo_url, uid, sign_up_date, sign_in_date) " \
                  "VALUES " \
                  "(%s, %s, %s, %s, %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
            cursor.execute(sql, (user.name, user.email, user.method, user.photo_url, user.uid))
            self.connection.commit()
            sql = "INSERT INTO user_tokens " \
                  "(user_id, user_token) " \
                  "VALUES " \
                  "((SELECT id FROM users WHERE uid=%s) , %s)"
            cursor.execute(sql, (user.uid, auth_token))
            self.connection.commit()
        self.log_user(user.uid)

    def log_user(self, uid: str) -> None:
        with self.connection.cursor() as cursor:
            sql = "UPDATE users " \
                  "SET sign_in_date=CURRENT_TIMESTAMP " \
                  "WHERE uid=%s"
            cursor.execute(sql, (uid,))
            sql = "UPDATE leagues " \
                  "SET last_sign_in_date=CURRENT_TIMESTAMP " \
                  "WHERE id IN " \
                  "(SELECT league_id FROM user_memberships WHERE user_id IN (SELECT id FROM users WHERE uid=%s))"
            cursor.execute(sql, (uid,))
            self.connection.commit()

    def get_uid(self, auth_token: str) -> Optional[str]:
        """Whose session it is, or None if there is none or it has ended. Counts as a visit."""
        with self.connection.cursor() as cursor:
            sql = "SELECT users.uid AS uid, user_tokens.last_used < NOW() - INTERVAL 1 DAY AS renew " \
                  "FROM user_tokens JOIN users ON users.id=user_tokens.user_id " \
                  "WHERE user_tokens.user_token=%s AND user_tokens.last_used > NOW() - INTERVAL %s DAY"
            cursor.execute(sql, (auth_token, SESSION_DAYS))
            session = cursor.fetchone()
            if session is None:
                return None
            # Once a day is enough, and saves a write in almost every request.
            if session["renew"]:
                cursor.execute("UPDATE user_tokens SET last_used=NOW() WHERE user_token=%s", (auth_token,))
                self.connection.commit()
            return session["uid"]

    def admin_user(self, uid: str) -> bool:
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM users " \
                  "WHERE uid=%s AND id=1"
            cursor.execute(sql, (uid,))
            result = cursor.fetchone()
            return result is not None

    def set_auth_token(self, uid: str, auth_token: str) -> None:
        with self.connection.cursor() as cursor:
            sql = "INSERT IGNORE INTO user_tokens " \
                  "(user_id, user_token) " \
                  "VALUES " \
                  "((SELECT id FROM users WHERE uid=%s), %s)"
            cursor.execute(sql, (uid, auth_token))
            # Ended sessions are of no use to anyone but a thief.
            cursor.execute("DELETE FROM user_tokens WHERE last_used <= NOW() - INTERVAL %s DAY", (SESSION_DAYS,))
            self.connection.commit()
        self.log_user(uid)

    def update_user(self, user: User) -> None:
        with self.connection.cursor() as cursor:
            sql = "UPDATE users SET name=%s, email=%s, photo_url=%s WHERE uid=%s"
            cursor.execute(sql, (user.name, user.email, user.photo_url, user.uid))
            self.connection.commit()

    def user_exists(self, uid: str) -> bool:
        with self.connection.cursor() as cursor:
            sql = "SELECT id FROM users WHERE uid=%s"
            cursor.execute(sql, (uid,))
            return len(cursor.fetchall()) > 0

    def get_users(self, league_id: int) -> list[User]:
        with self.connection.cursor() as cursor:
            sql = "SELECT name, email, uid " \
                  "FROM users JOIN user_memberships " \
                  "ON users.id = user_memberships.user_id " \
                  "WHERE user_memberships.league_id=%s"
            cursor.execute(sql, (league_id,))
            return list(map(lambda c: User.from_db_object(c), cursor.fetchall()))

    def remove_token(self, token: str) -> None:
        with self.connection.cursor() as cursor:
            sql = "DELETE FROM user_tokens WHERE user_token=%s"
            cursor.execute(sql, (token,))
            self.connection.commit()

    def verify_auth_token(self, auth_token: str) -> Optional[str]:
        """Return the uid Firebase issued the token to, or None if it isn't valid."""
        try:
            return auth.verify_id_token(auth_token)["uid"]
        except CertificateFetchError as e:
            # Transient Firebase connectivity issue — do NOT log the user out.
            self.logger.error("Transient error verifying token (cert fetch): %s", e)
            return None
        except (InvalidIdTokenError, ExpiredIdTokenError, RevokedIdTokenError, UserDisabledError) as e:
            self.logger.error("Invalid/expired/revoked/disabled token: %s", e)
            self.remove_token(auth_token)
            self.logger.info("Token removed from database")
            return None

from datetime import datetime, timezone
from typing import Optional

import pymysql

from app.database import DBAdapter, commit as db_commit
from app.database.repository.exception import CompetitionExistsException, CompetitionDoesNotExistException
from app.model import Competition

COLUMNS = "name, year, state, code, number_of_stages, short_name, last_stage, logo_url, starts_at, kind, " \
          "mountain_stages, features, points_updated_at"
ANY_QUESTION = "EXISTS (SELECT 1 FROM questions WHERE questions.competition_id=competitions.id) AS any_question"


class CompetitionRepository(object):
    def __init__(self):
        self.connection: pymysql.Connection = DBAdapter().connection

    def get_competitions(self) -> list[Competition]:
        with self.connection.cursor() as cursor:
            sql = "SELECT " + COLUMNS + ", " + ANY_QUESTION + " " \
                  "FROM competitions " \
                  "ORDER BY id DESC"
            cursor.execute(sql)
            return list(map(lambda c: Competition.from_db_object(c), cursor.fetchall()))

    def get_competition(self, competition_code: str) -> Competition:
        with self.connection.cursor() as cursor:
            sql = "SELECT " + COLUMNS + ", " + ANY_QUESTION + " " \
                  "FROM competitions " \
                  "WHERE code=%s "
            cursor.execute(sql, (competition_code,))
            db_competition = cursor.fetchone()
            if db_competition is None:
                raise CompetitionDoesNotExistException
            return Competition.from_db_object(db_competition)

    def create_competition(self, new_competition: Competition) -> None:
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM competitions " \
                  "WHERE code=%s"
            cursor.execute(sql, (new_competition.code,))
            result = cursor.fetchone()
            if result is not None:
                raise CompetitionExistsException
            sql = "INSERT INTO competitions " \
                  "(" + COLUMNS + ") " \
                  "VALUES " \
                  "(%s, %s, 'NOT_STARTED', %s, %s, %s, -1, %s, %s, %s, %s, %s, NULL)"
            cursor.execute(sql, (new_competition.name, new_competition.year, new_competition.code,
                                 new_competition.number_of_stages, new_competition.short_name,
                                 new_competition.logo_url, self._utc(new_competition.starts_at),
                                 new_competition.kind, self._joined(new_competition.mountain_stages),
                                 self._joined(new_competition.features)))
            self.connection.commit()

    def modify_competition(self, edited_competition: Competition) -> None:
        """With no list of features it keeps the ones it has: a page open since before they existed sends none.

        The last stage isn't the admin's to say: see ``points_changed``.
        """
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM competitions " \
                  "WHERE code=%s"
            cursor.execute(sql, (edited_competition.code,))
            result = cursor.fetchone()
            if result is None:
                raise CompetitionDoesNotExistException
            sql = "UPDATE competitions " \
                  "SET name=%s, year=%s, state=%s, code=%s, number_of_stages=%s, short_name=%s, logo_url=%s, starts_at=%s, " \
                  "kind=%s, mountain_stages=%s, features=COALESCE(%s, features) " \
                  "WHERE code=%s"
            cursor.execute(sql, (
                edited_competition.name, edited_competition.year, edited_competition.state, edited_competition.code,
                edited_competition.number_of_stages, edited_competition.short_name, edited_competition.logo_url,
                self._utc(edited_competition.starts_at), edited_competition.kind,
                self._joined(edited_competition.mountain_stages), self._joined(edited_competition.features),
                edited_competition.code))
            self.connection.commit()

    @staticmethod
    def _utc(time: Optional[datetime]) -> Optional[datetime]:
        """A DATETIME has no time zone, so the one it's in (UTC) isn't sent."""
        return time.replace(tzinfo=None) if time else None

    @staticmethod
    def _joined(items: Optional[list]) -> Optional[str]:
        return None if items is None else ",".join(str(item) for item in items)

    def set_mountain_stages(self, competition_code: str, stages: list[int]) -> None:
        with self.connection.cursor() as cursor:
            cursor.execute("UPDATE competitions SET mountain_stages=%s WHERE code=%s",
                           (self._joined(stages), competition_code))
            db_commit(self.connection)

    def points_changed(self, competition_code: str) -> None:
        """Note when it was, and the stage they get to: 0 with the final classifications, -1 with none.

        It comes from the points and not from the stage just written: that
        one may be an earlier one again, or have just lost its points.
        """
        with self.connection.cursor() as cursor:
            sql = "UPDATE competitions " \
                  "SET points_updated_at=%s, last_stage=COALESCE((" \
                  " SELECT CASE WHEN MIN(points.stage)=0 THEN 0 ELSE MAX(points.stage) END " \
                  " FROM points " \
                  " JOIN rider_inscriptions ON rider_inscriptions.id = points.rider_inscription_id " \
                  " JOIN rider_memberships ON rider_memberships.id = rider_inscriptions.rider_membership_id " \
                  " WHERE rider_memberships.competition_id = competitions.id), -1) " \
                  "WHERE code=%s"
            cursor.execute(sql, (self._utc(datetime.now(timezone.utc)), competition_code))
            db_commit(self.connection)

    def lock_competition(self, competition_code: str) -> None:
        """Take a row lock on the competition, serializing the writes of its points and of its riders.

        The lock is held until the enclosing ``transaction()`` commits or rolls
        back. Without it two overlapping PUT /points calls can both clear and
        then re-insert the same stage, leaving the points doubled. Take it before
        reading anything: what is read first is what the transaction goes on seeing.
        """
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM competitions " \
                  "WHERE code=%s " \
                  "FOR UPDATE"
            cursor.execute(sql, (competition_code,))
            if cursor.fetchone() is None:
                raise CompetitionDoesNotExistException

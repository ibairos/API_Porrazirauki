import pymysql
from app.database import DBAdapter
from app.database.repository.exception import CompetitionExistsException, CompetitionDoesNotExistException
from app.model.competition import Competition


class CompetitionRepository(object):
    def __init__(self):
        self.connection: pymysql.Connection = DBAdapter().connection

    def get_competitions(self) -> list[Competition]:
        with self.connection.cursor() as cursor:
            sql = "SELECT name, year, state, code, number_of_stages, short_name, last_stage, updating, logo_url " \
                  "FROM competitions " \
                  "ORDER BY id DESC"
            cursor.execute(sql)
            return list(map(lambda c: Competition.from_db_object(c), cursor.fetchall()))

    def get_competition(self, competition_code: str) -> Competition:
        with self.connection.cursor() as cursor:
            sql = "SELECT name, year, state, code, number_of_stages, short_name, last_stage, updating, logo_url " \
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
                  "(name, year, state, code, number_of_stages, short_name, last_stage, updating, logo_url) " \
                  "VALUES " \
                  "(%s, %s, 'NOT_STARTED', %s, %s, %s, -1, FALSE, %s)"
            cursor.execute(sql, (new_competition.name, new_competition.year, new_competition.code,
                                 new_competition.number_of_stages, new_competition.short_name,
                                 new_competition.logo_url))
            self.connection.commit()

    def modify_competition(self, edited_competition: Competition) -> None:
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM competitions " \
                  "WHERE code=%s"
            cursor.execute(sql, (edited_competition.code,))
            result = cursor.fetchone()
            if result is None:
                raise CompetitionDoesNotExistException
            sql = "UPDATE competitions " \
                  "SET state=%s " \
                  "WHERE code=%s"
            cursor.execute(sql, (edited_competition.state, edited_competition.code))
            self.connection.commit()

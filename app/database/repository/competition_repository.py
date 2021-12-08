import pymysql

from app.database import DBAdapter
from app.database.repository.exception import CompetitionExistsException, CompetitionDoesNotExistException


class CompetitionRepository(object):
    def __init__(self):
        self.connection: pymysql.Connection = DBAdapter().connection

    def get_competitions(self) -> list:
        with self.connection.cursor() as cursor:
            sql = "SELECT name, year, state, code, number_of_stages, short_name, last_stage, updating " \
                  "FROM competitions " \
                  "ORDER BY id DESC"
            cursor.execute(sql)
            return cursor.fetchall()

    def create_competition(self, new_competition: dict) -> None:
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM competitions " \
                  "WHERE code=%s"
            cursor.execute(sql, (new_competition['code'],))
            result = cursor.fetchone()
            if result is not None:
                raise CompetitionExistsException
            sql = "INSERT INTO competitions " \
                  "(name, year, state, code, number_of_stages, short_name, last_stage, updating) " \
                  "VALUES " \
                  "(%s, %s, %s, %s, %s, %s, -1, FALSE)"
            cursor.execute(sql, (new_competition['name'], new_competition['year'], new_competition['state'],
                                 new_competition['code'], new_competition['number_of_stages'],
                                 new_competition['short_name']))
            self.connection.commit()

    def modify_competition(self, parameters: dict) -> None:
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM competitions " \
                  "WHERE code=%s"
            cursor.execute(sql, (parameters['code'],))
            result = cursor.fetchone()
            if result is None:
                raise CompetitionDoesNotExistException
            sql = "UPDATE competitions " \
                  "SET state=%s " \
                  "WHERE code=%s"
            cursor.execute(sql, (parameters['state'], parameters['code']))
            self.connection.commit()

    def competition_started(self, competition_code: str):
        with self.connection.cursor() as cursor:
            sql = "SELECT id FROM competitions WHERE code=%s AND (state='started' OR state='finished')"
            cursor.execute(sql, (competition_code,))
            result = cursor.fetchone()
            return result is not None

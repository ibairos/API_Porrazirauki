from app.database import DBAdapter, commit as db_commit
from app.database.repository.rider_repository import RiderRepository
from app.model import Penalty


class PenaltyRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection
        self.rider_db = RiderRepository()

    def add_penalty(self, uid: str, competition_code: str, league_id: int, points: int) -> None:
        with self.connection.cursor() as cursor:
            sql = "INSERT INTO penalties (user_id, competition_id, league_id, points) " \
            "VALUES (" \
            "(SELECT id FROM users WHERE uid=%s), " \
            "(SELECT id FROM competitions WHERE code=%s), " \
            "%s," \
            "%s" \
            ")"
            cursor.execute(sql, (uid, competition_code, league_id, points))
            db_commit(self.connection)

    def get_penalties(self, competition_code: str, league_id: int) -> list[Penalty]:
        with self.connection.cursor() as cursor:
            sql = "SELECT user_id, competition_id, league_id, SUM(points) as points FROM penalties " \
                  "WHERE competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
                  "AND league_id=%s " \
                  "GROUP BY user_id, competition_id"
            cursor.execute(sql, (competition_code, league_id))
            return list(map(lambda penalty: Penalty.from_db_object(penalty), list(cursor.fetchall())))

    def delete_penalty(self, competition_code: str, league_id: int, uid: str) -> None:
        with self.connection.cursor() as cursor:
            sql = "DELETE FROM penalties " \
            "WHERE " \
            "user_id IN (SELECT id FROM users WHERE uid=%s) " \
            "AND competition_id IN (SELECT id FROM competitions WHERE code=%s)" \
            "AND league_id=%s"
            cursor.execute(sql, (uid, competition_code, league_id))
            db_commit(self.connection)

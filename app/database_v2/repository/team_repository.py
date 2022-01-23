from app.database_v2 import DBAdapter
from app.database_v2.repository.exception import TeamNotFoundException, RiderMembershipNotFoundException
from app.model import Team


class TeamRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection

    def get_teams(self) -> list[Team]:
        with self.connection.cursor() as cursor:
            sql = "SELECT * FROM teams"
            cursor.execute(sql)
            return list(map(lambda c: Team.from_db_object(c), cursor.fetchall()))

    def get_team_id_by_name(self, team_name: str) -> int:
        with self.connection.cursor() as cursor:
            sql = "SELECT id " \
                  "FROM teams " \
                  "WHERE name=%s"
            cursor.execute(sql, (team_name,))
            team = cursor.fetchone()
            if team is not None:
                return team["id"]
            raise TeamNotFoundException()

    def get_team_id_by_name_or_create(self, team_name: str) -> int:
        try:
            return self.get_team_id_by_name(team_name)
        except TeamNotFoundException:
            return self.create_team(team_name)

    def create_team(self, team_name: str) -> int:
        with self.connection.cursor() as cursor:
            sql = "INSERT INTO teams (name) VALUES (%s)"
            cursor.execute(sql, (team_name,))
            self.connection.commit()
            return self.connection.insert_id()

    def add_rider_membership(self, rider_id: int, team_id: int, competition_code: str) -> int:
        with self.connection.cursor() as cursor:
            sql = "INSERT INTO rider_memberships (rider_id, team_id, competition_id) " \
                  "VALUES (%s, %s, (SELECT id FROM competitions WHERE code=%s))"
            cursor.execute(sql, (rider_id, team_id, competition_code))
            self.connection.commit()
            return self.connection.insert_id()

    def get_rider_membership_id(self, rider_id: int, team_id: int, competition_code: str) -> int:
        with self.connection.cursor() as cursor:
            sql = "SELECT id FROM rider_memberships " \
                  "WHERE " \
                  "  rider_id=%s " \
                  "  AND team_id=%s " \
                  "  AND competition_id IN (SELECT id FROM competitions WHERE code=%s))"
            cursor.execute(sql, (rider_id, team_id, competition_code))
            result = cursor.fetchone()
            if result is not None:
                return result["id"]
            raise RiderMembershipNotFoundException()

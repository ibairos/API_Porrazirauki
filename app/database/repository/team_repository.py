from app.database import DBAdapter
from app.database.repository.competition_repository import CompetitionRepository
from app.database.repository.exception import TeamNotFoundException, RiderMembershipNotFoundException
from app.database.repository.team_name_repository import TeamNameRepository
from app.model import Team, TeamAndSynonyms
from app.utils.logger import Logger


class TeamRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection
        self.team_name_db = TeamNameRepository()
        self.competition_repository = CompetitionRepository()
        self.logger = Logger(__name__)

    def get_teams(self) -> list[Team]:
        with self.connection.cursor() as cursor:
            sql = "SELECT teams.id as team_id, team_names.name as name, teams.img, teams.link " \
                  "FROM teams JOIN team_names ON teams.team_name_id = team_names.id"
            cursor.execute(sql)
            return list(map(lambda c: Team.from_db_object(c), cursor.fetchall()))

    def get_team_id_from_name_and_competition(self, team_name: str, competition_code: str) -> int:
        with self.connection.cursor() as cursor:
            sql = "SELECT teams.id as id " \
                  "FROM teams JOIN team_names JOIN rider_memberships " \
                  "ON (" \
                  "  teams.team_name_id = team_names.id " \
                  "  AND teams.id = rider_memberships.team_id" \
                  ") " \
                  "WHERE " \
                  "  team_names.name=%s " \
                  "  AND rider_memberships.competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            cursor.execute(sql, (team_name, competition_code))
            preferred_name_result = cursor.fetchone()
            if preferred_name_result is not None:
                return preferred_name_result["id"]
            sql = "SELECT teams.id as id " \
                  "FROM teams JOIN team_names JOIN team_name_synonyms JOIN rider_memberships " \
                  "ON (" \
                  "  teams.team_name_id=team_names.id " \
                  "  AND team_names.id=team_name_synonyms.preferred_name_id " \
                  "  AND teams.id = rider_memberships.team_id " \
                  ") " \
                  "WHERE " \
                  "  team_name_synonyms.synonym=%s" \
                  "  AND rider_memberships.competition_id IN (SELECT id FROM competitions WHERE code=%s) "
            cursor.execute(sql, (team_name, competition_code))
            synonym_result = cursor.fetchone()
            if synonym_result is not None:
                return synonym_result["id"]
            raise TeamNotFoundException()

    def get_team_id_from_name_and_year(self, team_name: str, year: int) -> int:
        self.logger.info(team_name)
        self.logger.info(year)
        with self.connection.cursor() as cursor:
            sql = "SELECT teams.id as id " \
                  "FROM teams JOIN team_names " \
                  "ON (teams.team_name_id=team_names.id) " \
                  "WHERE team_names.name=%s AND teams.year=%s"
            cursor.execute(sql, (team_name, year))
            preferred_name_result = cursor.fetchone()
            if preferred_name_result is not None:
                return preferred_name_result["id"]
            sql = "SELECT teams.id as id " \
                  "FROM teams JOIN team_names JOIN team_name_synonyms " \
                  "ON (" \
                  "  teams.team_name_id=team_names.id " \
                  "  AND team_names.id=team_name_synonyms.preferred_name_id" \
                  ") " \
                  "WHERE team_name_synonyms.synonym=%s AND teams.year=%s"
            cursor.execute(sql, (team_name, year))
            synonym_result = cursor.fetchone()
            if synonym_result is not None:
                return synonym_result["id"]
            raise TeamNotFoundException()

    def get_team_id_by_name_or_create(self, team_name: str, competition_code: str) -> int:
        try:
            return self.get_team_id_from_name_and_competition(team_name, competition_code)
        except TeamNotFoundException:
            return self.create_team(team_name)

    def create_team(self, team_name: str, link: str = None, img: str = None, year: int = None) -> int:
        team_name_id = self.team_name_db.create_team_name(team_name)
        with self.connection.cursor() as cursor:
            sql = "INSERT INTO teams (team_name_id, link, img, year) VALUES (%s, %s, %s, %s)"
            cursor.execute(sql, (team_name_id, link, img, year))
            self.connection.commit()
            return self.connection.insert_id()

    def add_rider_membership(self, rider_id: int, team_id: int, competition_code: str) -> int:
        with self.connection.cursor() as cursor:
            sql = "INSERT INTO rider_memberships (rider_id, team_id, competition_id) " \
                  "VALUES (%s, %s, (SELECT id FROM competitions WHERE code=%s))"
            cursor.execute(sql, (rider_id, team_id, competition_code))
            self.connection.commit()
            return cursor.lastrowid

    def get_rider_membership_id(self, rider_id: int, competition_code: str) -> int:
        with self.connection.cursor() as cursor:
            sql = "SELECT id FROM rider_memberships " \
                  "WHERE " \
                  "  rider_id=%s " \
                  "  AND competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            cursor.execute(sql, (rider_id, competition_code))
            result = cursor.fetchone()
            if result is not None:
                return result["id"]
            raise RiderMembershipNotFoundException()

    def get_rider_ids_from_membership(self, team_id: int, competition_code: str) -> list[int]:
        with self.connection.cursor() as cursor:
            sql = "SELECT rider_id FROM rider_memberships " \
                  "WHERE " \
                  " team_id=%s " \
                  " AND competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            cursor.execute(sql, (team_id, competition_code))
            return list(map(lambda r: r["rider_id"], cursor.fetchall()))

    def get_missing_synonyms(self, team_names: list[str], competition_code: str) -> list[TeamAndSynonyms]:
        team_synonyms = list()
        competition_year: int = self.competition_repository.get_competition(competition_code).year
        for team_name in team_names:
            try:
                self.get_team_id_from_name_and_year(team_name, competition_year)
            except TeamNotFoundException:
                synonyms = self.team_name_db.calculate_team_synonyms(team_name, competition_year)
                team_synonyms.append(TeamAndSynonyms(team_name, synonyms))
        return team_synonyms

    def delete_rider_membership(self, membership_id: int) -> None:
        with self.connection.cursor() as cursor:
            sql = "DELETE FROM rider_memberships WHERE id=%s"
            cursor.execute(sql, (membership_id,))
            self.connection.commit()

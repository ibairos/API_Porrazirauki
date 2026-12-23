from app.database import DBAdapter
from pyjarowinkler import distance

from app.database.repository.competition_repository import CompetitionRepository
from app.model import TeamSynonym


class TeamNameRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection

    def create_team_name(self, team_name: str) -> int:
        with self.connection.cursor() as cursor:
            sql = "INSERT INTO team_names (name) VALUES (%s)"
            cursor.execute(sql, (team_name,))
            self.connection.commit()
            return cursor.lastrowid

    def create_team_name_synonym(self, team_name_id: int, synonym: str) -> int:
        with self.connection.cursor() as cursor:
            sql = "INSERT INTO team_name_synonyms (synonym, preferred_name_id) VALUES (%s, %s)"
            cursor.execute(sql, (synonym, team_name_id))
            self.connection.commit()
            return cursor.lastrowid

    def add_team_synonyms(self, synonyms: list[TeamSynonym]):
        for synonym in synonyms:
            self.create_team_name_synonym(synonym.preferred_name_id, synonym.synonym)

    def get_new_team_names(self, year: int) -> dict[str, TeamSynonym]:
        with self.connection.cursor() as cursor:
            team_names = dict()
            sql = "SELECT team_names.id, team_names.name " \
                  "FROM teams JOIN team_names " \
                  "ON (" \
                  "  teams.team_name_id = team_names.id " \
                  ") " \
                  "WHERE " \
                  "  teams.year=%s"
            cursor.execute(sql, (year,))
            for team_name in cursor.fetchall():
                team_names[team_name["name"]] = TeamSynonym(team_name["id"], team_name["name"])
            sql = "SELECT team_name_synonyms.preferred_name_id, team_name_synonyms.synonym " \
                  "FROM teams JOIN team_names JOIN team_name_synonyms " \
                  "ON (" \
                  "  teams.team_name_id=team_names.id " \
                  "  AND team_names.id=team_name_synonyms.preferred_name_id " \
                  ") " \
                  "WHERE " \
                  "  teams.year=%s"
            cursor.execute(sql, (year,))
            for team_synonym in cursor.fetchall():
                team_names[team_synonym["synonym"]] = TeamSynonym(team_synonym["preferred_name_id"],
                                                                  team_synonym["synonym"])
            return team_names

    def calculate_team_synonyms(self, name: str, competition_year: int) -> list[TeamSynonym]:
        team_synonyms: dict[str, TeamSynonym] = self.get_new_team_names(competition_year)
        for key, team_synonym in team_synonyms.items():
            # Called "distance", but it is a similarity: 1 is the same name.
            team_synonym.distance = distance.get_jaro_winkler_similarity(name, key, scaling=0.01)
        ordered_synonyms = sorted(team_synonyms.values(), key=lambda s: s.distance, reverse=True)
        return ordered_synonyms[0:25]

from __future__ import annotations

from app.database import DBAdapter
from app.season.plan import GameTeam, SeasonPlan


class SeasonRepository(object):
    """Its writes don't commit: they belong to the caller's ``transaction()``."""

    def __init__(self):
        self.connection = DBAdapter().connection

    def get_teams(self, year: int) -> list[GameTeam]:
        """The teams of the year and the one before. Another run has to wait here until this one ends."""
        with self.connection.cursor() as cursor:
            cursor.execute(
                "SELECT teams.id as id, teams.year as year, teams.link as link, team_names.id as name_id, "
                "team_names.name as name, team_name_synonyms.synonym as synonym "
                "FROM teams JOIN team_names ON teams.team_name_id=team_names.id "
                "LEFT JOIN team_name_synonyms ON team_name_synonyms.preferred_name_id=team_names.id "
                "WHERE teams.year IN (%s, %s) ORDER BY teams.id, team_name_synonyms.id FOR UPDATE", (year - 1, year))
            teams: dict[int, GameTeam] = {}
            for row in cursor.fetchall():
                team = teams.setdefault(row["id"], GameTeam(row["year"], row["name"], [], row["link"], row["name_id"]))
                if row["synonym"]:
                    team.synonyms.append(row["synonym"])
            return list(teams.values())

    def get_cq_ids(self) -> dict[str, int]:
        """The riders.id of everybody who has a number in CQ Ranking, by that number."""
        with self.connection.cursor() as cursor:
            cursor.execute("SELECT id, cq_id FROM riders WHERE cq_id IS NOT NULL")
            return {str(row["cq_id"]): row["id"] for row in cursor.fetchall()}

    def save(self, plan: SeasonPlan) -> None:
        with self.connection.cursor() as cursor:
            for team in plan.teams:
                cursor.execute("INSERT INTO team_names (name) VALUES (%s)", (team.name,))
                name_id = cursor.lastrowid
                cursor.execute("INSERT INTO teams (team_name_id, link, year) VALUES (%s, %s, %s)",
                               (name_id, team.link, team.year))
                self._add_synonyms(cursor, name_id, team.synonyms)
            for team, after in plan.changed_teams:
                cursor.execute("UPDATE team_names SET name=%s WHERE id=%s", (after.name, team.name_id))
                cursor.execute("UPDATE teams SET link=%s WHERE team_name_id=%s", (after.link, team.name_id))
                self._add_synonyms(cursor, team.name_id, [name for name in after.synonyms if name not in team.synonyms])
            for rider in plan.riders:
                cursor.execute("INSERT INTO rider_names (name) VALUES (%s)", (rider.name,))
                cursor.execute(
                    "INSERT INTO riders (rider_name_id, country, img, link, cq_id) VALUES (%s, %s, %s, %s, %s)",
                    (cursor.lastrowid, rider.country, rider.img, rider.link, rider.link.split("=")[1]))
            for column, values in (("cq_id", [(rider, person.cq_id) for rider, person in plan.recognized]),
                                   ("img", plan.photos), ("country", plan.countries)):
                cursor.executemany("UPDATE riders SET {}=%s WHERE id=%s".format(column),
                                   [(value, rider.rider_id) for rider, value in values])

    @staticmethod
    def _add_synonyms(cursor, name_id: int, synonyms: list[str]) -> None:
        cursor.executemany("INSERT INTO team_name_synonyms (synonym, preferred_name_id) VALUES (%s, %s)",
                           [(synonym, name_id) for synonym in synonyms])

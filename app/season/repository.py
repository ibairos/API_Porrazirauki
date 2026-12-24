from __future__ import annotations

from app.database import DBAdapter
from app.season.plan import GameTeam, SeasonPlan


class SeasonRepository(object):
    """Its writes don't commit: they belong to the caller's ``transaction()``."""

    def __init__(self):
        self.connection = DBAdapter().connection

    def get_teams(self, *years: int) -> list[GameTeam]:
        with self.connection.cursor() as cursor:
            cursor.execute(
                "SELECT teams.id as id, teams.year as year, teams.link as link, "
                "team_names.name as name, team_name_synonyms.synonym as synonym "
                "FROM teams JOIN team_names ON teams.team_name_id=team_names.id "
                "LEFT JOIN team_name_synonyms ON team_name_synonyms.preferred_name_id=team_names.id "
                "WHERE teams.year IN %s ORDER BY teams.id, team_name_synonyms.id", (years,))
            teams: dict[int, GameTeam] = {}
            for row in cursor.fetchall():
                team = teams.setdefault(row["id"], GameTeam(row["year"], row["name"], [], row["link"]))
                if row["synonym"]:
                    team.synonyms.append(row["synonym"])
            return list(teams.values())

    def save(self, plan: SeasonPlan) -> None:
        with self.connection.cursor() as cursor:
            for team in plan.teams:
                cursor.execute("INSERT INTO team_names (name) VALUES (%s)", (team.name,))
                name_id = cursor.lastrowid
                cursor.execute("INSERT INTO teams (team_name_id, link, year) VALUES (%s, %s, %s)",
                               (name_id, team.link, team.year))
                cursor.executemany("INSERT INTO team_name_synonyms (synonym, preferred_name_id) VALUES (%s, %s)",
                                   [(synonym, name_id) for synonym in team.synonyms])
            for rider in plan.riders:
                cursor.execute("INSERT INTO rider_names (name) VALUES (%s)", (rider.name,))
                cursor.execute("INSERT INTO riders (rider_name_id, country, img, link) VALUES (%s, %s, %s, %s)",
                               (cursor.lastrowid, rider.country, rider.img, rider.link))
            cursor.executemany("UPDATE riders SET img=%s WHERE id=%s",
                               [(photo, rider.rider_id) for rider, photo in plan.photos])

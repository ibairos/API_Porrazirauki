from collections import defaultdict
from typing import Optional

from app.database import DBAdapter, commit as db_commit, transaction
from app.database.repository.league_repository import LeagueRepository
from app.model import AllLineupsItem, Competition, Rider


class RidersPollRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection
        self.league_db = LeagueRepository()

    def get_lineups(self, league_id: int, competition: Competition) -> list[AllLineupsItem]:
        return self._all_lineups(league_id, competition.code, self._fetch_league_lineups(league_id, competition))

    def get_lineups_by_stage(self, league_id: int, competition: Competition, stage: int) -> list[AllLineupsItem]:
        lineups = self._fetch_league_lineups(league_id, competition)
        stage_points = self._fetch_stage_points(competition.code, stage)
        for riders in lineups.values():
            for rider in riders:
                rider.points = stage_points.get(rider.inscription_id, 0)
        return self._all_lineups(league_id, competition.code, lineups)

    def _all_lineups(self, league_id: int, competition_code: str, lineups: dict[int, list[Rider]]) -> list[AllLineupsItem]:
        return [
            AllLineupsItem(user["user_membership_id"], user["username"], lineups[user["user_membership_id"]],
                           self.calculate_user_points(lineups[user["user_membership_id"]]))
            for user in self.get_registered_users(league_id, competition_code)
        ]

    def get_registered_users(self, league_id: int, competition_code: str) -> list[dict]:
        """The players of the league with a lineup in the competition."""
        with self.connection.cursor() as cursor:
            sql = "SELECT users.name as username, user_memberships.id as user_membership_id " \
                  "FROM users JOIN user_memberships ON users.id=user_memberships.user_id " \
                  "WHERE " \
                  "  user_memberships.league_id=%s " \
                  "  AND user_memberships.id IN (SELECT user_membership_id FROM riders_poll WHERE competition_id IN (SELECT id FROM competitions WHERE code=%s)) " \
                  "ORDER BY user_memberships.id"
            cursor.execute(sql, (league_id, competition_code))
            return cursor.fetchall()

    def save_user_lineups(self, uid: str, competition_code: str, league_id: int, riders: list[Rider],
                          captain_id: Optional[int]) -> None:
        """Replace the user's lineup; if anything fails, the previous one stays."""
        with transaction(), self.connection.cursor() as cursor:
            self.league_db.lock_user_membership(uid, league_id)
            self.clear_user_lineups(uid, league_id, competition_code)
            for rider in riders:
                sql = "INSERT INTO riders_poll " \
                      "(" \
                      "  user_membership_id, " \
                      "  competition_id, " \
                      "  rider_inscription_id, " \
                      "  captain" \
                      ") " \
                      "VALUES " \
                      "(" \
                      "  (SELECT id FROM user_memberships WHERE user_id=(SELECT id FROM users WHERE uid=%s) AND league_id=%s), " \
                      "  (SELECT id FROM competitions WHERE code=%s), " \
                      "  (" \
                      "    SELECT rider_inscriptions.id FROM riders JOIN rider_memberships JOIN rider_inscriptions " \
                      "    ON (" \
                      "      riders.id=rider_memberships.rider_id " \
                      "      AND rider_inscriptions.rider_membership_id=rider_memberships.id" \
                      "    ) " \
                      "    WHERE riders.id=%s AND rider_memberships.competition_id IN (SELECT id FROM competitions WHERE code=%s)" \
                      "  ), " \
                      "  %s" \
                      ")"
                cursor.execute(sql, (uid, league_id, competition_code, rider.rider_id, competition_code,
                                     rider.rider_id == captain_id))
            db_commit(self.connection)

    def fetch_user_lineups(self, user_membership_id: int, competition_code: str) -> list[Rider]:
        return self._fetch_lineups(competition_code, "riders_poll.user_membership_id=%s", user_membership_id)[
            user_membership_id]

    def _fetch_league_lineups(self, league_id: int, competition: Competition) -> dict[int, list[Rider]]:
        """Everyone's riders in one query: one per player adds up on the Raspberry Pi."""
        players = "riders_poll.user_membership_id IN (SELECT id FROM user_memberships WHERE league_id=%s)"
        lineups = self._fetch_lineups(competition.code, players, league_id)
        if not competition.rules.captain:
            # Chosen before the admin took the captain away from the race.
            for rider in (rider for riders in lineups.values() for rider in riders):
                rider.captain = False
        return lineups

    def _fetch_lineups(self, competition_code: str, players: str, players_id: int) -> dict[int, list[Rider]]:
        """The riders of each user_membership_id, the most expensive first.

        ``players`` is the SQL condition that picks whose, with one %s for
        ``players_id``.
        """
        lineups: dict[int, list[Rider]] = defaultdict(list)
        with self.connection.cursor() as cursor:
            sql = "SELECT riders_poll.user_membership_id as user_membership_id, riders.id as rider_id, rider_names.name as name, team_names.name as team, " \
                  "riders.country as country, riders.img as img, riders.link as link, " \
                  "rider_inscriptions.value as value, rider_inscriptions.points as points, " \
                  "rider_inscriptions.ideal as ideal, rider_inscriptions.id as inscription_id, " \
                  "riders_poll.captain as captain " \
                  "FROM riders JOIN rider_names JOIN teams JOIN team_names JOIN rider_memberships JOIN rider_inscriptions JOIN riders_poll " \
                  "ON (" \
                  "  riders.rider_name_id=rider_names.id " \
                  "  AND teams.team_name_id=team_names.id " \
                  "  AND riders.id=rider_memberships.rider_id " \
                  "  AND rider_memberships.team_id=teams.id " \
                  "  AND rider_inscriptions.rider_membership_id=rider_memberships.id " \
                  "  AND riders_poll.rider_inscription_id=rider_inscriptions.id " \
                  ") " \
                  "WHERE " \
                  "  rider_memberships.competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
                  "  AND " + players + " " \
                  "ORDER BY rider_inscriptions.value DESC, riders_poll.id"
            cursor.execute(sql, (competition_code, players_id))
            for row in cursor.fetchall():
                lineups[row["user_membership_id"]].append(Rider.from_db_object(row))
        return lineups

    def _fetch_stage_points(self, competition_code: str, stage: int) -> dict[int, int]:
        """Points in one stage by rider_inscription_id. Riders without any are left out."""
        with self.connection.cursor() as cursor:
            sql = "SELECT points.rider_inscription_id as inscription_id, SUM(points.points) as points " \
                  "FROM points JOIN rider_inscriptions JOIN rider_memberships " \
                  "ON (" \
                  "  points.rider_inscription_id=rider_inscriptions.id " \
                  "  AND rider_inscriptions.rider_membership_id=rider_memberships.id " \
                  ") " \
                  "WHERE " \
                  "  points.stage=%s " \
                  "  AND rider_memberships.competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
                  "GROUP BY points.rider_inscription_id"
            cursor.execute(sql, (stage, competition_code))
            return {row["inscription_id"]: int(row["points"]) for row in cursor.fetchall()}

    def clear_user_lineups(self, uid: str, league_id: int, competition_code: str) -> None:
        with self.connection.cursor() as cursor:
            sql = "DELETE FROM riders_poll " \
                  "WHERE " \
                  "  user_membership_id IN (SELECT id FROM user_memberships WHERE user_id=(SELECT id FROM users WHERE uid=%s) AND league_id=%s) " \
                  "  AND competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            cursor.execute(sql, (uid, league_id, competition_code))
            db_commit(self.connection)

    def delete_rider_inscription_polls(self, rider_inscription_id: int) -> None:
        with self.connection.cursor() as cursor:
            sql = "DELETE FROM riders_poll WHERE rider_inscription_id=%s"
            cursor.execute(sql, (rider_inscription_id,))
            db_commit(self.connection)

    def count_lineups_by_rider(self, competition_code: str) -> dict[int, int]:
        """How many lineups of any league each rider is in, by rider id. Riders in none are left out."""
        with self.connection.cursor() as cursor:
            sql = "SELECT rider_memberships.rider_id as rider_id, COUNT(*) as lineups " \
                  "FROM riders_poll JOIN rider_inscriptions JOIN rider_memberships " \
                  "ON (" \
                  "  riders_poll.rider_inscription_id=rider_inscriptions.id " \
                  "  AND rider_inscriptions.rider_membership_id=rider_memberships.id " \
                  ") " \
                  "WHERE rider_memberships.competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
                  "GROUP BY rider_memberships.rider_id"
            cursor.execute(sql, (competition_code,))
            return {row["rider_id"]: row["lineups"] for row in cursor.fetchall()}

    @staticmethod
    def calculate_user_points(lineups: list[Rider]) -> int:
        return sum(rider.points + rider.captain_bonus for rider in lineups)

from app.database import DBAdapter, commit as db_commit, transaction
from app.database.repository.league_repository import LeagueRepository
from app.model import AllLineupsItem, Rider


class RidersPollRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection
        self.league_db = LeagueRepository()

    def get_lineups(self, league_id: int, competition_code: str) -> list[AllLineupsItem]:
        registered_users = self.get_registered_users(league_id, competition_code)
        all_lineups = list()
        for registered_user in registered_users:
            user_lineups = self.fetch_user_lineups(registered_user["user_membership_id"], competition_code)
            points = self.calculate_user_points(user_lineups)
            all_lineups.append(AllLineupsItem(registered_user["user_membership_id"], registered_user["username"], user_lineups, points))
        return all_lineups

    def get_registered_users(self, league_id: int, competition_code: str) -> list[dict]:
        with self.connection.cursor() as cursor:
            sql = "SELECT DISTINCT users.name as username, user_memberships.id as user_membership_id " \
                  "FROM users JOIN user_memberships JOIN riders_poll " \
                  "ON (users.id=user_memberships.user_id AND user_memberships.id=riders_poll.user_membership_id) " \
                  "WHERE " \
                  "  user_memberships.league_id=%s " \
                  "  AND user_memberships.id IN (SELECT user_membership_id FROM riders_poll WHERE competition_id IN (SELECT id FROM competitions WHERE code=%s))"
            cursor.execute(sql, (league_id, competition_code))
            return cursor.fetchall()

    def get_lineups_by_stage(self, league_id: int, competition_code: str, stage: int) -> list[AllLineupsItem]:
        registered_users = self.get_registered_users(league_id, competition_code)
        all_lineups = list()
        for registered_user in registered_users:
            user_lineups = self.fetch_user_lineups_by_stage(registered_user["user_membership_id"], competition_code, stage)
            points = self.calculate_user_points(user_lineups)
            all_lineups.append(AllLineupsItem(registered_user["user_membership_id"], registered_user["username"], user_lineups, points))
        return all_lineups

    def save_user_lineups(self, uid: str, competition_code: str, league_id: int, riders: list[Rider]) -> None:
        """Replace the user's lineup; if anything fails, the previous one stays."""
        with transaction(), self.connection.cursor() as cursor:
            self.league_db.lock_user_membership(uid, league_id)
            self.clear_user_lineups(uid, league_id, competition_code)
            for rider in riders:
                sql = "INSERT INTO riders_poll " \
                      "(" \
                      "  user_membership_id, " \
                      "  competition_id, " \
                      "  rider_inscription_id" \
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
                      "  )" \
                      ")"
                cursor.execute(sql, (uid, league_id, competition_code, rider.rider_id, competition_code))
            db_commit(self.connection)

    def fetch_user_lineups(self, user_membership_id: int, competition_code: str) -> list[Rider]:
        with self.connection.cursor() as cursor:
            sql = "SELECT riders.id as rider_id, rider_names.name as name, team_names.name as team, " \
                  "riders.country as country, riders.img as img, riders.link as link, " \
                  "rider_inscriptions.value as value, rider_inscriptions.points as points, " \
                  "rider_inscriptions.ideal as ideal, rider_inscriptions.id as inscription_id " \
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
                  "  AND riders_poll.user_membership_id=%s " \
                  "ORDER BY rider_inscriptions.value DESC"
            cursor.execute(sql, (competition_code, user_membership_id))
            return list(map(lambda c: Rider.from_db_object(c), cursor.fetchall()))

    def fetch_user_lineups_by_stage(self, user_membership_id: int, competition_code: str, stage: int) -> list[Rider]:
        user_lineups = self.fetch_user_lineups(user_membership_id, competition_code)
        for rider in user_lineups:
            rider.points = self.fetch_rider_points_by_stage(rider.inscription_id, stage)
        return user_lineups

    def fetch_rider_points_by_stage(self, rider_inscription_id: int, stage: int) -> int:
        with self.connection.cursor() as cursor:
            sql = "SELECT points FROM points WHERE rider_inscription_id=%s AND stage=%s"
            cursor.execute(sql, (rider_inscription_id, stage))
            return sum(list(map(lambda p: p["points"], cursor.fetchall())))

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
            self.connection.commit()

    @staticmethod
    def calculate_user_points(lineups: list[Rider]) -> int:
        return sum(l.points for l in lineups)

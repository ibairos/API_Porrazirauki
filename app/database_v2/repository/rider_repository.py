from app.database import DBAdapter
from app.model import Rider


class RiderRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection

    def get_riders_by_competition_and_user(self, token: str, competition_code: str) -> list[Rider]:
        all_riders = self.get_riders_by_competition(competition_code)
        selected_rider_ids = self.get_selected_rider_ids(token, competition_code)
        for rider in all_riders:
            if rider.rider_id in selected_rider_ids:
                rider.selected = True
        return all_riders

    def get_riders_by_competition(self, competition_code: str) -> list[Rider]:
        with self.connection.cursor() as cursor:
            sql = "SELECT riders.id as rider_id, rider_names.name as name, teams.name as team, " \
                  "rider_inscriptions.value as value, rider_inscriptions.points as points, " \
                  "rider_inscriptions.ideal as ideal " \
                  "FROM riders JOIN rider_names JOIN teams JOIN rider_memberships JOIN rider_inscriptions " \
                  "ON (" \
                  "  riders.rider_name_id = rider_names.id " \
                  "  AND riders.id = rider_memberships.rider_id " \
                  "  AND rider_memberships.team_id = teams.id " \
                  "  AND rider_inscriptions.rider_membership_id = rider_memberships.id" \
                  ") " \
                  "WHERE rider_memberships.competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
                  "ORDER BY rider_inscriptions.value DESC"
            cursor.execute(sql, (competition_code,))
            return list(map(lambda r: Rider.from_db_object(r), cursor.fetchall()))

    def get_selected_rider_ids(self, token: str, competition_code: str) -> list[int]:
        with self.connection.cursor() as cursor:
            sql = "SELECT riders.id as id " \
                  "FROM riders JOIN riders_poll JOIN rider_memberships JOIN rider_inscriptions " \
                  "ON (" \
                  "  AND riders.id = rider_memberships.rider_id " \
                  "  AND rider_inscriptions.rider_membership_id = rider_memberships.id " \
                  "  AND riders_poll.rider_inscription_id = rider_inscriptions.id" \
                  ") " \
                  "WHERE " \
                  "  riders_poll.competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
                  "  AND riders_poll.user_id IN (SELECT id FROM users WHERE token=%s)"
            cursor.execute(sql, (competition_code, token))
            return list(map(lambda c: c["id"], cursor.fetchall()))

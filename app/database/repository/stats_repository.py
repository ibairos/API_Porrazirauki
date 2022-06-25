import pymysql

from app.database import DBAdapter
from app.database.repository.competition_repository import CompetitionRepository
from app.database.repository.rider_repository import RiderRepository
from app.database.repository.riders_poll_repository import RidersPollRepository
from app.model import StatsItem


class StatsRepository(object):
    def __init__(self):
        self.connection: pymysql.Connection = DBAdapter().connection
        self.riders_poll_db = RidersPollRepository()
        self.rider_db = RiderRepository()
        self.comp_db = CompetitionRepository()

    def get_stats(self, competition_code: str) -> list[StatsItem]:
        riders = self.rider_db.get_riders_by_competition(competition_code)
        competition_started = self.comp_db.get_competition(competition_code).state != "NOT_STARTED"
        return list(map(lambda rider: StatsItem(
            rider.ideal,
            rider.name,
            rider.team,
            rider.country,
            rider.points,
            rider.value,
            rider.points / rider.value,
            self.get_picked_percentage(rider.rider_id, competition_code) if competition_started else None,
            rider.img,
            rider.link
        ), riders))

    def get_picked_percentage(self, rider_id: int, competition_code: str, number_of_riders: int = 12) -> float:
        with self.connection.cursor() as cursor:
            times_picked_sql = "SELECT COUNT(*) as times_picked " \
                               "  FROM riders JOIN riders_poll JOIN rider_inscriptions JOIN rider_memberships " \
                               "  ON " \
                               "    riders.id = rider_memberships.rider_id " \
                               "    AND rider_memberships.id=rider_inscriptions.rider_membership_id " \
                               "    AND riders_poll.rider_inscription_id=rider_inscriptions.id " \
                               "  WHERE " \
                               "    riders.id=%s " \
                               "    AND rider_memberships.competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            cursor.execute(times_picked_sql, (rider_id, competition_code))
            times_picked = cursor.fetchone()["times_picked"]
            total_polls_sql = "SELECT COUNT(*) as total_polls FROM riders_poll " \
                              "WHERE riders_poll.competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            cursor.execute(total_polls_sql, (competition_code,))
            total_polls = cursor.fetchone()["total_polls"] / number_of_riders
            return (times_picked * 100) / total_polls if total_polls != 0 else 0

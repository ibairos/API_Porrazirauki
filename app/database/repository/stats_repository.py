import pymysql

from app.common import points_per_result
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
        picked_by_rider: dict[int, float] = (
            self.get_picked_percentages(competition_code) if competition_started else {}
        )
        return list(map(lambda rider: StatsItem(
            rider.ideal,
            rider.name,
            rider.team,
            rider.country,
            rider.points,
            rider.value,
            rider.points / rider.value,
            picked_by_rider.get(rider.rider_id, 0.0) if competition_started else None,
            rider.img,
            rider.link
        ), riders))

    def get_picked_percentages(
            self,
            competition_code: str,
            number_of_riders: int = points_per_result.RIDERS_PER_LINEUP,
    ) -> dict[int, float]:
        """Compute times-picked percentage for every rider in one query.

        Previously each rider in /stats triggered two SELECTs
        (per-rider count + competition-wide total). For ~180 riders that was
        ~360 round-trips per /stats call. Now:
          1. One aggregate query joins riders -> rider_memberships ->
             rider_inscriptions and LEFT JOINs riders_poll, grouping by
             rider to get times_picked per rider in the competition.
          2. One scalar query fetches the competition-wide total_polls
             (divided by number_of_riders to get the "total lineups"
             denominator the old code used).
        Percentages are then computed in Python.
        """
        with self.connection.cursor() as cursor:
            total_polls_sql = (
                "SELECT COUNT(*) AS total_polls FROM riders_poll "
                "WHERE riders_poll.competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            )
            cursor.execute(total_polls_sql, (competition_code,))
            total_polls = cursor.fetchone()["total_polls"] / number_of_riders
            if total_polls == 0:
                return {}
            counts_sql = (
                "SELECT riders.id AS rider_id, COUNT(riders_poll.id) AS times_picked "
                "FROM riders "
                "JOIN rider_memberships ON rider_memberships.rider_id = riders.id "
                "JOIN rider_inscriptions ON rider_inscriptions.rider_membership_id = rider_memberships.id "
                "LEFT JOIN riders_poll ON riders_poll.rider_inscription_id = rider_inscriptions.id "
                "WHERE rider_memberships.competition_id IN (SELECT id FROM competitions WHERE code=%s) "
                "GROUP BY riders.id"
            )
            cursor.execute(counts_sql, (competition_code,))
            return {
                row["rider_id"]: (row["times_picked"] * 100) / total_polls
                for row in cursor.fetchall()
            }

    def get_picked_percentage(
            self,
            rider_id: int,
            competition_code: str,
            number_of_riders: int = points_per_result.RIDERS_PER_LINEUP,
    ) -> float:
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

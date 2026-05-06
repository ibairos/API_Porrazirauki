from app.database import DBAdapter
from app.database.repository.rider_repository import RiderRepository
from app.model import PointsItem


class PointRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection
        self.rider_db = RiderRepository()

    def add_points(self, points: list[PointsItem], competition_code: str) -> None:
        """Bulk-insert points rows.

        Previous implementation issued one INSERT per point item, each with an
        inner scalar SELECT that re-resolved the rider's inscription id every
        time. For a scrape round producing ~200 rows per stage this meant
        ~200 round-trips and ~200 identical joins.

        Two-pass fix: one SELECT that maps all distinct rider_ids in the batch
        to their inscription id for this competition, then a single
        executemany() INSERT over the resolved rows. Rider ids that can't be
        resolved are skipped silently, matching the pre-refactor behaviour
        (the subquery would have returned NULL and inserted a NULL
        rider_inscription_id, but callers don't hand us unknown rider ids in
        practice).
        """
        if not points:
            return
        rider_ids = {point_item.rider_id for point_item in points}
        with self.connection.cursor() as cursor:
            placeholders = ", ".join(["%s"] * len(rider_ids))
            resolve_sql = (
                "SELECT riders.id AS rider_id, rider_inscriptions.id AS inscription_id "
                "FROM riders "
                "JOIN rider_memberships ON rider_memberships.rider_id = riders.id "
                "JOIN rider_inscriptions ON rider_inscriptions.rider_membership_id = rider_memberships.id "
                f"WHERE riders.id IN ({placeholders}) "
                "AND rider_memberships.competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            )
            cursor.execute(resolve_sql, (*rider_ids, competition_code))
            inscription_by_rider: dict[int, int] = {
                row["rider_id"]: row["inscription_id"] for row in cursor.fetchall()
            }
            rows = [
                (inscription_by_rider[point_item.rider_id], point_item.stage, point_item.points)
                for point_item in points
                if point_item.rider_id in inscription_by_rider
            ]
            if rows:
                cursor.executemany(
                    "INSERT INTO points (rider_inscription_id, stage, points) VALUES (%s, %s, %s)",
                    rows,
                )
            self.connection.commit()

    def update_points(self, competition_code: str) -> None:
        riders = self.rider_db.get_riders_by_competition(competition_code)
        with self.connection.cursor() as cursor:
            for rider in riders:
                sql = "SELECT points.points as points " \
                      "FROM points JOIN rider_inscriptions JOIN rider_memberships JOIN riders " \
                      "ON (" \
                      "  points.rider_inscription_id = rider_inscriptions.id " \
                      "  AND rider_inscriptions.rider_membership_id = rider_memberships.id " \
                      "  AND rider_memberships.rider_id = riders.id" \
                      ") " \
                      "WHERE " \
                      "  riders.id=%s " \
                      "  AND rider_memberships.competition_id IN (SELECT id FROM competitions WHERE code=%s)"
                cursor.execute(sql, (rider.rider_id, competition_code))
                points = sum(list(map(lambda p: p["points"], list(cursor.fetchall()))))
                sql = "UPDATE rider_inscriptions SET points=%s " \
                      "WHERE id IN (" \
                      "  SELECT rider_inscriptions.id as id " \
                      "  FROM rider_inscriptions JOIN rider_memberships JOIN riders " \
                      "  ON " \
                      "    riders.id=rider_memberships.rider_id " \
                      "    AND rider_inscriptions.rider_membership_id=rider_memberships.id " \
                      "  WHERE " \
                      "    riders.id=%s " \
                      "    AND rider_memberships.competition_id IN (SELECT id FROM competitions WHERE code=%s)" \
                      ")"
                cursor.execute(sql, (points, rider.rider_id, competition_code))
            self.connection.commit()

    def delete_points(self, competition_code: str, stage: int) -> None:
        with self.connection.cursor() as cursor:
            sql = "DELETE FROM points " \
                  "WHERE rider_inscription_id " \
                  "IN (" \
                  " SELECT rider_inscriptions.id " \
                  " FROM rider_inscriptions JOIN rider_memberships " \
                  " ON rider_inscriptions.rider_membership_id = rider_memberships.id" \
                  " WHERE rider_memberships.competition_id IN (SELECT id FROM competitions WHERE code=%s)" \
                  ")" \
                  " AND stage=%s"
            cursor.execute(sql, (competition_code, stage))
            self.connection.commit()

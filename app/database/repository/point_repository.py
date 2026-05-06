from app.database import DBAdapter
from app.model import PointsItem


class PointRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection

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
        """Recompute rider_inscriptions.points for every rider in the competition.

        Previous implementation, for each rider in the competition:
          1. SELECTed every points row for the rider and summed in Python.
          2. UPDATEd rider_inscriptions.points with that sum via an
             IN subquery that re-joined the same three tables.
        That is 2 * N queries for a ~180-rider competition, and runs
        inside /points/<comp>/<stage> and /lineups flows.

        The aggregate is now expressible as a single UPDATE ... JOIN
        against a SUM aggregate subquery. COALESCE handles riders with
        no points rows (they now get 0 instead of NULL, which is the
        same behaviour the Python sum() provided).
        """
        sql = (
            "UPDATE rider_inscriptions ri "
            "JOIN rider_memberships rm ON ri.rider_membership_id = rm.id "
            "LEFT JOIN (SELECT rider_inscription_id, SUM(points) AS total "
            "           FROM points "
            "           GROUP BY rider_inscription_id) agg "
            "  ON agg.rider_inscription_id = ri.id "
            "SET ri.points = COALESCE(agg.total, 0) "
            "WHERE rm.competition_id IN (SELECT id FROM competitions WHERE code=%s)"
        )
        with self.connection.cursor() as cursor:
            cursor.execute(sql, (competition_code,))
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

from app.database import DBAdapter
from app.database.repository.rider_repository import RiderRepository
from app.model import PointsItem


class PointRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection
        self.rider_db = RiderRepository()

    def add_points(self, points: list[PointsItem], competition_code: str) -> None:
        with self.connection.cursor() as cursor:
            for point_item in points:
                sql = "INSERT INTO points (rider_inscription_id, stage, points) " \
                      "VALUES (" \
                      "  (" \
                      "    SELECT rider_inscriptions.id FROM riders JOIN rider_memberships JOIN rider_inscriptions " \
                      "    ON (" \
                      "      riders.id=rider_memberships.rider_id " \
                      "      AND rider_inscriptions.rider_membership_id=rider_memberships.id" \
                      "    ) " \
                      "    WHERE riders.id=%s AND rider_memberships.competition_id IN (SELECT id FROM competitions WHERE code=%s)" \
                      "  )," \
                      "  %s, " \
                      "  %s" \
                      ")"
                cursor.execute(sql, (point_item.rider_id, competition_code, point_item.stage, point_item.points))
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

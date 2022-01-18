from app.database_v2 import DBAdapter
from app.model import PointsItem


class PointRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection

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
                      "  )" \
                      "  %s, " \
                      "  %s" \
                      ")"
                cursor.execute(sql, (point_item.rider_id, point_item.stage, competition_code, point_item.points))
            self.connection.commit()

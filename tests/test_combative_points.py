"""The points of the most combative riders, on a real database in memory: what the queries do is what matters."""
import sqlite3
from contextlib import closing

import pytest

from app.database.repository import point_repository
from app.database.repository.point_repository import PointRepository
from app.model import PointsItem

TABLES = """
CREATE TABLE competitions (id INTEGER PRIMARY KEY, code TEXT);
CREATE TABLE riders (id INTEGER PRIMARY KEY);
CREATE TABLE rider_memberships (id INTEGER PRIMARY KEY, rider_id INT, competition_id INT);
CREATE TABLE rider_inscriptions (id INTEGER PRIMARY KEY, rider_membership_id INT, points INT);
CREATE TABLE points (id INTEGER PRIMARY KEY, rider_inscription_id INT, stage INT, points INT, combative BOOLEAN);
INSERT INTO competitions VALUES (1, 'tour'), (2, 'giro');
INSERT INTO riders VALUES (10), (20);
INSERT INTO rider_memberships VALUES (1, 10, 1), (2, 20, 1), (3, 10, 2), (4, 20, 2);
INSERT INTO rider_inscriptions VALUES (100, 1, 0), (200, 2, 0), (300, 3, 0), (400, 4, 0);
"""


class Cursor(object):
    """PyMySQL's way of asking, on top of SQLite's."""
    def __init__(self, connection):
        self.cursor = connection.cursor()
        self.fetchall = self.cursor.fetchall

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.cursor.close()

    def execute(self, sql, params=()):
        self.cursor.execute(sql.replace("%s", "?"), params)

    def executemany(self, sql, rows):
        self.cursor.executemany(sql.replace("%s", "?"), rows)


@pytest.fixture
def repository(mocker):
    with closing(sqlite3.connect(":memory:")) as database:
        database.row_factory = sqlite3.Row
        database.executescript(TABLES)
        connection = mocker.patch.object(point_repository, "DBAdapter").return_value.connection
        connection.cursor.side_effect = lambda: Cursor(database)
        repository = PointRepository()
        for code in ("tour", "giro"):
            repository.add_points([
                PointsItem(10, 1, 125), PointsItem(20, 1, 100), PointsItem(20, 1, 25, combative=True),
                PointsItem(10, 2, 125), PointsItem(10, 0, 500)], code)
        repository.saved = lambda: [tuple(row) for row in database.execute(
            "SELECT rider_inscription_id, stage, points FROM points ORDER BY 1, 2, 3 DESC")]
        yield repository


GIRO = [(300, 0, 500), (300, 1, 125), (300, 2, 125), (400, 1, 100), (400, 1, 25)]


@pytest.mark.parametrize("combative, left", [
    (None, []),  # all the points of the stage
    (True, [(100, 1, 125), (200, 1, 100)]),
    (False, [(200, 1, 25)])])
def test_the_points_of_the_stage_and_of_its_most_combative_rider_are_deleted_apart(repository, combative, left):
    repository.delete_points("tour", 1, combative=combative)

    assert repository.saved() == sorted([(100, 0, 500), (100, 2, 125), *left]) + GIRO


def test_each_stage_with_points_has_a_most_combative_rider_or_is_waiting_for_one(repository):
    # The final classifications (stage 0) have none.
    assert repository.get_combative_riders("tour") == {1: 20, 2: None}

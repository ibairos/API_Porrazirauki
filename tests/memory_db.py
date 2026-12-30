"""A real database in memory, for the repositories where what the queries do is what matters."""
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime


class Cursor(object):
    """PyMySQL's way of asking, on top of SQLite's."""
    def __init__(self, connection):
        self.cursor = connection.cursor()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.cursor.close()

    def execute(self, sql, params=()):
        self.cursor.execute(sql.replace("%s", "?"),
                            [str(param) if isinstance(param, datetime) else param for param in params])

    def executemany(self, sql, rows):
        self.cursor.executemany(sql.replace("%s", "?"), rows)

    def fetchall(self):
        return [dict(row) for row in self.cursor.fetchall()]

    def fetchone(self):
        return next(iter(self.fetchall()), None)


@contextmanager
def memory_db(mocker, module, tables):
    """What ``module``'s repository reads and writes, with the given SQL already run."""
    with closing(sqlite3.connect(":memory:")) as database:
        database.row_factory = sqlite3.Row
        database.executescript(tables)
        connection = mocker.patch.object(module, "DBAdapter").return_value.connection
        connection.cursor.side_effect = lambda: Cursor(database)
        yield database

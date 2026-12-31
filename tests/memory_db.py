"""A real database in memory, for the repositories where what the queries do is what matters."""
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime

from app.database import db_adapter


class Cursor(object):
    """PyMySQL's way of asking, on top of SQLite's."""
    def __init__(self, connection):
        self.cursor = connection.cursor()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.cursor.close()

    def execute(self, sql, params=()):
        # SQLite has nobody else to lock a row for.
        self.cursor.execute(sql.replace("%s", "?").replace("FOR UPDATE", "/* FOR UPDATE */"),
                            [str(param) if isinstance(param, datetime) else param for param in params])

    @property
    def lastrowid(self):
        return self.cursor.lastrowid

    def executemany(self, sql, rows):
        self.cursor.executemany(sql.replace("%s", "?"), rows)

    def fetchall(self):
        return [dict(row) for row in self.cursor.fetchall()]

    def fetchone(self):
        return next(iter(self.fetchall()), None)


class Connection(object):
    """A connection of the pool. SQLite begins a transaction by itself with the first change."""
    def __init__(self, database):
        self.cursor = lambda: Cursor(database)
        self.commit = database.commit
        self.rollback = database.rollback

    def begin(self):
        pass

    def close(self):
        # Whatever wasn't committed is lost, as in the pool.
        self.rollback()


@contextmanager
def _database(tables):
    with closing(sqlite3.connect(":memory:")) as database:
        database.row_factory = sqlite3.Row
        database.executescript(tables)
        yield database


@contextmanager
def request_db(mocker, tables):
    """What every repository reads and writes during a request, transactions included."""
    with _database(tables) as database:
        mocker.patch.object(db_adapter, "_get_pool").return_value.connection = lambda: Connection(database)
        yield database


@contextmanager
def memory_db(mocker, module, tables):
    """What ``module``'s repository reads and writes, with the given SQL already run."""
    with _database(tables) as database:
        connection = mocker.patch.object(module, "DBAdapter").return_value.connection
        connection.cursor.side_effect = lambda: Cursor(database)
        yield database

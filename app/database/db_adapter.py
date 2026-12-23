"""Database connection layer.

Historical behavior: every ``DBAdapter()`` instance opened a fresh PyMySQL
connection on construction and never closed it. Each repository instantiated
its own ``DBAdapter``, so a single HTTP request could open 5–10 connections
that then leaked for the life of the gunicorn worker. MySQL's
``max_connections`` ceiling was reached trivially under load, and stale
connections would eventually raise ``OperationalError: MySQL server has gone
away``.

New behavior: a module-level ``PooledDB`` pool creates connections on demand
and returns them to the pool on ``close()``. ``DBAdapter.connection``
returns a **per-request** connection stored on Flask's ``g`` object, so
every repository instantiated during one HTTP request shares the same
connection (important for transactions) and the connection is returned to
the pool at the end of the request.

Outside of a Flask request context (e.g., from a management script or unit
test) the adapter falls back to a plain single-use PyMySQL connection, just
like the original implementation.

Repositories that participate in multi-statement units of work call
``commit(self.connection)`` instead of ``connection.commit()`` so a caller
can wrap them in :func:`transaction` and get all-or-nothing semantics.
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Optional

import pymysql
from dbutils.pooled_db import PooledDB
from flask import g, has_app_context


_POOL: Optional[PooledDB] = None


def _connection_kwargs() -> dict:
    return dict(
        host=os.environ.get('DB_HOST'),
        user=os.environ.get('DB_USER'),
        password=os.environ.get('DB_PWD'),
        db=os.environ.get('DB_NAME'),
        charset=os.environ.get('DB_CHARSET'),
        cursorclass=pymysql.cursors.DictCursor,
    )


def _get_pool() -> PooledDB:
    """Return the process-wide PyMySQL connection pool, creating it on first use."""
    global _POOL
    if _POOL is None:
        _POOL = PooledDB(
            creator=pymysql,
            # mincached/maxcached: warm idle connections kept around.
            mincached=1,
            maxcached=5,
            # maxconnections: hard ceiling for concurrent checkouts across this worker.
            # Leave headroom below MySQL's server-side max_connections.
            maxconnections=20,
            # blocking=True -> callers wait for a connection rather than receiving an error.
            blocking=True,
            # ping=1: check liveness when borrowing from the pool; reconnect if dead.
            ping=1,
            **_connection_kwargs(),
        )
    return _POOL


def _open_request_connection():
    """Get a connection from the pool, tying its lifetime to the current Flask request."""
    if 'db_connection' not in g:
        g.db_connection = _get_pool().connection()
    return g.db_connection


def _close_request_connection(exc=None):
    """Return the request-scoped connection to the pool on teardown.

    If the request ended with an unhandled exception we roll back first
    so any uncommitted writes from earlier repositories don't leak onto
    the next borrower of this pooled connection. Both the rollback and
    the close are best-effort: a broken connection shouldn't prevent
    request teardown from completing.
    """
    connection = g.pop('db_connection', None)
    if connection is None:
        return
    try:
        if exc is not None:
            try:
                connection.rollback()
            except Exception:  # noqa: BLE001 - best-effort cleanup
                pass
    finally:
        try:
            connection.close()
        except Exception:  # noqa: BLE001 - best-effort cleanup
            pass


def register_teardown(app) -> None:
    """Register the teardown hook that releases per-request connections.

    Called once from ``app/__init__.py`` after the Flask ``app`` is built.
    """
    app.teardown_request(_close_request_connection)
    app.teardown_appcontext(_close_request_connection)


class DBAdapter(object):
    """Thin facade exposing ``connection`` regardless of request context.

    Repositories call ``DBAdapter().connection`` (preserving the pre-pool
    API); if we're inside a Flask request, they all share a single pooled
    connection for that request. Otherwise a fresh unpooled connection is
    opened — but the caller is responsible for closing it.
    """

    @property
    def connection(self):
        if has_app_context():
            return _open_request_connection()
        return self._unpooled_connection()

    @staticmethod
    def _unpooled_connection():
        """Fallback for scripts/tests with no Flask context."""
        return pymysql.connect(**_connection_kwargs())

    # ---- Legacy helpers kept for backwards compatibility ----
    @staticmethod
    def get_db_connection():
        """Return a fresh unpooled PyMySQL connection.

        Predates the pool; still used by any management script that built its
        own lifecycle around it. New code should use ``DBAdapter().connection``.
        """
        return DBAdapter._unpooled_connection()


def in_transaction() -> bool:
    """True when an enclosing :func:`transaction` block owns the commit."""
    return has_app_context() and g.get('db_transaction_depth', 0) > 0


def commit(connection) -> None:
    """Commit unless an enclosing :func:`transaction` block owns the commit."""
    if in_transaction():
        return
    connection.commit()


@contextmanager
def transaction():
    """Group every repository write in the block into one atomic unit.

    Participating repositories call ``commit(self.connection)`` after each
    statement; inside this block those calls no-op and the single commit
    happens here on clean exit. Any exception rolls the whole block back.
    Blocks nest: only the outermost one commits.

    Every repository method called inside a block **must** commit through
    ``commit()`` rather than ``connection.commit()``, otherwise it commits
    the partial transaction and defeats the rollback.

    Atomicity relies on the request-scoped pooled connection that all
    repositories share, so this is only meaningful inside a Flask request.
    Outside one (management scripts, tests) every repository opens its own
    connection, so the block degrades to the historical per-statement
    commits.
    """
    if not has_app_context():
        yield None
        return
    connection = DBAdapter().connection
    if not in_transaction():
        # Tells the pool a unit of work is open. Otherwise it answers a failed
        # statement by retrying it on a new connection, which is outside this
        # unit: earlier statements are lost, later ones get committed, and the
        # retry can hang on locks this very request holds.
        connection.begin()
    g.db_transaction_depth = g.get('db_transaction_depth', 0) + 1
    try:
        yield connection
    except Exception:
        # Reset rather than decrement: the whole block is being unwound, and
        # any enclosing block will roll back again (a harmless no-op).
        g.db_transaction_depth = 0
        connection.rollback()
        raise
    g.db_transaction_depth -= 1
    if g.db_transaction_depth == 0:
        try:
            connection.commit()
        except Exception:
            connection.rollback()
            raise

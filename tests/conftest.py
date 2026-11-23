"""Shared test setup.

The suite runs with no database, network or Firebase. ``app/__init__.py``
needs a SECRET_KEY unless FLASK_ENV is a dev value, so set that before any
``app`` import. The autouse guard below turns any accidental database or
network access into a loud failure instead of a hang or a silent pass.
"""
import os
import socket

os.environ.setdefault("FLASK_ENV", "testing")

import pymysql  # noqa: E402
import pytest  # noqa: E402

from app.model import Competition, PCSRaceResult  # noqa: E402


@pytest.fixture(autouse=True)
def no_db_or_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("Tests must not open a database or network connection")

    monkeypatch.setattr(pymysql, "connect", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)


@pytest.fixture
def competition():
    return Competition("Tour de France", 2026, "STARTED", "tour_de_france_2026", 21, "TDF", "")


@pytest.fixture
def results():
    """Build a classification from positions: results(1, 2, 3)."""
    def build(*positions):
        return [PCSRaceResult("Rider {}".format(i), "rider/{}".format(i), p) for i, p in enumerate(positions)]
    return build

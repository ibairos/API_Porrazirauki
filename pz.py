"""WSGI entry point for gunicorn (`gunicorn pz:app`).

The actual `.env` loading and Flask/Firebase initialization happens inside
`app/__init__.py`. This module just re-exports the `app` object.
"""
from app import app  # noqa: F401  (re-exported for the WSGI server)

"""WSGI entry point for gunicorn (`gunicorn pz:app`).

The `.env` loading and Flask setup happen inside `app/__init__.py`. Firebase
is initialized here, not on import, so importing `app` has no side effects.
"""
from app import app, init_firebase  # noqa: F401  (app is re-exported for the WSGI server)

init_firebase()

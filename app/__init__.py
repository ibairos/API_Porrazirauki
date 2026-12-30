import json
import os
import uuid

from dotenv import load_dotenv

# Load .env BEFORE importing Config so that SECRET_KEY / DB_* / CORS_ORIGINS
# env vars populated there are visible when Config is evaluated.
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(_REPO_ROOT, '.env'))

import firebase_admin
from firebase_admin import credentials
from flask import Flask, g, request
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from app.config import Config
from app.database.db_adapter import register_teardown as _register_db_teardown
from app.database.repository.exception import APIException

app = Flask(__name__)
app.config.from_object(Config)
_register_db_teardown(app)


@app.errorhandler(APIException)
def _handle_api_exception(e: APIException):
    """Render every domain-raised APIException as its JSON payload.

    Replaces the per-endpoint ``try/except ... return e.to_api_output()``
    chains. Any repository or helper can now ``raise`` a subclass of
    ``APIException`` and have it translated to the correct HTTP response
    without the endpoint being explicitly aware of every error type.
    """
    return e.to_api_output()


@app.errorhandler(HTTPException)
def _handle_http_exception(e: HTTPException):
    """Answer JSON instead of Flask's web page, also when the code breaks (500)."""
    response = e.get_response()  # keeps headers like Allow
    response.data = json.dumps({"message": e.name if e.code == 500 else e.description})
    response.content_type = "application/json"
    return response


# Parse CORS_ORIGINS: '*' keeps today's permissive behavior, while a
# comma-separated list restricts to exactly those origins. Whitespace is
# stripped; empty entries are discarded. A value that parses to an empty
# list (e.g. ',,,' or '   ,') is treated as an operator mistake and we
# refuse to start rather than silently disable CORS for every caller.
_cors_raw = app.config.get('CORS_ORIGINS') or '*'
# Browsers ask permission (an OPTIONS request) before each call that carries
# the session key. This lets them remember the answer: 2 hours is Chrome's cap.
_CORS_MAX_AGE = 7200
if _cors_raw.strip() == '*':
    CORS(app, max_age=_CORS_MAX_AGE)
else:
    _cors_origins = [o.strip() for o in _cors_raw.split(',') if o.strip()]
    if not _cors_origins:
        raise RuntimeError(
            "CORS_ORIGINS resolved to an empty list. Set '*' explicitly "
            "or provide at least one origin.")
    CORS(app, origins=_cors_origins, max_age=_CORS_MAX_AGE)

def init_firebase() -> None:
    """Initialize the default Firebase Admin app from the service-account file.

    Called by the WSGI entry point (``pz.py``) rather than at import time, so
    that importing any ``app.*`` module (tests, scripts) doesn't read
    credentials or start Firebase.
    Safe to call more than once.
    """
    try:
        firebase_admin.get_app()
        return
    except ValueError:
        pass
    firebase_cert = os.environ.get('FIREBASE_CERT') or os.path.join(_REPO_ROOT, 'auth.json')
    firebase_admin.initialize_app(credentials.Certificate(firebase_cert))


def generate_request_id() -> str:
    return str(uuid.uuid4())


@app.before_request
def set_request_id() -> None:
    """Populate g.request_id from the incoming X-Request-ID header or a fresh UUID.

    Runs inside the request context, so g is valid for the entire request
    lifetime (unlike the previous WSGI middleware which set it inside a
    short-lived app_context that was torn down before the request began).
    gunicorn writes its access log after that, when g is gone, so it takes the
    id from the WSGI environ (``access_log_format`` in ``gunicorn.conf.py``).
    """
    g.request_id = request.headers.get('X-Request-ID') or generate_request_id()
    request.environ['request_id'] = g.request_id


from app import endpoints  # noqa: E402  (must come after app/config init)

import uuid
import firebase_admin
from firebase_admin import credentials
from flask import Flask, g, request
from flask_cors import CORS

from app.config import Config

app = Flask(__name__)
CORS(app)
app.config.from_object(Config)
cred = credentials.Certificate('auth.json')
firebase_admin.initialize_app(cred)


def generate_request_id() -> str:
    return str(uuid.uuid4())


@app.before_request
def set_request_id() -> None:
    """Populate g.request_id from the incoming X-Request-ID header or a fresh UUID.

    Runs inside the request context, so g is valid for the entire request
    lifetime (unlike the previous WSGI middleware which set it inside a
    short-lived app_context that was torn down before the request began).
    """
    g.request_id = request.headers.get('X-Request-ID') or generate_request_id()


from app import endpoints  # noqa: E402  (must come after app/config init)

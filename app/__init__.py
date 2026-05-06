import uuid
import firebase_admin
from firebase_admin import credentials
from flask import Flask, g, request
from flask_cors import CORS

from app.config import Config
from app.utils.wsgi_middleware import RequestIDMiddleware

app = Flask(__name__)
CORS(app)
app.config.from_object(Config)
cred = credentials.Certificate('auth.json')
firebase_admin.initialize_app(cred)

def generate_request_id():
    return str(uuid.uuid4())

@app.before_request
def set_request_id():
    # Store the request ID in Flask's g object
    g.request_id = request.headers.get('X-Request-ID') or generate_request_id()

app.wsgi_app = RequestIDMiddleware(app.wsgi_app, app)

from app import endpoints

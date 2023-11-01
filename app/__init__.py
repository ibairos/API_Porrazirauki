import firebase_admin
from firebase_admin import credentials
from flask import Flask
from flask_cors import CORS

from app.config import Config

app = Flask(__name__)
CORS(app)
app.config.from_object(Config)
cred = credentials.Certificate('auth.json')
firebase_admin.initialize_app(cred)

from app import endpoints

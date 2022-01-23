from flask import Flask

from app.config import Config

app_instance = Flask(__name__)
app_instance.config.from_object(Config)

from app import endpoints_v2

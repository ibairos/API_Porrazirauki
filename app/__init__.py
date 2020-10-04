import os

from dotenv import load_dotenv
from flask import Flask

from config.config import Config

project_folder = os.path.expanduser(Config.HOME_FOLDER)
load_dotenv(os.path.join(project_folder, '.env'))

app_instance = Flask(__name__)
app_instance.config.from_object(Config)

from app import api

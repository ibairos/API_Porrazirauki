import os

from flask import send_from_directory
from flask_restful import Resource
from app import app


class Favicon(Resource):

    @staticmethod
    def get():
        # static/ is next to app/, not inside it.
        return send_from_directory(os.path.join(os.path.dirname(app.root_path), 'static'), 'favicon.ico',
                                   mimetype='image/vnd.microsoft.icon')

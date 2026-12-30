import os

from flask import send_from_directory
from flask.views import MethodView
from app import app


class Favicon(MethodView):

    @staticmethod
    def get():
        # static/ is next to app/, not inside it.
        return send_from_directory(os.path.join(os.path.dirname(app.root_path), 'static'), 'favicon.ico',
                                   mimetype='image/vnd.microsoft.icon')

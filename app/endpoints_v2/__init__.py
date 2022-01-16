from flask_restful import Api

from app import app_instance
from app.endpoints_v2.competitions import Competitions
from app.endpoints_v2.leagues import Leagues, Memberships

api = Api(app_instance)

api.add_resource(Competitions, "/competitions")
api.add_resource(Leagues, "/leagues")
api.add_resource(Memberships, "/memberships")

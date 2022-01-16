from flask_restful import Api

from app import app_instance
from app.endpoints_v2.competitions import Competitions

api = Api(app_instance)

api.add_resource(Competitions, "/competitions")

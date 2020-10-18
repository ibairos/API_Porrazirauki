from flask_restful import Api

from app import app_instance
from app.endpoints.auth import *
from app.endpoints.competitions import *
from app.endpoints.leagues import *
from app.endpoints.lineups import *
from app.endpoints.points import *
from app.endpoints.questions import *
from app.endpoints.riders import *
from app.endpoints.standings import *
from app.endpoints.stats import *

api = Api(app_instance)

# Auth endpoints
api.add_resource(Token, "/auth/token")
api.add_resource(Register, "/auth/register")
api.add_resource(Login, "/auth/login")
api.add_resource(LogOut, "/auth/logout")

# General endpoints
api.add_resource(Competitions, "/competitions")
api.add_resource(Memberships, "/memberships")
api.add_resource(Leagues, "/leagues")
api.add_resource(Lineups, "/lineups/<string:league>/<string:competition>",
                 "/lineups/<string:league>/<string:competition>/<string:stage>")
api.add_resource(Riders, "/riders/<string:competition>", "/riders/<string:league>/<string:competition>")
api.add_resource(Questions, "/questions/<string:competition>", "/questions/<string:competition>/<string:league>")
api.add_resource(Answers, "/answers/<string:league>/<string:competition>")
api.add_resource(Standings, "/standings/<string:league>/<string:competition>")
api.add_resource(Points, "/points/<string:competition>/<int:stage>")
api.add_resource(Update, "/update/<string:competition>")
api.add_resource(Default, "/default")
api.add_resource(Stats, "/stats/<string:competition>")
api.add_resource(Ideal, "/ideal/<string:competition>")

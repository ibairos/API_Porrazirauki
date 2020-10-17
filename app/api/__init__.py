from flask_restful import Api

from app import app_instance
from app.api import endpoints
from app.api.stats import Ideal

api = Api(app_instance)

# Auth endpoints
api.add_resource(endpoints.Token, "/auth/token")
api.add_resource(endpoints.Register, "/auth/register")
api.add_resource(endpoints.Login, "/auth/login")
api.add_resource(endpoints.LogOut, "/auth/logout")

api.add_resource(endpoints.Competitions, "/competitions")
api.add_resource(endpoints.Memberships, "/memberships")
api.add_resource(endpoints.Leagues, "/leagues")
api.add_resource(endpoints.Lineups, "/lineups/<string:league>/<string:competition>",
                 "/lineups/<string:league>/<string:competition>/<string:stage>")
api.add_resource(endpoints.Riders, "/riders/<string:competition>", "/riders/<string:league>/<string:competition>")
api.add_resource(endpoints.Questions, "/questions/<string:competition>",
                 "/questions/<string:competition>/<string:league>")
api.add_resource(endpoints.Answers, "/answers/<string:league>/<string:competition>")
api.add_resource(endpoints.Standings, "/standings/<string:league>/<string:competition>")
api.add_resource(endpoints.Points, "/points/<string:competition>/<int:stage>")
api.add_resource(endpoints.Update, "/update/<string:competition>")
api.add_resource(endpoints.Default, "/default")
api.add_resource(endpoints.Stats, "/stats/<string:competition>")
api.add_resource(Ideal, "/ideal/<string:competition>")

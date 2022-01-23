from flask_restful import Api

from app import app_instance
from app.endpoints_v2.answers import Answers
from app.endpoints_v2.auth import SignIn, SignUp
from app.endpoints_v2.competitions import Competitions
from app.endpoints_v2.leagues import Leagues, Memberships
from app.endpoints_v2.lineups import Lineups
from app.endpoints_v2.points import Points
from app.endpoints_v2.questions import Questions
from app.endpoints_v2.riders import Riders
from app.endpoints_v2.standings import Standings
from app.endpoints_v2.stats import Stats

api = Api(app_instance)

api.add_resource(Competitions, "/competitions")
api.add_resource(Leagues, "/leagues")
api.add_resource(Memberships, "/memberships")
api.add_resource(Riders, "/riders/<string:competition_code>/<int:league_id>", "/riders/<string:competition_code>")
api.add_resource(Lineups, "/lineups/<string:competition_code>/<int:league_id>",
                 "/lineups/<string:competition_code>/<int:league_id>/<int:stage>")
api.add_resource(Points, "/points/<string:competition_code>/<int:stage>", "/points/<string:competition_code>")
api.add_resource(Questions, "/questions/<string:competition_code>",
                 "/questions/<string:competition_code>/<int:league_id>")
api.add_resource(Answers, "/answers/<string:competition_code>", "/answers/<string:competition_code>/<int:league_id>")
api.add_resource(Standings, "/standings/<string:competition_code>/<int:league_id>")
api.add_resource(Stats, "/standings/<string:competition_code>")
api.add_resource(SignIn, "/auth/signin")
api.add_resource(SignUp, "/auth/signup")

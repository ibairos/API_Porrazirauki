from flask_restful import Api

from app import app
from app.database.repository.exception import APIException
from app.endpoints.answers import Answers
from app.endpoints.auth import SignIn, SignUp, SignOut, Users
from app.endpoints.common import Favicon
from app.endpoints.competitions import Competitions
from app.endpoints.leagues import Leagues, Memberships
from app.endpoints.lineups import Lineups
from app.endpoints.notifications import Notifications
from app.endpoints.palmares import Palmares
from app.endpoints.penalties.penalties import Penalties
from app.endpoints.points import Points
from app.endpoints.questions import Questions
from app.endpoints.rider_synonyms import RiderSynonyms
from app.endpoints.riders import RiderEntities, Riders, RidersCountry
from app.endpoints.standings import Standings, StandingsByStage
from app.endpoints.stats import Stats
from app.endpoints.team_synonyms import TeamSynonyms


class PorraApi(Api):
    def handle_error(self, e):
        """Leave APIExceptions to the errorhandler in ``app/__init__.py``.

        Flask-RESTful handles errors before Flask does and answers 500 to any
        exception it doesn't know. It only steps aside in debug mode, so
        without this the intended 4xx responses show up in development and
        turn into 500s in production.
        """
        if isinstance(e, APIException):
            raise e
        return super().handle_error(e)


api = PorraApi(app)

api.add_resource(Competitions, "/competitions")
api.add_resource(Leagues, "/leagues")
api.add_resource(Memberships, "/memberships")
api.add_resource(Riders, "/riders", "/riders/<string:competition_code>/<int:league_id>",
                 "/riders/<string:competition_code>")
api.add_resource(RidersCountry, "/riders_country")
# Not "/riders/all": the "/riders/<string:competition_code>" rule above would
# match "all" as a competition code.
api.add_resource(RiderEntities, "/rider_entities")
api.add_resource(Lineups, "/lineups/<string:competition_code>/<int:league_id>",
                 "/lineups/<string:competition_code>/<int:league_id>/<int:stage>")
api.add_resource(Points, "/points/<string:competition_code>", "/points/<string:competition_code>/<int:stage>")
api.add_resource(Questions, "/questions/<string:competition_code>",
                 "/questions/<string:competition_code>/<int:league_id>")
api.add_resource(Answers, "/answers/<string:competition_code>", "/answers/<string:competition_code>/<int:league_id>")
api.add_resource(Standings, "/standings/<string:competition_code>/<int:league_id>")
api.add_resource(StandingsByStage, "/standings/<string:competition_code>/<int:league_id>/stages")
api.add_resource(Stats, "/stats/<string:competition_code>")
api.add_resource(SignIn, "/auth/sign_in")
api.add_resource(SignUp, "/auth/sign_up")
api.add_resource(SignOut, "/auth/sign_out")
api.add_resource(Favicon, "/favicon.ico")
api.add_resource(RiderSynonyms, "/rider_synonyms")
api.add_resource(TeamSynonyms, "/team_synonyms", "/team_synonyms/<string:competition_code>")
api.add_resource(Users, "/users/<int:league_id>")
api.add_resource(Notifications, "/notifications/<int:league_id>")
api.add_resource(Palmares, "/palmares/<int:league_id>")
api.add_resource(Penalties, "/penalties/<string:competition_code>/<int:league_id>", "/penalties/<string:competition_code>/<int:league_id>/<string:uid>")

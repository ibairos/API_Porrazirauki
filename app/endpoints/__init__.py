from app import app
from app.endpoints.answers import Answers
from app.endpoints.auth import SignIn, SignUp, SignOut, Users
from app.endpoints.common import Favicon
from app.endpoints.competitions import Competitions
from app.endpoints.leagues import Leagues, Memberships
from app.endpoints.lineups import Lineups
from app.endpoints.notifications import Notifications
from app.endpoints.palmares import Palmares
from app.endpoints.penalties.penalties import Penalties
from app.endpoints.points import Combative, Points
from app.endpoints.questions import CopyQuestions, EditQuestion, Questions
from app.endpoints.rider_synonyms import RiderSynonyms
from app.endpoints.riders import RiderEntities, Riders, RidersCountry, RidersPreview
from app.endpoints.rules import Rules
from app.endpoints.standings import Standings, StandingsByStage
from app.endpoints.stats import Stats
from app.endpoints.team_synonyms import TeamSynonyms


def add_endpoint(view, *rules):
    """Lead every rule to the same class, which has a function per HTTP method."""
    view_func = view.as_view(view.__name__.lower())
    for rule in rules:
        app.add_url_rule(rule, view_func=view_func)


add_endpoint(Competitions, "/competitions")
add_endpoint(Leagues, "/leagues")
add_endpoint(Memberships, "/memberships")
add_endpoint(Riders, "/riders", "/riders/<string:competition_code>/<int:league_id>",
             "/riders/<string:competition_code>")
add_endpoint(RidersPreview, "/riders/<string:competition_code>/preview")
add_endpoint(RidersCountry, "/riders_country")
# Not "/riders/all": the "/riders/<string:competition_code>" rule above would
# match "all" as a competition code.
add_endpoint(RiderEntities, "/rider_entities")
add_endpoint(Lineups, "/lineups/<string:competition_code>/<int:league_id>",
             "/lineups/<string:competition_code>/<int:league_id>/<int:stage>")
add_endpoint(Points, "/points/<string:competition_code>", "/points/<string:competition_code>/<int:stage>")
add_endpoint(Combative, "/combative/<string:competition_code>", "/combative/<string:competition_code>/<int:stage>")
add_endpoint(Questions, "/questions/<string:competition_code>",
             "/questions/<string:competition_code>/<int:league_id>")
add_endpoint(EditQuestion, "/questions/<string:competition_code>/question/<int:question_id>")
add_endpoint(CopyQuestions, "/questions/<string:competition_code>/copy")
add_endpoint(Answers, "/answers/<string:competition_code>", "/answers/<string:competition_code>/<int:league_id>")
add_endpoint(Rules, "/rules")
add_endpoint(Standings, "/standings/<string:competition_code>/<int:league_id>")
add_endpoint(StandingsByStage, "/standings/<string:competition_code>/<int:league_id>/stages")
add_endpoint(Stats, "/stats/<string:competition_code>")
add_endpoint(SignIn, "/auth/sign_in")
add_endpoint(SignUp, "/auth/sign_up")
add_endpoint(SignOut, "/auth/sign_out")
add_endpoint(Favicon, "/favicon.ico")
add_endpoint(RiderSynonyms, "/rider_synonyms")
add_endpoint(TeamSynonyms, "/team_synonyms", "/team_synonyms/<string:competition_code>")
add_endpoint(Users, "/users/<int:league_id>")
add_endpoint(Notifications, "/notifications/<int:league_id>")
add_endpoint(Palmares, "/palmares/<int:league_id>")
add_endpoint(Penalties, "/penalties/<string:competition_code>/<int:league_id>",
             "/penalties/<string:competition_code>/<int:league_id>/<string:uid>")

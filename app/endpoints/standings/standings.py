import json
from flask import request
from flask.views import MethodView
from app.database.repository.standings_repository import StandingsRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.helper.jerseys import get_day_winner, get_jerseys


class Standings(MethodView):
    def __init__(self):
        self.db = StandingsRepository()
        self.utils = EndpointUtils()

    def get(self, competition_code: str, league_id: int):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        competition = self.utils.comp_db.get_competition(competition_code)
        self.utils.assert_user_in_league(uid, league_id)
        standings = self.db.get_standings(competition_code, league_id)
        # What the last stage changed is news only while the race is on.
        previous = self.db.get_previous_positions(competition, league_id, standings) \
            if competition.state == "STARTED" else {}

        return self.utils.success_response(json.dumps([
            {**item.get_external_model(),
             "mine": item.uid == uid,
             "previousPosition": previous.get(item.user_membership_id)} for item in standings]))


class StandingsByStage(MethodView):
    def __init__(self):
        self.db = StandingsRepository()
        self.utils = EndpointUtils()

    def get(self, competition_code: str, league_id: int):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        competition = self.utils.comp_db.get_competition(competition_code)
        self.utils.assert_user_in_league(uid, league_id)
        standings = self.db.get_stage_standings(competition, league_id)
        jerseys = competition.rules.jerseys

        return self.utils.success_response(json.dumps({
            "stages": standings.stages,
            "players": [
                {**player.get_external_model(), "mine": player.uid == uid} for player in standings.players],
            "jerseys": get_jerseys(standings, competition.mountain_stages) if jerseys else None,
            "dayWinner": get_day_winner(standings) if jerseys else None}))

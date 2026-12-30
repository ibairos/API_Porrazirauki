import json
from flask import request
from flask.views import MethodView
from app.database.repository.stats_repository import StatsRepository
from app.endpoints.endpoint_utils import EndpointUtils


class Stats(MethodView):
    def __init__(self):
        self.db = StatsRepository()
        self.utils = EndpointUtils()

    def get(self, competition_code: str):
        self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_competition_exists(competition_code)
        standings = self.db.get_stats(competition_code)
        return self.utils.success_response(json.dumps(list(map(lambda s: s.get_external_model(), standings))))

import json

from flask import request
from flask.views import MethodView

from app.common.rules import RULES
from app.database.repository.palmares_repository import PalmaresRepository
from app.endpoints.endpoint_utils import EndpointUtils


class Palmares(MethodView):
    def __init__(self):
        self.db = PalmaresRepository()
        self.utils = EndpointUtils()

    def get(self, league_id: int):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_user_in_league(uid, league_id)
        kind = request.args.get("kind")  # all of them without it
        if kind is not None and kind not in RULES:
            return self.utils.bad_request()
        palmares = self.db.get_palmares(league_id, kind)

        return self.utils.success_response(json.dumps(list(map(lambda s: s.get_external_model(), palmares))))

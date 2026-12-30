import json

from flask import request
from flask.views import MethodView

from app.database.repository.auth_repository import AuthRepository
from app.endpoints.endpoint_utils import EndpointUtils


class Users(MethodView):
    def __init__(self):
        self.db = AuthRepository()
        self.utils = EndpointUtils()

    def get(self, league_id: int):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        users = self.db.get_users(league_id)

        external_users = list(map(lambda c: c.get_external_model(), users))
        return self.utils.success_response(json.dumps(external_users))

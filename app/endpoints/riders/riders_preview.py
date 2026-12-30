import json

from flask import request
from flask.views import MethodView

from app.database.repository.rider_repository import RiderRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.endpoints.riders.rider_list import get_rider_list


class RidersPreview(MethodView):
    """What PUT /riders/<code> would do with the same body: who comes in, who goes, and the names nobody knows."""

    def __init__(self):
        self.db = RiderRepository()
        self.utils = EndpointUtils()

    def post(self, competition_code: str):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        self.utils.assert_competition_not_started(competition_code)
        if not request.is_json:
            return self.utils.bad_request()

        preview = self.db.preview_riders(competition_code, get_rider_list(request.json))
        return self.utils.success_response(json.dumps(preview.get_external_model()))

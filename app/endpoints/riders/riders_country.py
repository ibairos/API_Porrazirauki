from flask import request
from flask.views import MethodView

from app.database.repository.rider_repository import RiderRepository
from app.utils.logger import Logger
from app.endpoints.endpoint_utils import EndpointUtils
from app.model import Rider


class RidersCountry(MethodView):
    def __init__(self):
        self.db = RiderRepository()
        self.utils = EndpointUtils()
        self.logger = Logger(__name__)

    def post(self):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        riders = list(map(lambda c: Rider.from_external_model(c), request.json['riders']))

        self.db.change_riders_country(riders)

        return self.utils.success_response()

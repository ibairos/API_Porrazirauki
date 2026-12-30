import json
from flask import request
from flask.views import MethodView
from app.database.repository.rider_repository import RiderRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.model import Rider
from app.database.repository.rider_name_repository import RiderNameRepository
from app.model import RiderSynonym
from app.utils.logger import Logger


class RiderSynonyms(MethodView):
    def __init__(self):
        self.riders_db = RiderRepository()
        self.names_db = RiderNameRepository()
        self.utils = EndpointUtils()
        self.logger = Logger(__name__)

    def post(self):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        riders = list(map(lambda c: Rider.from_external_model(c), request.json['riders']))

        rider_synonyms = self.riders_db.get_missing_synonyms(riders)
        return self.utils.success_response(json.dumps(
            [rider_synonym.get_external_model() for rider_synonym in rider_synonyms]
        ))

    def put(self):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        synonyms = list(map(lambda c: RiderSynonym.from_external_model(c), request.json['synonyms']))

        self.names_db.add_rider_synonyms(synonyms)

        return self.utils.success_response()

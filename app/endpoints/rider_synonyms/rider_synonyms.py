import json
from flask_restful import Resource, reqparse
from flask import request
from app.database.repository.exception import UserNotAdminException, UserForbiddenException
from app.database.repository.rider_repository import RiderRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.model import Rider
from app.database.repository.rider_name_repository import RiderNameRepository
from app.model import RiderSynonym
from app.utils.logger import Logger

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class RiderSynonyms(Resource):
    def __init__(self):
        self.riders_db = RiderRepository()
        self.names_db = RiderNameRepository()
        self.utils = EndpointUtils()
        self.logger = Logger(__name__)

    def post(self):
        args = parser.parse_args()
        try:
            uid = self.utils.assert_logged_in(args.get('x-auth-token'))
            self.utils.assert_admin(uid)
        except UserForbiddenException as e:
            return e.to_api_output()
        except UserNotAdminException as e:
            return e.to_api_output()
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        riders = list(map(lambda c: Rider.from_external_model(c), request.json['riders']))

        rider_synonyms = self.riders_db.get_missing_synonyms(riders)
        return self.utils.success_response(json.dumps(
            [rider_synonym.get_external_model() for rider_synonym in rider_synonyms]
        ))

    def put(self):
        args = parser.parse_args()
        try:
            uid = self.utils.assert_logged_in(args.get('x-auth-token'))
            self.utils.assert_admin(uid)
        except UserForbiddenException as e:
            return e.to_api_output()
        except UserNotAdminException as e:
            return e.to_api_output()
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        synonyms = list(map(lambda c: RiderSynonym.from_external_model(c), request.json['synonyms']))

        self.names_db.add_rider_synonyms(synonyms)

        return self.utils.success_response()

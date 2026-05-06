from flask import request
from flask_restful import Resource, reqparse

from app.database.repository.exception import UserNotAdminException, UserForbiddenException
from app.database.repository.rider_repository import RiderRepository
from app.utils.logger import Logger
from app.endpoints.endpoint_utils import EndpointUtils
from app.model import Rider

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class RidersCountry(Resource):
    def __init__(self):
        self.db = RiderRepository()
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

        self.db.change_riders_country(riders)

        return self.utils.success_response()

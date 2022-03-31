from flask import request
from flask_restful import Resource, reqparse

from app.database.repository.exception import UserNotAdminException
from app.database.repository.rider_repository import RiderRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.model import Rider

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class RidersCountry(Resource):
    def __init__(self):
        self.db = RiderRepository()
        self.utils = EndpointUtils()

    def post(self):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        try:
            self.utils.assert_admin(auth_token)
        except UserNotAdminException as e:
            return e.to_api_output()
        if not request.is_json:
            return self.utils.bad_request()
        print("Input: ", request.json)

        riders = list(map(lambda c: Rider.from_external_model(c), request.json['riders']))

        self.db.change_riders_country(riders)

        return self.utils.success_response()

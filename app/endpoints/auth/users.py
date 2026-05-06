import json

from flask_restful import Resource, reqparse

from app.database.repository.auth_repository import AuthRepository
from app.database.repository.exception import UserNotAdminException, UserForbiddenException
from app.endpoints.endpoint_utils import EndpointUtils

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Users(Resource):
    def __init__(self):
        self.db = AuthRepository()
        self.utils = EndpointUtils()

    def get(self, league_id: int):
        args = parser.parse_args()
        try:
            uid = self.utils.assert_logged_in(args.get('x-auth-token'))
            self.utils.assert_admin(uid)
        except UserForbiddenException as e:
            return e.to_api_output()
        except UserNotAdminException as e:
            return e.to_api_output()

        users = self.db.get_users(league_id)

        external_users = list(map(lambda c: c.get_external_model(), users))
        return self.utils.success_response(json.dumps(external_users))

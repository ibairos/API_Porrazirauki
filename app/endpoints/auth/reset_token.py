from flask_restful import Resource, reqparse

from app.database.repository.auth_repository import AuthRepository
from app.database.repository.exception import UserNotAdminException
from app.endpoints.endpoint_utils import EndpointUtils

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class ResetToken(Resource):
    def __init__(self):
        self.db = AuthRepository()
        self.utils = EndpointUtils()

    def get(self, uid: str):
        args = parser.parse_args()
        try:
            uid = self.utils.assert_logged_in(args.get('x-auth-token'))
            self.utils.assert_admin(uid)
        except UserNotAdminException as e:
            return e.to_api_output()

        self.db.set_token(uid, "")

        return self.utils.success_response()

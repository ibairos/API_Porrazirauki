import json

from flask_restful import Resource, reqparse

from app.database.repository.notification_repository import NotificationRepository
from app.endpoints.endpoint_utils import EndpointUtils

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Notifications(Resource):
    def __init__(self):
        self.utils = EndpointUtils()
        self.db = NotificationRepository()

    def get(self, league_id: int):
        args = parser.parse_args()
        uid = self.utils.assert_logged_in(args.get('x-auth-token'))
        self.utils.assert_user_in_league(uid, league_id)
        notifications = self.db.get_notifications(uid, league_id)
        external_notifications = list(map(lambda c: c.get_external_model(), notifications))
        return self.utils.success_response(json.dumps(external_notifications))

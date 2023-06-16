import json

from flask_restful import Resource, reqparse

from app.database.repository.exception import LeagueNotFoundException, UserNotInLeagueException
from app.database.repository.exception.auth_exceptions import UserNotLoggedInException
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
        auth_token = args.get('x-auth-token')
        try:
            self.utils.assert_logged_in(auth_token)
            self.utils.assert_user_in_league(auth_token, league_id)
        except UserNotLoggedInException as e:
            return e.to_api_output()
        except LeagueNotFoundException as e:
            return e.to_api_output()
        except UserNotInLeagueException as e:
            return e.to_api_output()

        notifications = self.db.get_notifications(auth_token, league_id)
        external_notifications = list(map(lambda c: c.get_external_model(), notifications))
        return self.utils.success_response(json.dumps(external_notifications))

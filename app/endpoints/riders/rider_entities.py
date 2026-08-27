import json

from flask_restful import Resource, reqparse

from app.database.repository.rider_repository import RiderRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.utils.logger import Logger

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class RiderEntities(Resource):
    """Admin listing of every rider entity, independent of competition membership.

    GET /riders only returns riders registered to a competition (it INNER JOINs
    rider_memberships), so riders created by POST /riders are invisible there.
    This endpoint surfaces them, along with riderNameId — the rider_names.id
    that PUT /rider_synonyms needs as preferredNameId.
    """

    def __init__(self):
        self.db = RiderRepository()
        self.utils = EndpointUtils()
        self.logger = Logger(__name__)

    def get(self):
        args = parser.parse_args()
        uid = self.utils.assert_logged_in(args.get('x-auth-token'))
        self.utils.assert_admin(uid)

        riders = self.db.get_all_rider_entities()

        external_riders = list(map(lambda r: r.get_external_model(), riders))
        return self.utils.success_response(json.dumps(external_riders))

import json

from flask.views import MethodView

from app.common.rules import RULES
from app.endpoints.endpoint_utils import EndpointUtils


class Rules(MethodView):
    """For anyone: the page that explains the game doesn't need an account."""

    @staticmethod
    def get():
        return EndpointUtils.success_response(json.dumps(
            {kind: rules.get_external_model() for kind, rules in RULES.items()}))

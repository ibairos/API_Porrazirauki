"""Shared base class for domain exceptions that map to HTTP responses.

Every custom exception in this package derives from :class:`APIException`,
which guarantees the presence of:

* ``status_code``: the HTTP status the exception should translate to.
* ``description``: the JSON-friendly message the client receives.
* ``code``: optional, for errors a client needs to recognize. Clients must
  match on this one, never on the description.
* ``to_api_output``: a Flask ``Response`` builder.

A single ``@app.errorhandler(APIException)`` registered in
``app/__init__.py`` turns any uncaught instance into a correctly-formed
JSON error response, which removes the need for repetitive
``try/except ... return e.to_api_output()`` chains inside endpoints.
"""
import json
from typing import Optional

from flask import Response, make_response


class APIException(Exception):
    """Base class for all exceptions the API intentionally surfaces to clients.

    Subclasses set ``status_code`` (int) and ``description`` (str) as class
    attributes. Instances may override ``description`` by passing ``message``
    to ``__init__``.
    """

    status_code: int = 500
    description: str = "Internal server error"
    code: Optional[str] = None

    def __init__(self, message: str = None):
        super().__init__(message or self.description)
        if message is not None:
            self.description = message

    def to_api_output(self) -> Response:
        body = {"description": self.description}
        if self.code:
            body["code"] = self.code
        return make_response(json.dumps(body), self.status_code)

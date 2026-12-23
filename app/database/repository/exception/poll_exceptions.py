from .base import APIException


class InvalidLineupException(APIException):
    status_code = 400
    description = "Invalid lineup"


class InvalidAnswersException(APIException):
    status_code = 400
    description = "Invalid answers"

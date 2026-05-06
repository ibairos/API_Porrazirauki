from .base import APIException


class TeamNotFoundException(APIException):
    status_code = 428
    description = "Team not found"


class RiderMembershipNotFoundException(APIException):
    status_code = 400
    description = "Rider membership not found"

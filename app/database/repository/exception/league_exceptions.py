from .base import APIException


class UserAlreadyInLeagueException(APIException):
    status_code = 409
    description = "User already in league"


class UserNotInLeagueException(APIException):
    status_code = 403
    description = "User not in league"


class LeagueNotFoundException(APIException):
    status_code = 400
    description = "League does not exist"


class LeagueAlreadyExistsException(APIException):
    status_code = 409
    description = "League already exists"


class WrongPasswordException(APIException):
    status_code = 401
    description = "Wrong password"


class MissingPasswordException(APIException):
    status_code = 400
    description = "Password is required for private leagues"

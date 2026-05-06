from .base import APIException


class UserExistsException(APIException):
    status_code = 409
    description = "User already exists"


class UserForbiddenException(APIException):
    status_code = 403
    description = "Unauthorized"


class UserNotAdminException(APIException):
    status_code = 403
    description = "Unauthorized"

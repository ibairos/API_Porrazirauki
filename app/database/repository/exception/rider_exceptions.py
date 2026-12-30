from .base import APIException


class RiderNotFoundException(APIException):
    status_code = 428
    description = "Rider not found"


class RiderInscriptionNotFoundException(APIException):
    status_code = 400
    description = "Rider inscription not found"


class InvalidRidersException(APIException):
    status_code = 400
    description = "Invalid list of riders"

from .base import APIException


class CompetitionExistsException(APIException):
    status_code = 409
    description = "Competition already exists"


class CompetitionDoesNotExistException(APIException):
    status_code = 400
    description = "Competition does not exist"


class StageNotInCompetitionException(APIException):
    status_code = 400
    description = "The competition has no such stage, or it isn't scored yet"


class CompetitionNotStartedException(APIException):
    status_code = 400
    description = "Competition has not started!"


class CompetitionStartedException(APIException):
    status_code = 400
    description = "Competition has already started!"
    code = "COMPETITION_STARTED"  # the web app tells players why their save was refused

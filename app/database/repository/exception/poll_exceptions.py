from .base import APIException


class InvalidLineupException(APIException):
    status_code = 400
    description = "Invalid lineup"


class InvalidAnswersException(APIException):
    status_code = 400
    description = "Invalid answers"


class InvalidQuestionException(APIException):
    status_code = 400
    description = "Invalid question"


class QuestionNotFoundException(APIException):
    status_code = 404
    description = "Question not found"

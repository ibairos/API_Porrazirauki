from .base import APIException


class IncompleteResultsException(APIException):
    """Raised when a results site doesn't give every result the game scores.

    It may be down, have changed, or still be waiting for riders to finish.
    502 rather than 500: nothing is wrong on our side and nothing was written.
    """

    status_code = 502
    description = "Incomplete results"
    code = "INCOMPLETE_RESULTS"  # the web app tells the admin to try again later

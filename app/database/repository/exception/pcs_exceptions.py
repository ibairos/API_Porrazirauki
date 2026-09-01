from .base import APIException


class IncompleteResultsException(APIException):
    """Raised when a PCS classification did not yield every result we score.

    The scraper (``app/utils/pcs_race_scraper.py``) reports upstream problems
    — 404s, timeouts, rate limits, changed markup — as an empty or short row
    list rather than an error, so without this check a failed classification
    silently contributed zero points to an otherwise successful run.

    502 rather than 500: nothing is wrong on our side and nothing was
    written; the upstream data was unusable.
    """

    status_code = 502
    description = "Incomplete results from procyclingstats"

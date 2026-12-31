import requests
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

from app.database.repository.exception import IncompleteResultsException

USER_AGENT = "PorraZirauki (+https://github.com/ibairos/API_Porrazirauki)"
TIMEOUT = (10, 30)  # seconds to connect, and between two pieces of the answer


def read(url: str, params: dict = None, form: dict = None) -> requests.Response:
    """One public page, or what its ``form`` answers. A site that is down is not our error: 502, not 500."""
    with requests.Session() as session:
        session.mount("https://", HTTPAdapter(max_retries=Retry(
            total=2, backoff_factor=1, status_forcelist=(500, 502, 503, 504))))
        try:
            response = session.request("POST" if form else "GET", url, params=params, data=form,
                                       headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
            response.raise_for_status()
            return response
        except requests.RequestException as error:
            raise IncompleteResultsException(
                "Could not read {url}: {reason}. Nothing was written.".format(
                    url=url, reason=type(error).__name__)) from error

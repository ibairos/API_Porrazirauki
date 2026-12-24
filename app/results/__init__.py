from app.database.repository.exception import IncompleteResultsException
from app.model import Competition
from app.results.aso import AsoResults
from app.results.giro import GiroResults
from app.results.independent import IndependentResults
from app.results.riders import RiderFinder
from app.results.source import ResultsSource

OFFICIAL = {
    "giro_d_italia": GiroResults,
    "tour_de_france": lambda competition: AsoResults(competition, "racecenter.letour.fr"),
    "vuelta_a_espana": lambda competition: AsoResults(competition, "racecenter.lavuelta.es"),
}


def results_source(competition: Competition, alternate: bool) -> ResultsSource:
    """The organizer's own results, or the same ones from independent sites."""
    if competition.race not in OFFICIAL:
        raise IncompleteResultsException(
            "There are no results for {}: only for the Giro, the Tour and the Vuelta.".format(competition.name))
    return IndependentResults(competition) if alternate else OFFICIAL[competition.race](competition)

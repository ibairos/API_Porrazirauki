from app.database.repository.exception import IncompleteResultsException
from app.model import Competition
from app.results.aso import AsoResults
from app.results.giro import GiroResults
from app.results.independent import IndependentResults
from app.results.itzulia import ItzuliaResults
from app.results.rcs import RcsOneDayResults
from app.results.riders import RiderFinder
from app.results.source import ResultsSource

# By the code of the competition, without the year. The admin page suggests
# them (KNOWN_RACES in the web app, src/common/races.ts).
OFFICIAL = {
    "giro_d_italia": GiroResults,
    "tour_de_france": lambda competition: AsoResults(competition, "racecenter.letour.fr"),
    "vuelta_a_espana": lambda competition: AsoResults(competition, "racecenter.lavuelta.es"),
    "itzulia": ItzuliaResults,
    "milano_sanremo": lambda competition: RcsOneDayResults(
        competition, "https://www.milanosanremo.it/en/rankings/", "ORARRU", finishers=120),  # ORARRD: women
    # The race's own site has only the top 10.
    "ronde_van_vlaanderen": IndependentResults,
    "paris_roubaix": lambda competition: AsoResults(competition, "racecenter.paris-roubaix.fr"),
    "liege_bastogne_liege": lambda competition: AsoResults(competition, "racecenter.liege-bastogne-liege.be"),
    "il_lombardia": lambda competition: RcsOneDayResults(
        competition, "https://www.ilombardia.it/en/rankings/", "ORARR", finishers=80),
}


def results_source(competition: Competition, alternate: bool) -> ResultsSource:
    """The organizer's own results, or the same ones from independent sites."""
    if competition.race not in OFFICIAL:
        raise IncompleteResultsException(
            "There are no results for {}: its code has to be one of {} and the year.".format(
                competition.name, ", ".join(OFFICIAL)))
    return IndependentResults(competition) if alternate else OFFICIAL[competition.race](competition)

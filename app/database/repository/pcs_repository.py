"""PCS results backend using the `procyclingstats` third-party library.

Used by ``PointUpdater`` as the *alternate* results source (selected via the
``use_alternate_source`` flag on ``POST /points``). The default source is
``PCSRepositoryCustom``, which scrapes the PCS site directly.
"""
from procyclingstats import Stage

from app.common.pcs_constants import (
    FINAL_GC_LEN,
    FINAL_KOM_LEN,
    FINAL_POINTS_LEN,
    FINAL_TEAMS_LEN,
    FINAL_YOUTH_LEN,
    STAGE_GC_LEN,
    STAGE_LEN,
    STAGE_TTT_LEN,
)
from app.model import Competition
from app.model.pcs_race_result import PCSRaceResult


def _race_url(competition: Competition, stage: int) -> str:
    return f"race/{competition.get_pcs_competition_code()}/{competition.year}/stage-{stage}"


def _sorted_by_position(raw_rows) -> list[PCSRaceResult]:
    results = [PCSRaceResult.from_pcs_scraper_model(r) for r in raw_rows]
    results.sort(key=lambda d: d.position)
    return results


class PCSRepository(object):

    @staticmethod
    def get_stage_results(competition: Competition, stage: int) -> list[PCSRaceResult]:
        return _sorted_by_position(Stage(_race_url(competition, stage)).results())[:STAGE_LEN]

    @staticmethod
    def get_stage_gc_results(competition: Competition, stage: int) -> list[PCSRaceResult]:
        return _sorted_by_position(Stage(_race_url(competition, stage)).gc())[:STAGE_GC_LEN]

    @staticmethod
    def get_stage_ttt_results(competition: Competition, stage: int) -> list[PCSRaceResult]:
        results = _sorted_by_position(Stage(_race_url(competition, stage)).results())
        return [r for r in results if r.position <= STAGE_TTT_LEN]

    @staticmethod
    def get_final_gc_results(competition: Competition) -> list[PCSRaceResult]:
        return _sorted_by_position(
            Stage(_race_url(competition, competition.number_of_stages)).gc()
        )[:FINAL_GC_LEN]

    @staticmethod
    def get_final_points_results(competition: Competition) -> list[PCSRaceResult]:
        return _sorted_by_position(
            Stage(_race_url(competition, competition.number_of_stages)).points()
        )[:FINAL_POINTS_LEN]

    @staticmethod
    def get_final_kom_results(competition: Competition) -> list[PCSRaceResult]:
        return _sorted_by_position(
            Stage(_race_url(competition, competition.number_of_stages)).kom()
        )[:FINAL_KOM_LEN]

    @staticmethod
    def get_final_youth_results(competition: Competition) -> list[PCSRaceResult]:
        return _sorted_by_position(
            Stage(_race_url(competition, competition.number_of_stages)).youth()
        )[:FINAL_YOUTH_LEN]

    @staticmethod
    def get_final_teams_results(competition: Competition) -> list[PCSRaceResult]:
        return _sorted_by_position(
            Stage(_race_url(competition, competition.number_of_stages)).teams()
        )[:FINAL_TEAMS_LEN]

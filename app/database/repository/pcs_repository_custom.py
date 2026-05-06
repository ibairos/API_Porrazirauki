"""PCS results backend that scrapes procyclingstats.com directly.

Used by ``PointUpdater`` as the default results source (preferred over
the procyclingstats-library-backed ``PCSRepository``, which is kept as
an alternate source that can be selected via the
``use_alternate_source`` flag on ``POST /points``).
"""
from app.common.pcs_constants import (
    FINAL_GC_LEN_CUSTOM,
    FINAL_GC_URL,
    FINAL_KOM_LEN,
    FINAL_KOM_URL,
    FINAL_POINTS_LEN,
    FINAL_POINTS_URL,
    FINAL_TEAMS_LEN,
    FINAL_TEAMS_URL,
    FINAL_YOUTH_LEN,
    FINAL_YOUTH_URL,
    STAGE_GC_LEN,
    STAGE_GC_URL,
    STAGE_LEN,
    STAGE_TTT_LEN,
    STAGE_URL,
    TEAM_MANDATORY_FIELD,
)
from app.model import Competition
from app.model.pcs_race_result import PCSRaceResult
from app.utils import scrape_race_result


def _sorted_results(raw_rows, transpose_name: bool = True) -> list[PCSRaceResult]:
    results = [PCSRaceResult.from_custom_scraper_model(r, transpose_name) for r in raw_rows]
    results.sort(key=lambda d: d.position)
    return results


class PCSRepositoryCustom(object):

    @staticmethod
    def get_stage_results(competition: Competition, stage: int) -> list[PCSRaceResult]:
        url = STAGE_URL.format(
            race_name=competition.get_pcs_competition_code(),
            year=competition.year,
            stage=stage,
        )
        return _sorted_results(scrape_race_result(url))[:STAGE_LEN]

    @staticmethod
    def get_stage_gc_results(competition: Competition, stage: int) -> list[PCSRaceResult]:
        url = STAGE_GC_URL.format(
            race_name=competition.get_pcs_competition_code(),
            year=competition.year,
            stage=stage,
        )
        return _sorted_results(scrape_race_result(url))[:STAGE_GC_LEN]

    @staticmethod
    def get_stage_ttt_results(competition: Competition, stage: int) -> list[PCSRaceResult]:
        url = STAGE_URL.format(
            race_name=competition.get_pcs_competition_code(),
            year=competition.year,
            stage=stage,
        )
        results = _sorted_results(scrape_race_result(url, isTTT=True))
        return [r for r in results if r.position <= STAGE_TTT_LEN]

    @staticmethod
    def get_final_gc_results(competition: Competition) -> list[PCSRaceResult]:
        url = FINAL_GC_URL.format(
            race_name=competition.get_pcs_competition_code(),
            year=competition.year,
        )
        return _sorted_results(scrape_race_result(url))[:FINAL_GC_LEN_CUSTOM]

    @staticmethod
    def get_final_points_results(competition: Competition) -> list[PCSRaceResult]:
        url = FINAL_POINTS_URL.format(
            race_name=competition.get_pcs_competition_code(),
            year=competition.year,
        )
        return _sorted_results(scrape_race_result(url))[:FINAL_POINTS_LEN]

    @staticmethod
    def get_final_kom_results(competition: Competition) -> list[PCSRaceResult]:
        url = FINAL_KOM_URL.format(
            race_name=competition.get_pcs_competition_code(),
            year=competition.year,
        )
        return _sorted_results(scrape_race_result(url))[:FINAL_KOM_LEN]

    @staticmethod
    def get_final_youth_results(competition: Competition) -> list[PCSRaceResult]:
        url = FINAL_YOUTH_URL.format(
            race_name=competition.get_pcs_competition_code(),
            year=competition.year,
        )
        return _sorted_results(scrape_race_result(url))[:FINAL_YOUTH_LEN]

    @staticmethod
    def get_final_teams_results(competition: Competition) -> list[PCSRaceResult]:
        url = FINAL_TEAMS_URL.format(
            race_name=competition.get_pcs_competition_code(),
            year=competition.year,
        )
        # `scrape_race_result` keys the row-filter field by the second
        # positional arg; teams classification uses "Team" instead of "Rider".
        raw = scrape_race_result(url, TEAM_MANDATORY_FIELD)
        return _sorted_results(raw, transpose_name=False)[:FINAL_TEAMS_LEN]

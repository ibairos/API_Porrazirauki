from app.utils import scrape_race_result

from app.model import Competition
from app.model.pcs_race_result import PCSRaceResult


STAGE_LEN = 20
STAGE_TTT_LEN = 3
STAGE_GC_LEN = 6
FINAL_GC_LEN = 100
FINAL_POINTS_LEN = 1
FINAL_KOM_LEN = 1
FINAL_YOUTH_LEN = 1
FINAL_TEAMS_LEN = 1

STAGE_URL = "{race_name}/{year}/stage-{stage}"
STAGE_GC_URL = "{race_name}/{year}/stage-{stage}-gc"
FINAL_GC_URL = "{race_name}/{year}/gc"
FINAL_POINTS_URL = "{race_name}/{year}/points"
FINAL_KOM_URL = "{race_name}/{year}/kom"
FINAL_YOUTH_URL = "{race_name}/{year}/youth"
FINAL_TEAMS_URL = "{race_name}/{year}/teams-gc"

TEAM_MANDATORY_FIELD = 'Team'

class PCSRepositoryCustom(object):

    @staticmethod
    def get_stage_results(competition: Competition, stage: int) -> list[PCSRaceResult]:
        results = scrape_race_result(
            STAGE_URL.format(race_name=competition.get_pcs_competition_code(), year=competition.year, stage=stage))
        results = list(map(lambda t: PCSRaceResult.from_custom_scraper_model(t), results))
        sorted(results, key=lambda d: d.position)
        return results[:STAGE_LEN]

    @staticmethod
    def get_stage_gc_results(competition: Competition, stage: int) -> list[PCSRaceResult]:
        results = scrape_race_result(
            STAGE_GC_URL.format(race_name=competition.get_pcs_competition_code(), year=competition.year, stage=stage))
        results = list(map(lambda t: PCSRaceResult.from_custom_scraper_model(t), results))
        sorted(results, key=lambda d: d.position)
        return results[:STAGE_GC_LEN]

    @staticmethod
    def get_stage_ttt_results(competition: Competition, stage: int) -> list[PCSRaceResult]:
        results = scrape_race_result(
            STAGE_URL.format(race_name=competition.get_pcs_competition_code(), year=competition.year, stage=stage), isTTT=True)
        results = list(filter(lambda x: x.position <= STAGE_TTT_LEN,
                              map(lambda t: PCSRaceResult.from_custom_scraper_model(t), results)))
        sorted(results, key=lambda d: d.position)
        return results

    @staticmethod
    def get_final_gc_results(competition: Competition) -> list[PCSRaceResult]:
        results = scrape_race_result(
            FINAL_GC_URL.format(race_name=competition.get_pcs_competition_code(), year=competition.year))
        results = list(map(lambda t: PCSRaceResult.from_custom_scraper_model(t), results))
        sorted(results, key=lambda d: d.position)
        return results[:FINAL_GC_LEN]

    @staticmethod
    def get_final_points_results(competition: Competition) -> list[PCSRaceResult]:
        results = scrape_race_result(
            FINAL_POINTS_URL.format(race_name=competition.get_pcs_competition_code(), year=competition.year))
        results = list(map(lambda t: PCSRaceResult.from_custom_scraper_model(t), results))
        sorted(results, key=lambda d: d.position)
        return results[:FINAL_POINTS_LEN]

    @staticmethod
    def get_final_kom_results(competition: Competition) -> list[PCSRaceResult]:
        results = scrape_race_result(
            FINAL_KOM_URL.format(race_name=competition.get_pcs_competition_code(), year=competition.year))
        results = list(map(lambda t: PCSRaceResult.from_custom_scraper_model(t), results))
        sorted(results, key=lambda d: d.position)
        return results[:FINAL_KOM_LEN]

    @staticmethod
    def get_final_youth_results(competition: Competition) -> list[PCSRaceResult]:
        results = scrape_race_result(
            FINAL_YOUTH_URL.format(race_name=competition.get_pcs_competition_code(), year=competition.year))
        results = list(map(lambda t: PCSRaceResult.from_custom_scraper_model(t), results))
        sorted(results, key=lambda d: d.position)
        return results[:FINAL_YOUTH_LEN]

    @staticmethod
    def get_final_teams_results(competition: Competition) -> list[PCSRaceResult]:
        results = scrape_race_result(
            FINAL_TEAMS_URL.format(race_name=competition.get_pcs_competition_code(), year=competition.year), TEAM_MANDATORY_FIELD)
        results = list(map(lambda t: PCSRaceResult.from_custom_scraper_model(t, False), results))
        sorted(results, key=lambda d: d.position)
        return results[:FINAL_TEAMS_LEN]

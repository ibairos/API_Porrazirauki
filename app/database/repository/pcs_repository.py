from procyclingstats import Stage

from app.model import Competition
from app.model.pcs_race_result import PCSRaceResult


STAGE_LEN = 20
STAGE_TTT_LEN = 3
STAGE_GC_LEN = 6
FINAL_GC_LEN = 25
FINAL_POINTS_LEN = 1
FINAL_KOM_LEN = 1
FINAL_YOUTH_LEN = 1
FINAL_TEAMS_LEN = 1

class PCSRepository(object):

    @staticmethod
    def get_stage_results(competition: Competition, stage: int) -> list[PCSRaceResult]:
        stage_results = Stage(
            f"race/{competition.get_pcs_competition_code()}/{competition.year}/stage-{stage}").results()
        results = list(map(lambda t: PCSRaceResult.from_pcs_scraper_model(t), stage_results))
        sorted(results, key=lambda d: d.position)
        return results[:STAGE_LEN]

    @staticmethod
    def get_stage_gc_results(competition: Competition, stage: int) -> list[PCSRaceResult]:
        stage_results = Stage(
            f"race/{competition.get_pcs_competition_code()}/{competition.year}/stage-{stage}").gc()
        results = list(map(lambda t: PCSRaceResult.from_pcs_scraper_model(t), stage_results))
        sorted(results, key=lambda d: d.position)
        return results[:STAGE_GC_LEN]

    @staticmethod
    def get_stage_ttt_results(competition: Competition, stage: int) -> list[PCSRaceResult]:
        stage_results = Stage(
            f"race/{competition.get_pcs_competition_code()}/{competition.year}/stage-{stage}").results()
        results = list(filter(lambda x: x.position <= STAGE_TTT_LEN,
                              map(lambda t: PCSRaceResult.from_pcs_scraper_model(t), stage_results)))
        sorted(results, key=lambda d: d.position)
        return results

    @staticmethod
    def get_final_gc_results(competition: Competition) -> list[PCSRaceResult]:
        stage_results = Stage(
            f"race/{competition.get_pcs_competition_code()}/{competition.year}/stage-{competition.number_of_stages}").gc()
        results = list(map(lambda t: PCSRaceResult.from_pcs_scraper_model(t), stage_results))
        sorted(results, key=lambda d: d.position)
        return results[:FINAL_GC_LEN]

    @staticmethod
    def get_final_points_results(competition: Competition) -> list[PCSRaceResult]:
        stage_results = Stage(
            f"race/{competition.get_pcs_competition_code()}/{competition.year}/stage-{competition.number_of_stages}").points()
        results = list(map(lambda t: PCSRaceResult.from_pcs_scraper_model(t), stage_results))
        sorted(results, key=lambda d: d.position)
        return results[:FINAL_POINTS_LEN]

    @staticmethod
    def get_final_kom_results(competition: Competition) -> list[PCSRaceResult]:
        stage_results = Stage(
            f"race/{competition.get_pcs_competition_code()}/{competition.year}/stage-{competition.number_of_stages}").kom()
        results = list(map(lambda t: PCSRaceResult.from_pcs_scraper_model(t), stage_results))
        sorted(results, key=lambda d: d.position)
        return results[:FINAL_KOM_LEN]

    @staticmethod
    def get_final_youth_results(competition: Competition) -> list[PCSRaceResult]:
        stage_results = Stage(
            f"race/{competition.get_pcs_competition_code()}/{competition.year}/stage-{competition.number_of_stages}").youth()
        results = list(map(lambda t: PCSRaceResult.from_pcs_scraper_model(t), stage_results))
        sorted(results, key=lambda d: d.position)
        return results[:FINAL_YOUTH_LEN]

    @staticmethod
    def get_final_teams_results(competition: Competition) -> list[PCSRaceResult]:
        stage_results = Stage(
            f"race/{competition.get_pcs_competition_code()}/{competition.year}/stage-{competition.number_of_stages}").teams()
        results = list(map(lambda t: PCSRaceResult.from_pcs_scraper_model(t), stage_results))
        sorted(results, key=lambda d: d.position)
        return results[:FINAL_TEAMS_LEN]

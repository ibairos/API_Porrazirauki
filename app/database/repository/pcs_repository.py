import pcs_scraper

from app.model import Competition
from app.model.pcs_race_result import PCSRaceResult
from app.model.pcs_team import PCSTeam


class PCSRepository(object):

    @staticmethod
    def get_teams_by_year(year: int) -> list[PCSTeam]:
        scraped_teams = pcs_scraper.scrap_teams_by_year(year)
        return list(map(lambda t: PCSTeam.from_external_model(t), scraped_teams))

    @staticmethod
    def get_stage_results(competition: Competition, stage: int) -> list[PCSRaceResult]:
        scraped_results = pcs_scraper.scrap_stage(competition.get_pcs_competition_code(), competition.year, stage)
        return list(map(lambda t: PCSRaceResult.from_external_model(t), scraped_results))

    @staticmethod
    def get_stage_gc_results(competition: Competition, stage: int) -> list[PCSRaceResult]:
        scraped_results = pcs_scraper.scrap_stage_gc(competition.get_pcs_competition_code(), competition.year, stage)
        return list(map(lambda t: PCSRaceResult.from_external_model(t), scraped_results))

    @staticmethod
    def get_stage_ttt_results(competition: Competition, stage: int) -> list[PCSRaceResult]:
        scraped_results = pcs_scraper.scrap_stage_ttt(competition.get_pcs_competition_code(), competition.year, stage)
        return list(filter(lambda f: '<b>' not in f.name, map(lambda t: PCSRaceResult.from_external_model(t), scraped_results)))

    @staticmethod
    def get_final_gc_results(competition: Competition) -> list[PCSRaceResult]:
        scraped_results = pcs_scraper.scrap_final_gc(competition.get_pcs_competition_code(), competition.year, 50)
        return list(map(lambda t: PCSRaceResult.from_external_model(t), scraped_results))

    @staticmethod
    def get_final_points_results(competition: Competition) -> list[PCSRaceResult]:
        scraped_results = pcs_scraper.scrap_final_points(competition.get_pcs_competition_code(), competition.year)
        return list(map(lambda t: PCSRaceResult.from_external_model(t), scraped_results))

    @staticmethod
    def get_final_kom_results(competition: Competition) -> list[PCSRaceResult]:
        scraped_results = pcs_scraper.scrap_final_kom(competition.get_pcs_competition_code(), competition.year)
        return list(map(lambda t: PCSRaceResult.from_external_model(t), scraped_results))

    @staticmethod
    def get_final_youth_results(competition: Competition) -> list[PCSRaceResult]:
        scraped_results = pcs_scraper.scrap_final_youth(competition.get_pcs_competition_code(), competition.year)
        return list(map(lambda t: PCSRaceResult.from_external_model(t), scraped_results))

    @staticmethod
    def get_final_teams_results(competition: Competition) -> list[PCSRaceResult]:
        scraped_results = pcs_scraper.scrap_final_teams(competition.get_pcs_competition_code(), competition.year)
        return list(map(lambda t: PCSRaceResult.from_external_model(t, False), scraped_results))

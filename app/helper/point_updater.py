from app.database.repository.competition_repository import CompetitionRepository
from app.database.repository.exception import RiderNotFoundException
from app.database.repository.pcs_repository import PCSRepository
from app.database.repository.pcs_repository_custom import PCSRepositoryCustom
from app.database.repository.point_repository import PointRepository
from app.database.repository.rider_repository import RiderRepository
from app.database.repository.team_repository import TeamRepository
from app.model import Competition, StageType, PCSRaceResult, PointsItem, Rider
from app.common import points_per_result
from app.utils import fetch_ideal_team
from app.utils.logger import Logger


class PointUpdater(object):
    def __init__(self):
        self.points_db = PointRepository()
        self.results_db = PCSRepositoryCustom()
        self.alternate_results_db = PCSRepository()
        self.comp_db = CompetitionRepository()
        self.riders_db = RiderRepository()
        self.teams_db = TeamRepository()
        self.logger = Logger(__name__)

    def update(self, competition_code: str, stage: int, is_ttt: bool, use_alternate_source: bool) -> None:
        competition: Competition = self.comp_db.get_competition(competition_code)
        stage_type = self.get_stage_type(competition, stage, is_ttt)
        if stage_type == StageType.NORMAL:
            points = self.get_stage_points(competition, stage, use_alternate_source)
        elif stage_type == StageType.LAST:
            points = self.get_last_stage_points(competition, stage, use_alternate_source)
        elif stage_type == StageType.GC:
            points = self.get_gc_points(competition, stage, use_alternate_source)
        elif stage_type == StageType.TTT:
            points = self.get_stage_ttt_points(competition, stage, use_alternate_source)
        else:
            points = []
        self.points_db.add_points(points, competition.code)
        self.comp_db.set_last_stage(competition.code, stage)

    def refresh(self, competition_code: str) -> None:
        self.points_db.update_points(competition_code)
        self.update_ideal_team(competition_code)

    def get_stage_points(self, competition: Competition, stage: int, use_alternate_source: bool) -> list[PointsItem]:
        if not use_alternate_source:
            stage_points = self.get_points_for_results(self.results_db.get_stage_results(competition, stage), stage,
                                                    points_per_result.STAGE_NORMAL)
            stage_gc_points = self.get_points_for_results(self.results_db.get_stage_gc_results(competition, stage), stage, points_per_result.STAGE_GC)
        else:
            stage_points = self.get_points_for_results(self.alternate_results_db.get_stage_results(competition, stage), stage,
                                                    points_per_result.STAGE_NORMAL)
            stage_gc_points = self.get_points_for_results(self.alternate_results_db.get_stage_gc_results(competition, stage), stage,
                                                        points_per_result.STAGE_GC)
        return [*stage_points, *stage_gc_points]

    def get_last_stage_points(self, competition: Competition, stage: int, use_alternate_source: bool) -> list[PointsItem]:
        if not use_alternate_source:
            stage_points = self.get_points_for_results(self.results_db.get_stage_results(competition, stage), stage,
                                                    points_per_result.STAGE_NORMAL)
        else:
            stage_points = self.get_points_for_results(self.alternate_results_db.get_stage_results(competition, stage), stage,
                                                    points_per_result.STAGE_NORMAL)
        return [*stage_points]

    def get_stage_ttt_points(self, competition: Competition, stage: int, use_alternate_source: bool) -> list[PointsItem]:
        if not use_alternate_source:
            stage_points = self.get_points_for_results(self.results_db.get_stage_ttt_results(competition, stage), stage,
                                                        points_per_result.STAGE_TTT)
            stage_gc_points = self.get_points_for_results(self.results_db.get_stage_gc_results(competition, stage), stage,
                                                        points_per_result.STAGE_GC)
        else:
            stage_points = self.get_points_for_results(self.alternate_results_db.get_stage_ttt_results(competition, stage), stage,
                                                        points_per_result.STAGE_TTT)
            stage_gc_points = self.get_points_for_results(self.alternate_results_db.get_stage_gc_results(competition, stage), stage,
                                                        points_per_result.STAGE_GC)
        return [*stage_points, *stage_gc_points]

    def get_gc_points(self, competition: Competition, stage: int, use_alternate_source: bool) -> list[PointsItem]:
        source = self.alternate_results_db if use_alternate_source else self.results_db
        final_gc_results = source.get_final_gc_results(competition)
        final_gc_points = self.get_points_for_results(final_gc_results[0:25], stage, points_per_result.FINAL_GC)
        final_green_points = self.get_points_for_results(
            source.get_final_points_results(competition), stage, points_per_result.FINAL_GREEN)
        final_youth_points = self.get_points_for_results(
            source.get_final_youth_results(competition), stage, points_per_result.FINAL_YOUTH)
        final_kom_points = self.get_points_for_results(
            source.get_final_kom_results(competition), stage, points_per_result.FINAL_KOM)
        teams_results = source.get_final_teams_results(competition)
        if teams_results:
            final_teams_points = self.get_teams_points(teams_results[0], competition)
        else:
            self.logger.warning("No final team results for %s; skipping team points.", competition.code)
            final_teams_points = []
        final_first_basque_points = self.get_first_basque_points(final_gc_results)
        return [*final_gc_points, *final_green_points, *final_youth_points, *final_kom_points,
                *final_teams_points, *final_first_basque_points]

    def get_points_for_results(self, results: list[PCSRaceResult], stage: int, points: list[int]) -> list[PointsItem]:
        """Build PointsItem for each result, resolving rider ids in a single batch query.

        Preserves BUG-001 semantics: if any rider name can't be resolved we
        raise RiderNotFoundException so the caller aborts the scrape round
        instead of silently dropping points.
        """
        if not results:
            return []
        name_to_id = self.riders_db.get_rider_ids_from_names([r.name for r in results])
        items: list[PointsItem] = []
        for result in results:
            self.logger.info(result.get_external_model())
            total_points: int = points[result.position - 1]
            rider_id = name_to_id.get(result.name)
            if rider_id is None:
                raise RiderNotFoundException("Rider not found by name: {name}".format(name=result.name))
            items.append(PointsItem(rider_id, stage, total_points))
        return items

    def get_points_item(self, result: PCSRaceResult, stage: int, points: list[int]) -> PointsItem:
        self.logger.info(result.get_external_model())
        total_points: int = points[result.position - 1]
        rider_id = self.riders_db.get_rider_id_from_name(result.name)
        return PointsItem(rider_id, stage, total_points)

    def get_teams_points(self, team_result: PCSRaceResult, competition: Competition) -> list[PointsItem]:
        team_id = self.teams_db.get_team_id_from_name_and_year(team_result.name, competition.year)
        rider_ids = self.teams_db.get_rider_ids_from_membership(team_id, competition.code)
        return list(map(lambda rid: PointsItem(rid, 0, points_per_result.FINAL_TEAMS[0]), rider_ids))

    def get_first_basque_points(self, results: list[PCSRaceResult]) -> list[PointsItem]:
        if not results:
            return []
        name_to_id = self.riders_db.get_rider_ids_from_names([r.name for r in results])
        for result in results:
            rider_id = name_to_id.get(result.name)
            if rider_id is None:
                raise RiderNotFoundException("Rider not found by name: {name}".format(name=result.name))
            rider: Rider = self.riders_db.get_rider_from_id(rider_id)
            if rider.country == "Basque Country":
                return [PointsItem(rider_id, 0, points_per_result.FINAL_FIRST_BASQUE[0])]
        return []

    def update_ideal_team(self, competition_code: str) -> None:
        riders = self.riders_db.get_riders_by_competition(competition_code)
        riders_map = dict()
        for r in riders:
            riders_map[r.rider_id] = r
        ideal_riders = fetch_ideal_team(riders, len(riders))
        self.riders_db.unset_ideal_riders(competition_code)
        self.riders_db.set_ideal_riders(ideal_riders, competition_code)

    @staticmethod
    def get_stage_type(competition: Competition, stage: int, is_ttt: bool) -> StageType:
        if is_ttt:
            return StageType.TTT
        elif stage == 0:
            return StageType.GC
        elif stage == competition.number_of_stages:
            return StageType.LAST
        else:
            return StageType.NORMAL
 
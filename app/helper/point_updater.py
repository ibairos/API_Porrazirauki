from app.database import transaction
from app.database.repository.competition_repository import CompetitionRepository
from app.database.repository.exception import IncompleteResultsException, RiderNotFoundException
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

    def update(self, competition_code: str, stage: int, is_ttt: bool, use_alternate_source: bool,
               allow_partial: bool = False) -> None:
        """Scrape, validate and write one stage's points as a single unit.

        Scraping and validation happen first and touch no rows, so an
        unusable results page aborts before anything is written. The writes
        then run inside one transaction: either the points, the recomputed
        totals, the ideal team and last_stage all land, or none of them do.

        Re-running the same stage replaces its points instead of adding to
        them (see ``delete_points`` below), which makes a retry after a
        failed run safe.
        """
        competition: Competition = self.comp_db.get_competition(competition_code)
        stage_type = self.get_stage_type(competition, stage, is_ttt)
        if stage_type == StageType.NORMAL:
            points = self.get_stage_points(competition, stage, use_alternate_source, allow_partial)
        elif stage_type == StageType.LAST:
            points = self.get_last_stage_points(competition, stage, use_alternate_source, allow_partial)
        elif stage_type == StageType.GC:
            points = self.get_gc_points(competition, stage, use_alternate_source, allow_partial)
        elif stage_type == StageType.TTT:
            points = self.get_stage_ttt_points(competition, stage, use_alternate_source, allow_partial)
        else:
            points = []
        if not points:
            # The write below clears the stage before re-inserting, so an
            # empty round would silently wipe it. Only reachable with
            # allow_partial (strict validation raises first); use
            # DELETE /points/<comp>/<stage> if erasing is what's wanted.
            raise IncompleteResultsException(
                "No points scraped for {code} stage {stage}; refusing to clear the "
                "stage. Nothing was written.".format(code=competition.code, stage=stage))
        self.logger.info("Writing %d points rows for %s stage %s (%s)",
                         len(points), competition.code, stage, stage_type.name)
        with transaction():
            # Serialize against a concurrent run on the same competition, so a
            # double-submit can't clear and re-insert the stage twice over.
            self.comp_db.lock_competition(competition.code)
            self.points_db.delete_points(competition.code, stage)
            self.points_db.add_points(points, competition.code)
            self.comp_db.set_last_stage(competition.code, stage)
            self.points_db.update_points(competition.code)
            self.update_ideal_team(competition.code)

    def refresh(self, competition_code: str) -> None:
        with transaction():
            self.points_db.update_points(competition_code)
            self.update_ideal_team(competition_code)

    def get_stage_points(self, competition: Competition, stage: int, use_alternate_source: bool,
                         allow_partial: bool = False) -> list[PointsItem]:
        source = self.alternate_results_db if use_alternate_source else self.results_db
        stage_points = self.get_points_for_results(
            source.get_stage_results(competition, stage), stage, points_per_result.STAGE_NORMAL,
            "stage", allow_partial=allow_partial)
        stage_gc_points = self.get_points_for_results(
            source.get_stage_gc_results(competition, stage), stage, points_per_result.STAGE_GC,
            "stageGc", allow_partial=allow_partial)
        return [*stage_points, *stage_gc_points]

    def get_last_stage_points(self, competition: Competition, stage: int, use_alternate_source: bool,
                              allow_partial: bool = False) -> list[PointsItem]:
        source = self.alternate_results_db if use_alternate_source else self.results_db
        stage_points = self.get_points_for_results(
            source.get_stage_results(competition, stage), stage, points_per_result.STAGE_NORMAL,
            "stage", allow_partial=allow_partial)
        return [*stage_points]

    def get_stage_ttt_points(self, competition: Competition, stage: int, use_alternate_source: bool,
                             allow_partial: bool = False) -> list[PointsItem]:
        source = self.alternate_results_db if use_alternate_source else self.results_db
        # Grouped: every rider of a team shares that team's stage position, so
        # positions repeat by design.
        stage_points = self.get_points_for_results(
            source.get_stage_ttt_results(competition, stage), stage, points_per_result.STAGE_TTT,
            "stageTtt", grouped=True, allow_partial=allow_partial)
        stage_gc_points = self.get_points_for_results(
            source.get_stage_gc_results(competition, stage), stage, points_per_result.STAGE_GC,
            "stageGc", allow_partial=allow_partial)
        return [*stage_points, *stage_gc_points]

    def get_gc_points(self, competition: Competition, stage: int, use_alternate_source: bool,
                      allow_partial: bool = False) -> list[PointsItem]:
        source = self.alternate_results_db if use_alternate_source else self.results_db
        final_gc_results = source.get_final_gc_results(competition)
        final_gc_points = self.get_points_for_results(
            final_gc_results[0:len(points_per_result.FINAL_GC)], stage, points_per_result.FINAL_GC,
            "finalGc", allow_partial=allow_partial)
        final_green_points = self.get_points_for_results(
            source.get_final_points_results(competition), stage, points_per_result.FINAL_GREEN,
            "finalGreen", allow_partial=allow_partial)
        final_youth_points = self.get_points_for_results(
            source.get_final_youth_results(competition), stage, points_per_result.FINAL_YOUTH,
            "finalYouth", allow_partial=allow_partial)
        final_kom_points = self.get_points_for_results(
            source.get_final_kom_results(competition), stage, points_per_result.FINAL_KOM,
            "finalKom", allow_partial=allow_partial)
        teams_results = source.get_final_teams_results(competition)
        self.validate_results("finalTeams", teams_results, len(points_per_result.FINAL_TEAMS),
                              allow_partial=allow_partial)
        if teams_results:
            final_teams_points = self.get_teams_points(teams_results[0], competition)
        else:
            # Only reachable with allow_partial: validate_results raises otherwise.
            self.logger.warning("No final team results for %s; skipping team points.", competition.code)
            final_teams_points = []
        final_first_basque_points = self.get_first_basque_points(final_gc_results)
        return [*final_gc_points, *final_green_points, *final_youth_points, *final_kom_points,
                *final_teams_points, *final_first_basque_points]

    def validate_results(self, name: str, results: list[PCSRaceResult], expected: int,
                         grouped: bool = False, allow_partial: bool = False) -> None:
        """Assert a classification awarded every one of its points slots.

        The scraper reports upstream trouble (404, timeout, rate limit,
        changed markup) as an empty or short row list rather than an error, so
        without this check a broken classification silently contributed zero
        points to a run that still answered 200. One check covers four
        failure shapes:

        * nothing scraped at all;
        * a partially parsed table (fewer rows than there are points slots);
        * duplicate positions, e.g. two PCS tables accidentally merged into
          one result list;
        * the position-999 sentinel ``PCSRaceResult`` assigns to a
          non-numeric rank, which used to either crash on the points lookup
          or displace a real result out of the scored slice.

        ``grouped`` allows repeated positions (TTT, where a whole team shares
        one position). ``allow_partial`` accepts a short-but-clean top-k (or
        nothing at all) for classifications the caller knowingly wants to
        skip; it never accepts a *dirty* list, because gaps, duplicates and
        sentinels mean the rows we did get can't be trusted either.
        """
        positions = sorted(result.position for result in results)
        distinct = sorted(set(positions))
        awarded = len(distinct)
        self.logger.info("Results for %s: %d row(s) for %d points slot(s), positions %s",
                         name, len(results), expected, positions)
        if not results:
            if allow_partial:
                self.logger.warning(
                    "Results for %s: nothing scraped; skipping it because "
                    "allowPartialResults is set.", name)
                return
            problem = "nothing scraped"
        elif (distinct if grouped else positions) != list(range(1, awarded + 1)):
            problem = "positions are not a clean 1..N sequence"
        elif awarded > expected:
            problem = "more positions than points slots"
        elif awarded < expected and not allow_partial:
            problem = "fewer positions than points slots"
        else:
            return
        raise IncompleteResultsException(
            "{name}: {problem} - got {count} row(s) covering {awarded} of {expected} "
            "points slot(s); positions {positions}".format(
                name=name, problem=problem, count=len(results), awarded=awarded,
                expected=expected, positions=positions))

    def get_points_for_results(self, results: list[PCSRaceResult], stage: int, points: list[int],
                               name: str, grouped: bool = False,
                               allow_partial: bool = False) -> list[PointsItem]:
        """Build PointsItem for each result, resolving rider ids in a single batch query.

        Validates the classification first (see ``validate_results``), then
        preserves BUG-001 semantics: if any rider name can't be resolved we
        raise RiderNotFoundException so the caller aborts the scrape round
        instead of silently dropping points.
        """
        self.validate_results(name, results, len(points), grouped=grouped, allow_partial=allow_partial)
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

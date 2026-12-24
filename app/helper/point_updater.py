from app.database import transaction
from app.database.repository.competition_repository import CompetitionRepository
from app.database.repository.exception import IncompleteResultsException
from app.database.repository.point_repository import PointRepository
from app.database.repository.rider_repository import RiderRepository
from app.model import Competition, StageType, RaceResult, PointsItem
from app.common import points_per_result
from app.results import ResultsSource, RiderFinder, results_source
from app.utils import fetch_ideal_team
from app.utils.logger import Logger


class PointUpdater(object):
    def __init__(self):
        self.points_db = PointRepository()
        self.comp_db = CompetitionRepository()
        self.riders_db = RiderRepository()
        self.finders: dict[str, RiderFinder] = {}
        # Names in scoring positions that aren't in the competition.
        self.outsiders: list[str] = []
        self.logger = Logger(__name__)

    def update(self, competition_code: str, stage: int, is_ttt: bool, use_alternate_source: bool,
               allow_partial: bool = False) -> list[str]:
        """Read, validate and write one stage's points as a single unit.

        Reading and validation happen first and touch no rows, so an
        unusable results page aborts before anything is written. The writes
        then run inside one transaction: either the points, the recomputed
        totals, the ideal team and last_stage all land, or none of them do.

        Re-running the same stage replaces its points instead of adding to
        them (see ``delete_points`` below), which makes a retry after a
        failed run safe.

        Returns the riders whose points go to nobody because they aren't in
        the competition.
        """
        self.outsiders = []
        competition: Competition = self.comp_db.get_competition(competition_code)
        source = results_source(competition, use_alternate_source)
        stage_type = self.get_stage_type(competition, stage, is_ttt)
        if stage_type == StageType.NORMAL:
            points = self.get_stage_points(source, stage, allow_partial)
        elif stage_type == StageType.LAST:
            points = self.get_last_stage_points(source, stage, allow_partial)
        elif stage_type == StageType.GC:
            points = self.get_gc_points(source, stage, allow_partial)
        elif stage_type == StageType.TTT:
            points = self.get_stage_ttt_points(source, stage, allow_partial)
        else:
            points = []
        if not points:
            # The write below clears the stage before re-inserting, so an
            # empty round would silently wipe it. Only reachable with
            # allow_partial (strict validation raises first); use
            # DELETE /points/<comp>/<stage> if erasing is what's wanted.
            raise IncompleteResultsException(
                "No points found for {code} stage {stage}; refusing to clear the "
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
        return list(dict.fromkeys(self.outsiders))

    def refresh(self, competition_code: str) -> None:
        with transaction():
            self.points_db.update_points(competition_code)
            self.update_ideal_team(competition_code)

    def get_stage_points(self, source: ResultsSource, stage: int, allow_partial: bool = False) -> list[PointsItem]:
        return [*self.get_last_stage_points(source, stage, allow_partial),
                *self.get_overall_points(source, stage, allow_partial)]

    def get_last_stage_points(self, source: ResultsSource, stage: int,
                              allow_partial: bool = False) -> list[PointsItem]:
        """Without the overall, which scores with the final classifications."""
        return self.get_points_for_results(
            source.competition, source.stage(stage)[:len(points_per_result.STAGE_NORMAL)], stage,
            points_per_result.STAGE_NORMAL, "stage", allow_partial=allow_partial)

    def get_overall_points(self, source: ResultsSource, stage: int, allow_partial: bool = False) -> list[PointsItem]:
        return self.get_points_for_results(
            source.competition, source.overall(stage)[:len(points_per_result.STAGE_GC)], stage,
            points_per_result.STAGE_GC, "stageGc", allow_partial=allow_partial)

    def get_stage_ttt_points(self, source: ResultsSource, stage: int,
                             allow_partial: bool = False) -> list[PointsItem]:
        best_teams = [rider for rider in source.team_time_trial(stage)
                      if rider.position <= len(points_per_result.STAGE_TTT)]
        # Grouped: every rider of a team shares that team's stage position, so
        # positions repeat by design.
        stage_points = self.get_points_for_results(
            source.competition, best_teams, stage, points_per_result.STAGE_TTT,
            "stageTtt", grouped=True, allow_partial=allow_partial)
        return [*stage_points, *self.get_overall_points(source, stage, allow_partial)]

    def get_gc_points(self, source: ResultsSource, stage: int, allow_partial: bool = False) -> list[PointsItem]:
        overall = source.final_overall()
        items: list[PointsItem] = []
        for name, results, points in (
                ("finalGc", overall, points_per_result.FINAL_GC),
                ("finalGreen", source.final_points(), points_per_result.FINAL_GREEN),
                ("finalYouth", source.final_youth(), points_per_result.FINAL_YOUTH),
                ("finalKom", source.final_mountains(), points_per_result.FINAL_KOM)):
            items += self.get_points_for_results(
                source.competition, results[:len(points)], stage, points, name, allow_partial=allow_partial)
        items += self.get_teams_points(source.competition, source.final_team(), allow_partial)
        items += self.get_first_basque_points(source.competition, overall)
        return items

    def validate_results(self, name: str, results: list[RaceResult], expected: int,
                         grouped: bool = False, allow_partial: bool = False) -> None:
        """Assert a classification awarded every one of its points slots.

        A results site that changes its page can leave a classification empty
        or short without any error, and without this check it would silently
        contribute zero points to a run that still answered 200. One check
        covers four failure shapes:

        * nothing found at all;
        * a partially parsed table (fewer rows than there are points slots);
        * duplicate positions, e.g. two tables accidentally merged into one
          result list;
        * the position 999 of a rank that isn't a number, which would either
          crash on the points lookup or displace a real result out of the
          scored slice.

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
                    "Results for %s: nothing found; skipping it because "
                    "allowPartialResults is set.", name)
                return
            problem = "nothing found"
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

    def get_points_for_results(self, competition: Competition, results: list[RaceResult], stage: int,
                               points: list[int], name: str, grouped: bool = False,
                               allow_partial: bool = False) -> list[PointsItem]:
        """Build PointsItem for each result.

        Validates the classification first (see ``validate_results``). A name
        that nobody has raises, so the caller aborts the round instead of
        silently dropping points. A known rider who isn't in the competition
        is skipped and noted in ``outsiders``.
        """
        self.validate_results(name, results, len(points), grouped=grouped, allow_partial=allow_partial)
        items: list[PointsItem] = []
        names: dict[int, str] = {}
        for result in results:
            self.logger.info(result.get_external_model())
            rider = self.get_rider_finder(competition).find(result.name)
            if rider is None:
                self.logger.warning("%s: %s isn't in %s", name, result.name, competition.code)
                self.outsiders.append(result.name)
                continue
            if rider.rider_id in names:
                raise IncompleteResultsException(
                    "{}: {} and {} are the same rider here. Nothing was written.".format(
                        name, names[rider.rider_id], result.name))
            names[rider.rider_id] = result.name
            items.append(PointsItem(rider.rider_id, stage, points[result.position - 1]))
        return items

    def get_teams_points(self, competition: Competition, team_riders: list[RaceResult],
                         allow_partial: bool = False) -> list[PointsItem]:
        """Points for every rider of the winning team, given some of them."""
        if not team_riders and allow_partial:
            self.logger.warning("No winning team for %s; skipping team points.", competition.code)
            return []
        finder = self.get_rider_finder(competition)
        teams = {rider.team for rider in (finder.find(result.name) for result in team_riders) if rider}
        if len(teams) != 1:
            raise IncompleteResultsException(
                "finalTeams: expected the riders of one team and got {}. Nothing was written.".format(
                    " and ".join(sorted(teams)) or "nothing"))
        return [PointsItem(rider.rider_id, 0, points_per_result.FINAL_TEAMS[0])
                for rider in finder.riders if rider.team in teams]

    def get_first_basque_points(self, competition: Competition, results: list[RaceResult]) -> list[PointsItem]:
        """The first one of the competition's riders."""
        for result in results:
            rider = self.get_rider_finder(competition).find(result.name)
            if rider and rider.country == "Basque Country":
                return [PointsItem(rider.rider_id, 0, points_per_result.FINAL_FIRST_BASQUE[0])]
        return []

    def get_rider_finder(self, competition: Competition) -> RiderFinder:
        if competition.code not in self.finders:
            self.finders[competition.code] = RiderFinder(
                self.riders_db.get_riders_by_competition(competition.code), self.riders_db.get_synonyms(),
                self.riders_db.get_all_rider_entities())
        return self.finders[competition.code]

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

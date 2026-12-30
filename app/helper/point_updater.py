from collections.abc import Sequence
from typing import Optional

from app.database import transaction
from app.database.repository.competition_repository import CompetitionRepository
from app.database.repository.exception import IncompleteResultsException, StageNotInCompetitionException
from app.database.repository.point_repository import PointRepository
from app.database.repository.rider_repository import RiderRepository
from app.model import Competition, StageType, RaceResult, PointsItem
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
               allow_partial: bool = False) -> dict:
        """Read, validate and write one stage's points as a single unit.

        Reading and validation happen first and touch no rows, so an
        unusable results page aborts before anything is written. The writes
        then run inside one transaction: either the points, the recomputed
        totals, the ideal team and last_stage all land, or none of them do.

        Re-running the same stage replaces its points instead of adding to
        them (see ``delete_points`` below), which makes a retry after a
        failed run safe.

        The most combative rider is the exception to all that: a stage never
        waits for them, and keeps the one it had if the source has none.

        Returns what the admin should know: ``notInCompetition``, the riders
        whose points go to nobody because they aren't in the competition;
        ``combative``, who got those points and in which stage; and
        ``withoutCombative``, the stages where nobody did, with the name if
        there is one that isn't of any rider of the competition.
        """
        self.outsiders = []
        competition: Competition = self.comp_db.get_competition(competition_code)
        if not competition.has_stage(stage):
            raise StageNotInCompetitionException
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
        elif stage_type == StageType.ONE_DAY:
            points = self.get_one_day_points(source, stage, allow_partial)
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
        combative, combative_riders, without_combative = self.get_combative_points(source, stage, is_ttt)
        mountain_stages = self.get_mountain_stages(source)
        self.logger.info("Writing %d points rows for %s stage %s (%s)",
                         len(points), competition.code, stage, stage_type.name)
        with transaction():
            # Serialize against a concurrent run on the same competition, so a
            # double-submit can't clear and re-insert the stage twice over.
            self.comp_db.lock_competition(competition.code)
            # Kept for when the source has nobody. In a race that no longer has one, they go with the rest.
            self.points_db.delete_points(competition.code, stage,
                                         combative=False if competition.rules.combative else None)
            for item in combative:
                self.points_db.delete_points(competition.code, item.stage, combative=True)
            self.points_db.add_points([*points, *combative], competition.code)
            if mountain_stages is not None:
                self.comp_db.set_mountain_stages(competition.code, mountain_stages)
            self.points_db.update_points(competition.code)
            self.update_ideal_team(competition)
            self.comp_db.points_changed(competition.code)
        return {
            "notInCompetition": list(dict.fromkeys(self.outsiders)),
            "combative": combative_riders,
            "withoutCombative": without_combative
        }

    def refresh(self, competition_code: str) -> None:
        competition = self.comp_db.get_competition(competition_code)
        with transaction():
            self.points_db.update_points(competition_code)
            self.update_ideal_team(competition)
            self.comp_db.points_changed(competition_code)

    def set_combative_rider(self, competition_code: str, stage: int, rider_id: Optional[int]) -> None:
        """By hand, or nobody with None. Only in a stage that is already scored."""
        points = self.comp_db.get_competition(competition_code).rules.combative
        if not points or stage not in self.points_db.get_combative_riders(competition_code):
            raise StageNotInCompetitionException
        with transaction():
            self.comp_db.lock_competition(competition_code)
            self.points_db.delete_points(competition_code, stage, combative=True)
            if rider_id is not None:
                self.points_db.add_points([PointsItem(rider_id, stage, points, combative=True)], competition_code)
            self.refresh(competition_code)

    def get_stage_points(self, source: ResultsSource, stage: int, allow_partial: bool = False) -> list[PointsItem]:
        return [*self.get_last_stage_points(source, stage, allow_partial),
                *self.get_overall_points(source, stage, allow_partial)]

    def get_last_stage_points(self, source: ResultsSource, stage: int,
                              allow_partial: bool = False) -> list[PointsItem]:
        """Without the overall, which scores with the final classifications."""
        points = source.competition.rules.stage
        return self.get_points_for_results(
            source.competition, source.stage(stage)[:len(points)], stage, points, "stage",
            allow_partial=allow_partial)

    def get_one_day_points(self, source: ResultsSource, stage: int, allow_partial: bool = False) -> list[PointsItem]:
        return [*self.get_last_stage_points(source, stage, allow_partial),
                *self.get_first_basque_points(source.competition, source.stage(stage), stage)]

    def get_overall_points(self, source: ResultsSource, stage: int, allow_partial: bool = False) -> list[PointsItem]:
        points = source.competition.rules.overall
        return self.get_points_for_results(
            source.competition, source.overall(stage)[:len(points)], stage, points, "stageGc",
            allow_partial=allow_partial)

    def get_stage_ttt_points(self, source: ResultsSource, stage: int,
                             allow_partial: bool = False) -> list[PointsItem]:
        points = source.competition.rules.team_time_trial
        best_teams = [rider for rider in source.team_time_trial(stage) if rider.position <= len(points)]
        # Grouped: every rider of a team shares that team's stage position, so
        # positions repeat by design.
        stage_points = self.get_points_for_results(
            source.competition, best_teams, stage, points, "stageTtt", grouped=True, allow_partial=allow_partial)
        return [*stage_points, *self.get_overall_points(source, stage, allow_partial)]

    def get_gc_points(self, source: ResultsSource, stage: int, allow_partial: bool = False) -> list[PointsItem]:
        rules = source.competition.rules
        overall = source.final_overall()
        items: list[PointsItem] = []
        for name, results, points in (
                ("finalGc", overall, rules.final_overall),
                ("finalGreen", source.final_points(), [rules.final_points]),
                ("finalYouth", source.final_youth(), [rules.final_youth]),
                ("finalKom", source.final_mountains(), [rules.final_mountains])):
            items += self.get_points_for_results(
                source.competition, results[:len(points)], stage, points, name, allow_partial=allow_partial)
        items += self.get_teams_points(source.competition, source.final_team(), allow_partial)
        items += self.get_first_basque_points(source.competition, overall, stage)
        items += self.get_last_rider_points(source.competition, overall)
        return items

    def get_combative_points(self, source: ResultsSource, stage: int,
                             is_ttt: bool) -> tuple[list[PointsItem], list[dict], list[dict]]:
        """For the most combative rider of this stage, and of the earlier ones that have nobody yet.

        The points, who gets them, and the stages where that isn't known.
        """
        competition = source.competition
        if not competition.rules.combative:
            return [], [], []
        known = self.points_db.get_combative_riders(competition.code)
        wanted = {scored for scored, rider_id in known.items() if rider_id is None}
        if stage != 0:
            wanted.add(stage)
        if is_ttt:
            wanted.discard(stage)

        points, riders, missing = [], [], []
        for each in sorted(wanted):
            name = rider = None
            try:
                result = source.combative(each)
                if result is None:
                    continue
                name = result.name
                rider = self.get_rider_finder(competition).find(name)
                if rider is None and each != stage:
                    # Known, but not in the competition: nobody gets those
                    # points, and it isn't worth saying after every stage.
                    continue
            except Exception:  # noqa: BLE001 - whatever it is, it isn't worth a stage
                self.logger.warning("No combative rider for %s stage %s", competition.code, each, exc_info=True)
            if rider is not None:
                points.append(PointsItem(rider.rider_id, each, competition.rules.combative, combative=True))
                riders.append({"stage": each, "rider": rider.name})
            elif known.get(each) is None:
                missing.append({"stage": each, "name": name})
        return points, riders, missing

    def get_mountain_stages(self, source: ResultsSource) -> Optional[list[int]]:
        """Read once, with the first stage. They only decide a jersey, so they can wait for the next one too."""
        competition = source.competition
        if not competition.rules.jerseys or competition.mountain_stages is not None:
            return None
        try:
            return source.wikipedia.mountain_stages()
        except Exception:  # noqa: BLE001 - as above
            self.logger.warning("No mountain stages for %s", competition.code, exc_info=True)
            return None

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
                               points: Sequence[int], name: str, grouped: bool = False,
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
        return [PointsItem(rider.rider_id, 0, competition.rules.final_team)
                for rider in finder.riders if rider.team in teams]

    def get_first_basque_points(self, competition: Competition, results: list[RaceResult],
                                stage: int) -> list[PointsItem]:
        """The first one of the competition's riders."""
        if not competition.rules.first_basque:
            return []
        for result in results:
            rider = self.get_rider_finder(competition).find(result.name)
            if rider and rider.country == "Basque Country":
                return [PointsItem(rider.rider_id, stage, competition.rules.first_basque)]
        return []

    def get_last_rider_points(self, competition: Competition, overall: list[RaceResult]) -> list[PointsItem]:
        """The last one of the race: if they aren't in the competition, nobody gets them."""
        if not competition.rules.last_rider or not overall:
            return []
        rider = self.get_rider_finder(competition).find(overall[-1].name)
        if rider is None:
            self.outsiders.append(overall[-1].name)
            return []
        return [PointsItem(rider.rider_id, 0, competition.rules.last_rider)]

    def get_rider_finder(self, competition: Competition) -> RiderFinder:
        if competition.code not in self.finders:
            self.finders[competition.code] = RiderFinder(
                self.riders_db.get_riders_by_competition(competition.code), self.riders_db.get_synonyms(),
                self.riders_db.get_all_rider_entities())
        return self.finders[competition.code]

    def update_ideal_team(self, competition: Competition) -> None:
        riders = self.riders_db.get_riders_by_competition(competition.code)
        ideal_riders = fetch_ideal_team(riders, len(riders), max_items=competition.rules.team_size,
                                        max_weight=competition.rules.budget * 10)
        self.riders_db.unset_ideal_riders(competition.code)
        self.riders_db.set_ideal_riders(ideal_riders, competition.code)

    @staticmethod
    def get_stage_type(competition: Competition, stage: int, is_ttt: bool) -> StageType:
        if competition.one_day:
            return StageType.ONE_DAY
        elif is_ttt:
            return StageType.TTT
        elif stage == 0:
            return StageType.GC
        elif stage == competition.number_of_stages:
            return StageType.LAST
        else:
            return StageType.NORMAL

"""PointUpdater: stage classification, result validation and the write guard.

PointUpdater() constructs three repositories, each of which opens a database
connection, so the ``updater`` fixture replaces those classes, and the site the
results come from, with autospec mocks. Autospec means a test that calls a
misspelled or removed method fails instead of silently passing.
"""
from unittest.mock import call, create_autospec

import pytest

from app.common.rules import COMBATIVE, FEATURES, GRAND_TOUR, ONE_DAY, ONE_WEEK, RULES
from app.database.repository.exception import IncompleteResultsException, RiderNotFoundException, \
    StageNotInCompetitionException
from app.helper import point_updater as module
from app.helper.point_updater import PointUpdater
from app.model import Competition, RaceResult, Rider, StageType
from app.results import ResultsSource
from app.results.wikipedia import Wikipedia

REPOSITORIES = ["PointRepository", "CompetitionRepository", "RiderRepository"]
TOUR = RULES[GRAND_TOUR]
OUTSIDER = "Late REPLACEMENT"  # rides the race, but isn't in the game's


@pytest.fixture
def source(competition):
    source = create_autospec(ResultsSource, instance=True)
    source.competition = competition
    source.wikipedia = create_autospec(Wikipedia, instance=True)
    source.wikipedia.mountain_stages.return_value = [3, 6]
    return source


@pytest.fixture
def updater(mocker, competition, source):
    """The game's riders are "Rider 0" to "Rider 29", with ids from 100, in teams of 8."""
    for name in REPOSITORIES:
        mocker.patch.object(module, name, autospec=True)
    mocker.patch.object(module, "results_source", autospec=True, return_value=source)
    updater = PointUpdater()
    updater.comp_db.get_competition.return_value = competition
    updater.riders_db.get_synonyms.return_value = {}
    riders = [
        Rider(100 + i, "Rider {}".format(i), "Team {}".format(i // 8), 1, 0, i,
              "Basque Country" if i in (5, 9) else "Spain", "", "", rider_name_id=i) for i in range(30)]
    updater.riders_db.get_riders_by_competition.return_value = riders
    updater.riders_db.get_all_rider_entities.return_value = [
        *riders, Rider(200, OUTSIDER, None, None, None, None, "Basque Country", "", "", rider_name_id=200)]
    return updater


def assert_nothing_written(updater, competition):
    """Only the competition lookup may have run; no repository write did."""
    assert updater.comp_db.method_calls == [call.get_competition(competition.code)]
    assert updater.points_db.method_calls == []
    assert updater.riders_db.method_calls == []


def points_of(items):
    return [(item.rider_id, item.points) for item in items]


# ---- get_stage_type -------------------------------------------------------

@pytest.mark.parametrize("stage, is_ttt, expected", [
    (5, False, StageType.NORMAL),
    (21, False, StageType.LAST),   # competition fixture has 21 stages
    (0, False, StageType.GC),      # stage 0 is the final classifications
    (4, True, StageType.TTT),
    (21, True, StageType.TTT),     # TTT wins over "last stage"
])
def test_get_stage_type(competition, stage, is_ttt, expected):
    assert PointUpdater.get_stage_type(competition, stage, is_ttt) == expected


# ---- validate_results -----------------------------------------------------

def test_validate_accepts_complete_results(updater, results):
    updater.validate_results("stage", results(1, 2, 3), expected=3)


def test_validate_rejects_short_results_unless_partial_allowed(updater, results):
    with pytest.raises(IncompleteResultsException, match="fewer positions"):
        updater.validate_results("stage", results(1, 2), expected=3)
    updater.validate_results("stage", results(1, 2), expected=3, allow_partial=True)


def test_validate_rejects_empty_results_unless_partial_allowed(updater, results):
    with pytest.raises(IncompleteResultsException, match="nothing found"):
        updater.validate_results("stage", results(), expected=3)
    updater.validate_results("stage", results(), expected=3, allow_partial=True)


@pytest.mark.parametrize("positions, problem", [
    ((1, 2, 2), "not a clean"),        # duplicate: two tables merged
    ((1, 2, 4), "not a clean"),        # gap
    ((1, 2, 999), "not a clean"),      # non-numeric rank sentinel
    ((1, 2, 3, 4), "more positions"),  # more rows than points slots
])
@pytest.mark.parametrize("allow_partial", [False, True])
def test_validate_rejects_dirty_results_even_when_partial_allowed(updater, results, positions,
                                                                  problem, allow_partial):
    with pytest.raises(IncompleteResultsException, match=problem):
        updater.validate_results("stage", results(*positions), expected=3, allow_partial=allow_partial)


def test_validate_grouped_allows_shared_positions_but_not_gaps(updater, results):
    updater.validate_results("stageTtt", results(1, 1, 2, 2, 3, 3), expected=3, grouped=True)
    with pytest.raises(IncompleteResultsException, match="not a clean"):
        updater.validate_results("stageTtt", results(1, 1, 3, 3), expected=3, grouped=True)


# ---- update ---------------------------------------------------------------

def test_update_without_results_raises_and_writes_nothing(updater, competition, source):
    source.stage.return_value = []
    source.overall.return_value = []

    with pytest.raises(IncompleteResultsException, match="nothing found"):
        updater.update(competition.code, 5, is_ttt=False, use_alternate_source=False)

    assert_nothing_written(updater, competition)


def test_update_of_a_race_that_is_not_over_writes_nothing_even_when_partial_is_allowed(
        updater, competition, source):
    source.stage.side_effect = IncompleteResultsException("it isn't over yet")

    with pytest.raises(IncompleteResultsException, match="isn't over yet"):
        updater.update(competition.code, 5, is_ttt=False, use_alternate_source=False, allow_partial=True)

    assert_nothing_written(updater, competition)


def test_update_without_results_and_partial_allowed_refuses_to_clear_the_stage(updater, competition, source):
    # allow_partial lets every empty classification through validation, so
    # this is the only path that reaches update()'s own "no points" guard.
    # Without it the transaction would delete the stage and insert nothing.
    source.stage.return_value = []
    source.overall.return_value = []

    with pytest.raises(IncompleteResultsException, match="refusing to clear"):
        updater.update(competition.code, 5, is_ttt=False, use_alternate_source=False, allow_partial=True)

    assert_nothing_written(updater, competition)


@pytest.mark.parametrize("alternate", [False, True])
def test_update_reads_from_the_chosen_source(updater, competition, source, results, alternate):
    source.stage.return_value = results(*range(1, 26))
    source.overall.return_value = results(*range(1, 11))

    updater.update(competition.code, 5, is_ttt=False, use_alternate_source=alternate)

    module.results_source.assert_called_once_with(competition, alternate)


def test_update_writes_in_order_inside_one_unit(updater, competition, source, results, mocker):
    # The sources give whole classifications: only the first ones score.
    source.stage.return_value = results(*range(1, len(TOUR.stage) + 5))
    source.overall.return_value = results(*range(1, len(TOUR.overall) + 5))

    writes = mocker.Mock()
    writes.attach_mock(updater.comp_db, "comp")
    writes.attach_mock(updater.points_db, "points")
    writes.attach_mock(updater.riders_db, "riders")

    updater.update(competition.code, 5, is_ttt=False, use_alternate_source=False)

    code = competition.code
    write_calls = [c for c in writes.mock_calls if not c[0].split(".")[-1].startswith("get_")]
    assert [c[0] for c in write_calls] == [
        "comp.lock_competition", "points.delete_points", "points.add_points",
        "comp.set_mountain_stages", "points.update_points",
        "riders.unset_ideal_riders", "riders.set_ideal_riders", "comp.points_changed",
    ]
    # delete-before-add on the same stage is what makes a re-run replace
    # points instead of doubling them. This race has no most combative rider
    # to keep, so all the points go.
    assert write_calls[1] == call.points.delete_points(code, 5, combative=None)
    added = write_calls[2].args[0]
    assert points_of(added) == [*((100 + i, points) for i, points in enumerate(TOUR.stage)),
                                *((100 + i, points) for i, points in enumerate(TOUR.overall))]


def test_update_tells_who_scored_without_being_in_the_competition(updater, competition, source, results):
    first, second, *others = results(*range(1, 30))
    source.stage.return_value = [first, RaceResult(OUTSIDER, "Team", 2), *others]
    source.overall.return_value = [RaceResult(OUTSIDER, "Team", 1), second, *others]

    assert updater.update(competition.code, 5, is_ttt=False, use_alternate_source=False)["notInCompetition"] == [OUTSIDER]

    # Nobody gets those points: the others keep the ones of their position.
    added = points_of(updater.points_db.add_points.call_args.args[0])
    assert added[:2] == [(100, TOUR.stage[0]), (102, TOUR.stage[2])]
    assert len(added) == len(TOUR.stage) + len(TOUR.overall) - 2

    # And the next update starts from scratch.
    source.stage.return_value = source.overall.return_value = results(*range(1, 30))
    assert updater.update(competition.code, 6, is_ttt=False, use_alternate_source=False)["notInCompetition"] == []


# ---- each kind of stage ---------------------------------------------------

def test_last_stage_scores_without_the_overall(updater, source, results):
    source.stage.return_value = results(*range(1, 26))

    assert len(updater.get_last_stage_points(source, 21)) == len(TOUR.stage)
    source.overall.assert_not_called()


def test_team_time_trial_gives_the_team_position_to_all_its_riders(updater, source, results):
    source.team_time_trial.return_value = results(1, 1, 2, 2, 3, 3, 4, 4)
    source.overall.return_value = results(*range(1, 11))

    items = updater.get_stage_ttt_points(source, 1)

    first, second, third = TOUR.team_time_trial
    assert points_of(items)[:-len(TOUR.overall)] == [
        (100, first), (101, first), (102, second), (103, second), (104, third), (105, third)]


def test_final_classifications(updater, source, results):
    def only(number):
        return [RaceResult("Rider {}".format(number), "Team", 1), RaceResult("Rider 0", "Team", 2)]

    source.final_overall.return_value = results(*range(1, 29))
    source.final_points.return_value = only(1)
    source.final_youth.return_value = only(2)
    source.final_mountains.return_value = only(3)
    source.final_team.return_value = only(7)[:1]  # of Team 0: riders 0 to 7

    items = points_of(updater.get_gc_points(source, 0))

    assert items == [
        *((100 + i, points) for i, points in enumerate(TOUR.final_overall)),
        (101, TOUR.final_points), (102, TOUR.final_youth),
        (103, TOUR.final_mountains),
        *((100 + i, TOUR.final_team) for i in range(8)),
        (105, TOUR.first_basque),  # and not the other one, who is 10th
    ]


def test_the_bonuses_skip_who_is_not_in_the_competition(updater, competition):
    names = [RaceResult(name, "", 1) for name in (OUTSIDER, "Rider 5", "Rider 9")]

    assert points_of(updater.get_first_basque_points(competition, names, 0)) == [
        (105, TOUR.first_basque)]
    assert [i.rider_id for i in updater.get_teams_points(competition, names[:2])] == list(range(100, 108))


@pytest.mark.parametrize("riders, problem", [((), "got nothing"), ((1, 9), "got Team 0 and Team 1")])
def test_winning_team_has_to_be_one(updater, competition, riders, problem):
    team = [RaceResult("Rider {}".format(i), "", 1) for i in riders]
    with pytest.raises(IncompleteResultsException, match=problem):
        updater.get_teams_points(competition, team)


# ---- each kind of race ----------------------------------------------------

@pytest.fixture
def start(updater, source):
    """start(ONE_WEEK): the race everything else is about."""
    def start(kind, **details):
        race = Competition("Race", 2027, "STARTED", "race_2027", 1 if kind == ONE_DAY else 6, "R", "",
                           kind=kind, **details)
        source.competition = updater.comp_db.get_competition.return_value = race
        updater.points_db.get_combative_riders.return_value = {}
        source.combative.return_value = None
        return race
    return start


def written(updater):
    """[(rider, stage, points, combative)] of the last update."""
    return [(item.rider_id, item.stage, item.points, item.combative)
            for item in updater.points_db.add_points.call_args.args[0]]


def test_a_one_day_race_is_its_result_and_the_first_basque(updater, start, source, results):
    race = start(ONE_DAY)
    source.stage.return_value = results(*range(1, 31))

    report = updater.update(race.code, 1, is_ttt=False, use_alternate_source=False)

    rules = RULES[ONE_DAY]
    assert written(updater) == [*((100 + i, 1, points, False) for i, points in enumerate(rules.stage)),
                                (105, 1, rules.first_basque, False)]
    assert report == {"notInCompetition": [], "combative": [], "withoutCombative": []}
    for read in (source.overall, source.final_overall, source.combative, source.wikipedia.mountain_stages):
        read.assert_not_called()


@pytest.mark.parametrize("kind, stage", [(ONE_DAY, 0), (ONE_DAY, 2), (ONE_WEEK, 7), (GRAND_TOUR, 7)])
def test_a_stage_the_race_does_not_have_is_refused(updater, start, source, kind, stage):
    race = start(kind)
    with pytest.raises(StageNotInCompetitionException):
        updater.update(race.code, stage, is_ttt=False, use_alternate_source=False)
    assert_nothing_written(updater, race)
    module.results_source.assert_not_called()


def test_a_one_week_race_scores_with_its_own_tables(updater, start, source, results):
    race = start(ONE_WEEK)
    source.stage.return_value = source.overall.return_value = results(*range(1, 29))
    rules = RULES[ONE_WEEK]

    updater.update(race.code, 5, is_ttt=False, use_alternate_source=False)
    assert [points for _, _, points, _ in written(updater)] == [*rules.stage, *rules.overall]

    updater.update(race.code, 6, is_ttt=False, use_alternate_source=False)  # the last one
    assert [points for _, _, points, _ in written(updater)] == [*rules.stage]


def test_the_ideal_team_has_the_size_and_the_budget_of_the_race(updater, start, mocker):
    ideal = mocker.patch.object(module, "fetch_ideal_team", autospec=True)
    for kind, size, budget in ((GRAND_TOUR, 12, 1500), (ONE_WEEK, 8, 1000), (ONE_DAY, 8, 1000)):
        updater.refresh(start(kind).code)
        assert ideal.call_args.kwargs == {"max_items": size, "max_weight": budget}


def test_the_last_rider_of_the_final_overall_scores(updater, start, source, results):
    race = start(ONE_WEEK)
    assert [(i.rider_id, i.stage, i.points) for i in updater.get_last_rider_points(race, results(*range(1, 29)))] == [
        (127, 0, 25)]
    # Nobody inherits them.
    assert updater.get_last_rider_points(race, [*results(1), RaceResult(OUTSIDER, "", 2)]) == []
    assert updater.outsiders == [OUTSIDER]
    assert updater.get_last_rider_points(start(GRAND_TOUR, features=[]), results(1)) == []


@pytest.mark.parametrize("kind", [GRAND_TOUR, ONE_WEEK, ONE_DAY])
def test_a_race_with_no_features_scores_only_its_results(updater, start, source, score, results, kind):
    race = start(kind, features=[])
    rules = RULES[kind]
    score(race, 1)
    assert [points for _, _, points, _ in written(updater)] == [*rules.stage, *rules.overall]
    source.wikipedia.mountain_stages.assert_not_called()  # only for a jersey
    assert updater.get_first_basque_points(race, results(*range(1, 11)), 1) == []


# ---- the most combative rider ---------------------------------------------

@pytest.fixture
def score(updater, source, results):
    def score(race, stage, is_ttt=False):
        source.stage.return_value = source.overall.return_value = results(*range(1, 29))
        source.team_time_trial.return_value = results(1, 2, 3)
        return updater.update(race.code, stage, is_ttt=is_ttt, use_alternate_source=False)
    return score


def awards(**riders):
    """What a source answers: awards(s2="Rider 4", s3=None); it doesn't know the others yet."""
    def combative(stage):
        if "s{}".format(stage) not in riders:
            raise IncompleteResultsException("not yet")
        name = riders["s{}".format(stage)]
        return None if name is None else RaceResult(name, "", 1)
    return combative


@pytest.mark.parametrize("kind, points", [(GRAND_TOUR, 25), (ONE_WEEK, 15)])
def test_the_most_combative_rider_scores(updater, start, source, score, kind, points):
    race = start(kind)
    source.combative.side_effect = awards(s2="Rider 27")

    report = score(race, 2)

    assert written(updater)[-1] == (127, 2, points, True)
    assert (report["combative"], report["withoutCombative"]) == ([{"stage": 2, "rider": "Rider 27"}], [])


def test_each_stage_fills_in_the_ones_that_were_waiting(updater, start, source, score):
    race = start(GRAND_TOUR)
    updater.points_db.get_combative_riders.return_value = {1: 101, 2: None, 3: None, 4: None}
    source.combative.side_effect = awards(s1="Rider 9", s2="Rider 22", s3=None, s5="Rider 25")

    report = score(race, 5)

    # The first stage already had one, and in the third there was no award.
    assert [item for item in written(updater) if item[3]] == [(122, 2, 25, True), (125, 5, 25, True)]
    assert report["withoutCombative"] == [{"stage": 4, "name": None}]
    # Only the ones that are found replace what there was.
    assert updater.points_db.delete_points.call_args_list == [
        call(race.code, 5, combative=False), call(race.code, 2, combative=True), call(race.code, 5, combative=True)]


def test_scoring_a_stage_again_keeps_its_rider_if_nobody_knows_better(updater, start, source, score):
    race = start(GRAND_TOUR)
    updater.points_db.get_combative_riders.return_value = {2: 101}
    source.combative.side_effect = awards()

    report = score(race, 2)

    updater.points_db.delete_points.assert_called_once_with(race.code, 2, combative=False)
    assert not any(item[3] for item in written(updater))
    assert (report["combative"], report["withoutCombative"]) == ([], [])


@pytest.mark.parametrize("name", [OUTSIDER, "Nobody KNOWN"])
def test_a_combative_rider_the_game_does_not_have_is_reported(updater, start, source, score, name):
    source.combative.side_effect = awards(s2=name)
    report = score(start(GRAND_TOUR), 2)
    assert (report["combative"], report["withoutCombative"]) == ([], [{"stage": 2, "name": name}])


def test_a_combative_rider_out_of_the_competition_is_reported_only_with_the_stage(updater, start, source, score):
    race = start(GRAND_TOUR)
    updater.points_db.get_combative_riders.return_value = {1: None, 2: None}
    source.combative.side_effect = awards(s1=OUTSIDER, s2="Nobody KNOWN", s3=None)
    # A synonym can still fix the second one.
    assert score(race, 3)["withoutCombative"] == [{"stage": 2, "name": "Nobody KNOWN"}]


def test_whatever_happens_with_the_combative_rider_the_stage_is_scored(updater, start, source, score):
    source.combative.side_effect = source.wikipedia.mountain_stages.side_effect = KeyError("they changed the page")
    race = start(GRAND_TOUR)

    score(race, 2)

    assert len(written(updater)) == len(TOUR.stage) + len(TOUR.overall)
    updater.comp_db.set_mountain_stages.assert_not_called()


def test_a_team_time_trial_has_no_combative_rider(updater, start, source, score):
    source.combative.side_effect = awards()
    assert score(start(GRAND_TOUR), 1, is_ttt=True)["withoutCombative"] == []
    source.combative.assert_not_called()


def test_the_final_classifications_fill_in_the_last_combative_riders(updater, start, source):
    race = start(GRAND_TOUR)
    updater.points_db.get_combative_riders.return_value = {5: 101, 6: None}
    source.combative.side_effect = awards(s6="Rider 3")
    points, riders, missing = updater.get_combative_points(source, 0, is_ttt=False)
    assert [(item.rider_id, item.stage) for item in points] == [(103, 6)]
    assert missing == []


def test_a_race_without_a_most_combative_rider_gives_no_points_and_loses_the_ones_it_had(
        updater, start, source, score):
    race = start(GRAND_TOUR, features=[feature for feature in FEATURES if feature != COMBATIVE])
    updater.points_db.get_combative_riders.return_value = {2: 101}
    source.combative.side_effect = awards(s2="Rider 27")
    score(race, 2)
    assert not any(item[3] for item in written(updater))
    updater.points_db.delete_points.assert_called_once_with(race.code, 2, combative=None)
    source.combative.assert_not_called()
    with pytest.raises(StageNotInCompetitionException):
        updater.set_combative_rider(race.code, 2, 101)


def test_the_combative_rider_can_be_said_by_hand(updater, start, mocker):
    race = start(ONE_WEEK)
    updater.points_db.get_combative_riders.return_value = {2: None, 3: 101}

    updater.set_combative_rider(race.code, 3, 107)
    updater.points_db.delete_points.assert_called_once_with(race.code, 3, combative=True)
    assert written(updater) == [(107, 3, 15, True)]
    updater.points_db.update_points.assert_called_once_with(race.code)

    updater.points_db.add_points.reset_mock()
    updater.set_combative_rider(race.code, 3, None)
    updater.points_db.add_points.assert_not_called()
    assert updater.points_db.delete_points.call_count == 2


@pytest.mark.parametrize("kind, stage", [(GRAND_TOUR, 4), (GRAND_TOUR, 0), (ONE_DAY, 1)])
def test_only_a_scored_stage_can_have_a_combative_rider(updater, start, kind, stage):
    race = start(kind)
    updater.points_db.get_combative_riders.return_value = {1: None, 3: None}
    with pytest.raises(StageNotInCompetitionException):
        updater.set_combative_rider(race.code, stage, 107)
    updater.points_db.delete_points.assert_not_called()


@pytest.mark.parametrize("known, saved", [(None, True), ([], False), ([5], False)])
def test_the_mountain_stages_are_read_once(updater, start, source, score, known, saved):
    race = start(GRAND_TOUR, mountain_stages=known)
    score(race, 1)
    assert updater.comp_db.set_mountain_stages.call_args_list == ([call(race.code, [3, 6])] if saved else [])


# ---- get_points_for_results ----------------------------------------------

def test_points_follow_position(updater, competition, results):
    items = updater.get_points_for_results(competition, results(1, 2, 3), 7, [50, 25, 5], "stage")

    assert [(i.rider_id, i.stage, i.points) for i in items] == [(100, 7, 50), (101, 7, 25), (102, 7, 5)]
    updater.riders_db.get_riders_by_competition.assert_called_once()  # one query for all of them


def test_unknown_rider_aborts_instead_of_dropping_points(updater, competition):
    results = [RaceResult("Rider 0", "Team", 1), RaceResult("Nobody KNOWN", "Team", 2)]
    with pytest.raises(RiderNotFoundException, match="Nobody KNOWN"):
        updater.get_points_for_results(competition, results, 7, [50, 25], "stage")


def test_two_names_of_the_same_rider_abort_instead_of_scoring_twice(updater, competition):
    results = [RaceResult("Rider 4", "Team", 1), RaceResult("4 RIDER", "Team", 2)]
    with pytest.raises(IncompleteResultsException, match="Rider 4 and 4 RIDER are the same rider"):
        updater.get_points_for_results(competition, results, 7, [50, 25], "stage")

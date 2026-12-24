"""PointUpdater: stage classification, result validation and the write guard.

PointUpdater() constructs three repositories, each of which opens a database
connection, so the ``updater`` fixture replaces those classes, and the site the
results come from, with autospec mocks. Autospec means a test that calls a
misspelled or removed method fails instead of silently passing.
"""
from unittest.mock import call, create_autospec

import pytest

from app.common import points_per_result
from app.database.repository.exception import IncompleteResultsException, RiderNotFoundException
from app.helper import point_updater as module
from app.helper.point_updater import PointUpdater
from app.model import RaceResult, Rider, StageType
from app.results import ResultsSource

REPOSITORIES = ["PointRepository", "CompetitionRepository", "RiderRepository"]
OUTSIDER = "Late REPLACEMENT"  # rides the race, but isn't in the game's


@pytest.fixture
def source(competition):
    source = create_autospec(ResultsSource, instance=True)
    source.competition = competition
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
    source.stage.return_value = results(*range(1, len(points_per_result.STAGE_NORMAL) + 5))
    source.overall.return_value = results(*range(1, len(points_per_result.STAGE_GC) + 5))

    writes = mocker.Mock()
    writes.attach_mock(updater.comp_db, "comp")
    writes.attach_mock(updater.points_db, "points")
    writes.attach_mock(updater.riders_db, "riders")

    updater.update(competition.code, 5, is_ttt=False, use_alternate_source=False)

    code = competition.code
    write_calls = [c for c in writes.mock_calls if not c[0].split(".")[-1].startswith("get_")]
    assert [c[0] for c in write_calls] == [
        "comp.lock_competition", "points.delete_points", "points.add_points",
        "comp.set_last_stage", "points.update_points",
        "riders.unset_ideal_riders", "riders.set_ideal_riders",
    ]
    # delete-before-add on the same stage is what makes a re-run replace
    # points instead of doubling them.
    assert write_calls[1] == call.points.delete_points(code, 5)
    added = write_calls[2].args[0]
    assert points_of(added) == [*((100 + i, points) for i, points in enumerate(points_per_result.STAGE_NORMAL)),
                                *((100 + i, points) for i, points in enumerate(points_per_result.STAGE_GC))]


def test_update_tells_who_scored_without_being_in_the_competition(updater, competition, source, results):
    first, second, *others = results(*range(1, 30))
    source.stage.return_value = [first, RaceResult(OUTSIDER, "Team", 2), *others]
    source.overall.return_value = [RaceResult(OUTSIDER, "Team", 1), second, *others]

    assert updater.update(competition.code, 5, is_ttt=False, use_alternate_source=False) == [OUTSIDER]

    # Nobody gets those points: the others keep the ones of their position.
    added = points_of(updater.points_db.add_points.call_args.args[0])
    assert added[:2] == [(100, points_per_result.STAGE_NORMAL[0]), (102, points_per_result.STAGE_NORMAL[2])]
    assert len(added) == len(points_per_result.STAGE_NORMAL) + len(points_per_result.STAGE_GC) - 2

    # And the next update starts from scratch.
    source.stage.return_value = source.overall.return_value = results(*range(1, 30))
    assert updater.update(competition.code, 6, is_ttt=False, use_alternate_source=False) == []


# ---- each kind of stage ---------------------------------------------------

def test_last_stage_scores_without_the_overall(updater, source, results):
    source.stage.return_value = results(*range(1, 26))

    assert len(updater.get_last_stage_points(source, 21)) == len(points_per_result.STAGE_NORMAL)
    source.overall.assert_not_called()


def test_team_time_trial_gives_the_team_position_to_all_its_riders(updater, source, results):
    source.team_time_trial.return_value = results(1, 1, 2, 2, 3, 3, 4, 4)
    source.overall.return_value = results(*range(1, 11))

    items = updater.get_stage_ttt_points(source, 1)

    first, second, third = points_per_result.STAGE_TTT
    assert points_of(items)[:-len(points_per_result.STAGE_GC)] == [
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
        *((100 + i, points) for i, points in enumerate(points_per_result.FINAL_GC)),
        (101, points_per_result.FINAL_GREEN[0]), (102, points_per_result.FINAL_YOUTH[0]),
        (103, points_per_result.FINAL_KOM[0]),
        *((100 + i, points_per_result.FINAL_TEAMS[0]) for i in range(8)),
        (105, points_per_result.FINAL_FIRST_BASQUE[0]),  # and not the other one, who is 10th
    ]


def test_the_bonuses_skip_who_is_not_in_the_competition(updater, competition):
    names = [RaceResult(name, "", 1) for name in (OUTSIDER, "Rider 5", "Rider 9")]

    assert points_of(updater.get_first_basque_points(competition, names)) == [
        (105, points_per_result.FINAL_FIRST_BASQUE[0])]
    assert [i.rider_id for i in updater.get_teams_points(competition, names[:2])] == list(range(100, 108))


@pytest.mark.parametrize("riders, problem", [((), "got nothing"), ((1, 9), "got Team 0 and Team 1")])
def test_winning_team_has_to_be_one(updater, competition, riders, problem):
    team = [RaceResult("Rider {}".format(i), "", 1) for i in riders]
    with pytest.raises(IncompleteResultsException, match=problem):
        updater.get_teams_points(competition, team)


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

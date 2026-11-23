"""PointUpdater: stage classification, result validation and the write guard.

PointUpdater() constructs six repositories, each of which opens a database
connection, so the ``updater`` fixture replaces those classes with autospec
mocks. Autospec means a test that calls a misspelled or removed repository
method fails instead of silently passing.
"""
from unittest.mock import call

import pytest

from app.common import points_per_result
from app.database.repository.exception import IncompleteResultsException, RiderNotFoundException
from app.helper import point_updater as module
from app.helper.point_updater import PointUpdater
from app.model import PCSRaceResult, StageType

REPOSITORIES = ["PointRepository", "PCSRepositoryCustom", "PCSRepository",
                "CompetitionRepository", "RiderRepository", "TeamRepository"]


@pytest.fixture
def updater(mocker):
    for name in REPOSITORIES:
        mocker.patch.object(module, name, autospec=True)
    return PointUpdater()


def assert_nothing_written(updater, competition):
    """Only the competition lookup may have run; no repository write did."""
    assert updater.comp_db.method_calls == [call.get_competition(competition.code)]
    assert updater.points_db.method_calls == []
    assert updater.riders_db.method_calls == []
    assert updater.teams_db.method_calls == []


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
    with pytest.raises(IncompleteResultsException, match="nothing scraped"):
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

def test_update_with_empty_scrape_raises_and_writes_nothing(updater, competition):
    updater.comp_db.get_competition.return_value = competition
    updater.results_db.get_stage_results.return_value = []
    updater.results_db.get_stage_gc_results.return_value = []

    with pytest.raises(IncompleteResultsException, match="nothing scraped"):
        updater.update(competition.code, 5, is_ttt=False, use_alternate_source=False)

    assert_nothing_written(updater, competition)


def test_update_with_empty_scrape_and_partial_allowed_refuses_to_clear_the_stage(updater, competition):
    # allow_partial lets every empty classification through validation, so
    # this is the only path that reaches update()'s own "no points" guard.
    # Without it the transaction would delete the stage and insert nothing.
    updater.comp_db.get_competition.return_value = competition
    updater.results_db.get_stage_results.return_value = []
    updater.results_db.get_stage_gc_results.return_value = []

    with pytest.raises(IncompleteResultsException, match="refusing to clear"):
        updater.update(competition.code, 5, is_ttt=False, use_alternate_source=False, allow_partial=True)

    assert_nothing_written(updater, competition)


def test_update_writes_in_order_inside_one_unit(updater, competition, results, mocker):
    stage = results(*range(1, len(points_per_result.STAGE_NORMAL) + 1))
    gc = results(*range(1, len(points_per_result.STAGE_GC) + 1))
    updater.comp_db.get_competition.return_value = competition
    updater.results_db.get_stage_results.return_value = stage
    updater.results_db.get_stage_gc_results.return_value = gc
    updater.riders_db.get_rider_ids_from_names.side_effect = \
        lambda names: {name: 100 + i for i, name in enumerate(names)}
    updater.riders_db.get_riders_by_competition.return_value = []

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
    assert len(added) == len(stage) + len(gc)
    assert sum(p.points for p in added) == sum(points_per_result.STAGE_NORMAL) + sum(points_per_result.STAGE_GC)
    updater.alternate_results_db.get_stage_results.assert_not_called()


# ---- get_points_for_results ----------------------------------------------

def test_points_follow_position(updater, results):
    updater.riders_db.get_rider_ids_from_names.return_value = {"Rider 0": 10, "Rider 1": 11, "Rider 2": 12}

    items = updater.get_points_for_results(results(1, 2, 3), 7, [50, 25, 5], "stage")

    assert [(i.rider_id, i.stage, i.points) for i in items] == [(10, 7, 50), (11, 7, 25), (12, 7, 5)]
    updater.riders_db.get_rider_ids_from_names.assert_called_once()  # one batch query


def test_unknown_rider_aborts_instead_of_dropping_points(updater, results):
    updater.riders_db.get_rider_ids_from_names.return_value = {"Rider 0": 10}

    with pytest.raises(RiderNotFoundException, match="Rider 1"):
        updater.get_points_for_results(results(1, 2), 7, [50, 25], "stage")


# ---- PCSRaceResult.from_custom_scraper_model ------------------------------

def test_scraped_row_is_parsed_and_non_numeric_rank_becomes_a_rejected_sentinel(updater):
    finished = PCSRaceResult.from_custom_scraper_model({"Rider": "POGAČAR Tadej ", "Rnk": "1"})
    dnf = PCSRaceResult.from_custom_scraper_model({"Rider": "VAN AERT Wout", "Rnk": "DNF"})

    assert (finished.name, finished.position) == ("Tadej POGAČAR", 1)
    assert (dnf.name, dnf.position) == ("Wout VAN AERT", 999)
    with pytest.raises(IncompleteResultsException):
        updater.validate_results("stage", [finished, dnf], expected=2, allow_partial=True)

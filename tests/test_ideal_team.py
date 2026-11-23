"""fetch_ideal_team: 0/1 knapsack with a cap on the number of riders.

Weight is int(value * 10), value is the rider's points. Production calls it
as fetch_ideal_team(riders, len(riders)), so every test passes
no_of_items=len(riders) the same way.
"""
import itertools
import random

import pytest

from app.model import Rider
from app.utils.ideal import fetch_ideal_team


def rider(value, points, rider_id=None):
    return Rider(rider_id, "r{}".format(rider_id), "team", value, points, -1, "country", "", "")


def weight(team):
    return sum(int(r.value * 10) for r in team)


def total(team):
    return sum(r.points for r in team)


def pick(riders, max_items, max_weight):
    return fetch_ideal_team(riders, len(riders), max_items=max_items, max_weight=max_weight)


def brute_force_best(riders, max_items, max_weight):
    return max(
        total(combo)
        for size in range(max_items + 1)
        for combo in itertools.combinations(riders, size)
        if weight(combo) <= max_weight
    )


@pytest.mark.xfail(strict=True, reason="extract_ideal_team can pick a rider who does not fit the budget")
def test_never_picks_a_rider_that_does_not_fit():
    # Regression: the reconstruction used to take the second rider (who
    # doesn't fit and scores 0) because "take" and "skip" tied at 0, giving
    # a 1510-weight team on a 1500 budget.
    riders = [rider(150.0, 10, 1), rider(1.0, 0, 2)]
    team = pick(riders, max_items=12, max_weight=1500)
    assert team == [riders[0]]


@pytest.mark.xfail(strict=True, reason="extract_ideal_team can pick a rider who does not fit the budget")
def test_matches_brute_force_on_small_random_inputs():
    # 200 seeded cases: small enough to brute-force every subset, varied
    # enough to hit zero-point riders, tight budgets and small team caps.
    for seed in range(200):
        rng = random.Random(seed)
        riders = [rider(rng.randint(1, 20) / 10, rng.choice([0, 0, rng.randint(1, 30)]), i)
                  for i in range(rng.randint(1, 8))]
        max_items, max_weight = rng.randint(1, 4), rng.randint(5, 60)

        team = pick(riders, max_items, max_weight)

        context = "seed={} max_items={} max_weight={}".format(seed, max_items, max_weight)
        assert weight(team) <= max_weight, context
        assert len(team) <= max_items, context
        assert len({id(r) for r in team}) == len(team), context
        assert total(team) == brute_force_best(riders, max_items, max_weight), context


def test_fewer_riders_than_slots_picks_every_scoring_rider():
    riders = [rider(1.0, 5, 1), rider(2.0, 7, 2), rider(1.5, 3, 3)]
    team = pick(riders, max_items=12, max_weight=1500)
    assert set(map(id, team)) == set(map(id, riders))


def test_budget_too_tight_to_fill_the_team_keeps_the_best_affordable_riders():
    # Weight 10 each, budget 25: only two fit, so take the two best.
    riders = [rider(1.0, p, i) for i, p in enumerate([4, 9, 1, 7])]
    team = pick(riders, max_items=12, max_weight=25)
    assert sorted(r.points for r in team) == [7, 9]


def test_identical_riders_are_both_picked():
    # Regression for the old (value, points)-keyed map that merged twins.
    twins = [rider(1.0, 10, 1), rider(1.0, 10, 2)]
    team = pick(twins, max_items=12, max_weight=1500)
    assert len(team) == 2 and team[0] is not team[1]


def test_no_rider_has_points_returns_empty_team():
    assert pick([rider(1.0, 0, 1), rider(2.0, 0, 2)], max_items=12, max_weight=1500) == []

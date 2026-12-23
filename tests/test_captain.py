"""What the captain adds, and how it shows in everyone's lineups."""
import pytest

from app.common.captain import captain_bonus
from app.database.repository.riders_poll_repository import RidersPollRepository
from app.model import Rider


@pytest.mark.parametrize("value, points_with_bonus", [
    (1, 300), (9.9, 300),       # x3
    (10, 200), (19.9, 200),     # x2
    (20, 150), (29.9, 150),     # x1.5
    (30, 130), (39.9, 130),     # x1.3
    (40, 115), (60, 115),       # x1.15
])
def test_the_multiplier_depends_on_the_price(value, points_with_bonus):
    assert 100 + captain_bonus(100, value) == points_with_bonus


@pytest.mark.parametrize("points, value, bonus", [
    (0, 5, 0),
    (1, 25, 1),      # 0.5
    (3, 45, 0),      # 0.45
    (5, 35, 2),      # 1.5
    (30, 45, 5),     # 4.5, where round() would give 4
    (125, 45, 19),   # 18.75
])
def test_half_a_point_rounds_up(points, value, bonus):
    assert captain_bonus(points, value) == bonus


def rider(rider_id, points, captain):
    return Rider.from_db_object({"rider_id": rider_id, "value": 12.5, "points": points, "captain": captain})


def test_only_the_captain_gets_the_bonus_and_the_lineup_adds_it_up():
    # 0 and 1: MySQL has no booleans.
    lineup = [rider(1, 40, 0), rider(2, 30, 1), rider(3, 20, None)]

    assert [(r["points"], r["captain"], r["captainBonus"]) for r in (r.get_external_model() for r in lineup)] == [
        (40, False, 0), (30, True, 30), (20, False, 0)]
    assert RidersPollRepository.calculate_user_points(lineup) == 120

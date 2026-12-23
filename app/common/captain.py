"""The captain: one rider of the lineup whose points are multiplied.

The cheaper the rider, the bigger the multiplier. With the same one for all,
a rider over 40 million was the best captain in 85% of the 361 lineups of
2023-2026, so there was nothing to decide. With these, a captain of any price
adds about 200 points on average.
"""

# (value the rider must be under, multiplier in %). Keep equal to
# CAPTAIN_MULTIPLIERS in the web app (src/common/const.ts), which shows them.
CAPTAIN_MULTIPLIERS: list[tuple[float, int]] = [
    (10, 300),
    (20, 200),
    (30, 150),
    (40, 130),
    (float("inf"), 115),
]


def captain_bonus(points: int, value: float) -> int:
    """What being the captain adds to ``points``, rounded half up.

    In whole percents, because 0.15 and 0.3 have no exact float. Each stage is
    rounded on its own, so the stages can add up to a few points more or less
    than the bonus of the whole competition, which is the one that counts.
    """
    percent = next(percent for under, percent in CAPTAIN_MULTIPLIERS if value < under)
    return (points * (percent - 100) + 50) // 100

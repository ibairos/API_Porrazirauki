"""The jerseys of a league, as in a real stage race, and who won the last stage.

All of it comes out of the standings stage by stage: nobody picks anything for
it and nothing is stored.
"""
from __future__ import annotations

from typing import Optional

from app.common.rules import FINAL_STAGE
from app.model import StageStandings

# For the ten players with the most points in each stage.
GREEN_POINTS = (25, 20, 16, 13, 11, 9, 7, 5, 3, 1)


def get_day_points(standings: StageStandings) -> dict[int, dict[int, int]]:
    """What each player got in each stage: {stage: {user_membership_id: points}}.

    Without the final classifications, which nobody wins on a given day.
    """
    return {
        stage: {player.user_membership_id: player.points[index] - (player.points[index - 1] if index else 0)
                for player in standings.players}
        for index, stage in enumerate(standings.stages) if stage != FINAL_STAGE}


def get_green_points(day: dict[int, int]) -> dict[int, int]:
    """Players with the same points in a stage share the place, and those with none get nothing."""
    places = {player: sum(other > points for other in day.values()) for player, points in day.items() if points > 0}
    return {player: GREEN_POINTS[place] for player, place in places.items() if place < len(GREEN_POINTS)}


def get_jerseys(standings: StageStandings, mountain_stages: Optional[list[int]]) -> dict[str, Optional[int]]:
    """Who wears each jersey, by user_membership_id. None if nobody has points for it.

    ``leader`` is the first of the standings, ``green`` who does best day after
    day, and ``mountain`` who got the most points in the mountain stages.

    Nobody wears two: the next one in that classification does. When two are
    tied, it's the one who is higher in the standings.
    """
    days = get_day_points(standings)
    players = [player.user_membership_id for player in standings.players]
    greens = [get_green_points(day) for day in days.values()]
    mountains = [day for stage, day in days.items() if stage in (mountain_stages or [])]

    jerseys: dict[str, Optional[int]] = {"leader": players[0] if days and players else None}
    for jersey, stages in (("green", greens), ("mountain", mountains)):
        points = {player: sum(stage.get(player, 0) for stage in stages) for player in players
                  if player not in jerseys.values()}
        best = max(points, key=points.__getitem__, default=None)
        jerseys[jersey] = best if best is not None and points[best] > 0 else None
    return jerseys


def get_day_winner(standings: StageStandings) -> Optional[dict]:
    """Who got the most points in the last stage, more than one if they are tied."""
    days = get_day_points(standings)
    if not days:
        return None
    stage, day = list(days.items())[-1]
    most = max(day.values(), default=0)
    if most <= 0:
        return None
    return {"stage": stage, "points": most, "membershipIds": [player for player, points in day.items() if points == most]}

from __future__ import annotations


class PlayerProgress(object):
    """A player's position and total points after each of the stages in ``StageStandings.stages``."""

    def __init__(self, user_membership_id: int, user: str, uid: str, positions: list[int], points: list[int]):
        self.user_membership_id = user_membership_id
        self.user = user
        # Not in the external model, as in StandingsItem.
        self.uid = uid
        self.positions = positions
        self.points = points

    def get_external_model(self) -> dict:
        return {
            "membershipId": self.user_membership_id,
            "user": self.user,
            "positions": self.positions,
            "points": self.points
        }


class StageStandings(object):
    def __init__(self, stages: list[int], players: list[PlayerProgress]):
        # In the order they count: 0, the final classifications, comes last.
        self.stages = stages
        self.players = players

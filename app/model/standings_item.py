from __future__ import annotations

class StandingsItem(object):
    def __init__(self, position: int, user: str, points: int, value: int, lineup_points: int, questions_points: int, penalty_points: int, answered_questions: bool, complete_lineup: bool, captain_bonus: int = 0):
        self.position = position
        self.user = user
        self.points = points
        self.value = value
        # With the captain's bonus, so that lineup + questions - penalty = points.
        self.lineup_points = lineup_points
        self.captain_bonus = captain_bonus
        self.questions_points = questions_points
        self.penalty_points = penalty_points
        self.answered_questions = answered_questions
        self.complete_lineup = complete_lineup

    def get_external_model(self) -> dict:
        return {
            "position": self.position,
            "user": self.user,
            "points": self.points,
            "value": self.value,
            "lineupPoints": self.lineup_points,
            "captainBonus": self.captain_bonus,
            "questionsPoints": self.questions_points,
            "penaltyPoints": self.penalty_points,
            "answeredQuestions": self.answered_questions,
            "completeLineup": self.complete_lineup
        }

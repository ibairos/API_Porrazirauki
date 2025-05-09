from __future__ import annotations


class StandingsPointsItem(object):
    def __init__(self, total_points: int, lineup_points: int, questions_points: int, answered_questions: bool):
        self.total_points = total_points
        self.lineup_points = lineup_points
        self.questions_points = questions_points
        self.answered_questions = answered_questions

    def get_external_model(self) -> dict:
        return {
            "totalPoints": self.total_points,
            "lineupPoints": self.lineup_points,
            "questionsPoints": self.questions_points,
            "answeredQuestions": self.answered_questions
        }

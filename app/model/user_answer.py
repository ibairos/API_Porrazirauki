from __future__ import annotations


class UserAnswer(object):
    def __init__(self, question_id: int, answer_id: int):
        self.question_id = question_id
        self.answer_id = answer_id

    def get_external_model(self) -> dict:
        return {
            "questionId": self.question_id,
            "answerId": self.answer_id
        }

    @staticmethod
    def from_db_object(db_object: dict) -> UserAnswer:
        return UserAnswer(db_object.get("question_id"), db_object.get("answer_id"))

    @staticmethod
    def from_external_model(db_object: dict) -> UserAnswer:
        return UserAnswer(db_object.get("questionId"), db_object.get("answerId"))

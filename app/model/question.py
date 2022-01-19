from __future__ import annotations

from app.model import QuestionState, Answer


class Question(object):
    def __init__(self, question_id: int, state: QuestionState, text: str, answers: list[Answer], answer_id: int):
        self.question_id = question_id
        self.state = state
        self.text = text
        self.answers = answers
        self.answer_id = answer_id

    def get_external_model(self) -> dict:
        return {
            "questionId": self.question_id,
            "state": self.state,
            "text": self.text,
            "answers": self.answers,
            "answerId": self.answer_id
        }

    @staticmethod
    def from_db_object(db_object: dict) -> Question:
        return Question(db_object.get("id"), QuestionState(db_object.get("state")), db_object.get("text"),
                        list(map(lambda a: Answer.from_db_object(a), db_object.get("answers"))),
                        db_object.get("answer_id"))

    @staticmethod
    def from_external_model(external: dict) -> Question:
        return Question(external.get("questionId"), external.get("state"), external.get("text"),
                        list(map(lambda a: Answer.from_external_model(a), external.get("answers"))),
                        external.get("answerId"))

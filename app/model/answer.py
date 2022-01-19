from __future__ import annotations


class Answer(object):
    def __init__(self, answer_id: int, text: str, selected=False):
        self.answer_id = answer_id
        self.text = text
        self.selected = selected

    def get_external_model(self) -> dict:
        return {
            "answerId": self.answer_id,
            "text": self.text,
            "selected": self.selected
        }

    @staticmethod
    def from_db_object(db_object: dict) -> Answer:
        return Answer(db_object.get("id"), db_object.get("text"))

    @staticmethod
    def from_external_model(external: dict) -> Answer:
        return Answer(external.get("answerId"), external.get("text"), external.get("selected"))

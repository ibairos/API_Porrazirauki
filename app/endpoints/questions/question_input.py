from __future__ import annotations

from typing import Optional

from app.database.repository.exception import InvalidQuestionException
from app.model import Question

# Of a question and of each of its answers: what fits in the database.
MAX_LENGTH = 100


def get_question(body: dict, current: Optional[Question] = None) -> Question:
    """The question sent by the admin, with a text and at least two answers to choose from.

    ``current`` is the one it takes the place of, if any. Only its answers can
    have an id: with one of another question, the players' picks would be
    mixed up.
    """
    question = Question.from_external_model(body.get('question') or {})
    question.question_id = current.question_id if current else None
    question.text = _clean(question.text)
    for answer in question.answers:
        answer.text = _clean(answer.text)

    if len(question.answers) < 2:
        raise InvalidQuestionException("A question needs at least two answers")
    if len({answer.text.casefold() for answer in question.answers}) < len(question.answers):
        raise InvalidQuestionException("Two answers are the same")

    ids = [answer.answer_id for answer in question.answers if answer.answer_id is not None]
    own_ids = [answer.answer_id for answer in current.answers] if current else []
    if not all(answer_id in own_ids for answer_id in ids) or len(set(ids)) < len(ids):
        raise InvalidQuestionException("There are answers of another question, or the same one twice")
    return question


def _clean(text) -> str:
    if not isinstance(text, str) or not text.strip():
        raise InvalidQuestionException("The question or one of its answers has no text")
    text = text.strip()
    if len(text) > MAX_LENGTH:
        raise InvalidQuestionException(f"Longer than {MAX_LENGTH} characters: {text}")
    return text

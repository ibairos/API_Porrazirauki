"""Game rules for what a player may submit before a competition starts.

The web app enforces most of these too, but only by disabling its save
buttons, so a stale tab or a hand-made request gets past it. Values and
options always come from the database: the ones in the request are whatever
the client chose to send.
"""
from __future__ import annotations

from app.common.rules import BUDGET_ROUNDING, Rules
from app.database.repository.exception import InvalidAnswersException, InvalidLineupException
from app.model import Question, Rider, UserAnswer


def validate_lineup(selected: list[Rider], captain_id: object, available: list[Rider], rules: Rules) -> None:
    """Raise unless ``selected`` is a full, affordable team from ``available``, with a captain if the race has one.

    ``available`` is every rider inscribed in the competition, with the values
    stored for it. ``captain_id`` is raw JSON, like the rider ids.
    """
    values = {rider.rider_id: rider.value or 0 for rider in available}
    rider_ids = [rider.rider_id for rider in selected]

    # The type check comes first: ids are raw JSON, and a list or an object
    # would blow up the dict lookup instead of being rejected.
    if not all(isinstance(rider_id, int) and rider_id in values for rider_id in rider_ids):
        raise InvalidLineupException("Lineup contains riders that are not in this competition")
    if len(set(rider_ids)) != len(rider_ids):
        raise InvalidLineupException("Lineup contains the same rider more than once")
    if len(rider_ids) != rules.team_size:
        raise InvalidLineupException(f"Lineup must have {rules.team_size} riders, got {len(rider_ids)}")
    total = round(sum(values[rider_id] for rider_id in rider_ids), 2)
    if total > rules.budget + BUDGET_ROUNDING:
        raise InvalidLineupException(f"Lineup is over budget: {total}")
    # Required, not optional: a page from before captains existed would save
    # without one, and the player would lose the bonus without noticing.
    if rules.captain and captain_id not in rider_ids:
        raise InvalidLineupException("Lineup must have one of its riders as captain")


def validate_answers(answers: list[UserAnswer], questions: list[Question], can_be_none: bool = False) -> None:
    """Raise unless every answer is a valid, single pick for its question.

    ``can_be_none`` also takes no pick at all, for the right answers: the
    admin may have marked one too early.

    Standings add up points per saved row, so a repeated question would score
    more than once, and a question from another competition would score here
    as well as there.
    """
    options = {question.question_id: {answer.answer_id for answer in question.answers} for question in questions}
    question_ids = [answer.question_id for answer in answers]

    if not all(isinstance(question_id, int) and question_id in options for question_id in question_ids):
        raise InvalidAnswersException("Answers contain questions that are not in this competition")
    if len(set(question_ids)) != len(question_ids):
        raise InvalidAnswersException("Answers contain the same question more than once")
    if not all((can_be_none and answer.answer_id is None)
               or (isinstance(answer.answer_id, int) and answer.answer_id in options[answer.question_id])
               for answer in answers):
        raise InvalidAnswersException("Answers contain an option that does not belong to its question")

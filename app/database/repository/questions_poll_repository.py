from collections import defaultdict

from app.database import DBAdapter, commit as db_commit, transaction
from app.database.repository.league_repository import LeagueRepository
from app.database.repository.riders_poll_repository import RidersPollRepository
from app.model import AllAnswersItem, UserAnswer, Question, QuestionState


class QuestionsPollRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection
        self.riders_poll_db = RidersPollRepository()
        self.league_db = LeagueRepository()

    def get_all_answers(self, league_id: int, competition_code: str, questions: list[Question],
                        points_per_question: int) -> list[AllAnswersItem]:
        answers = self._fetch_league_answers(league_id, competition_code)
        return [
            AllAnswersItem(user["user_membership_id"], user["username"], answers[user["user_membership_id"]],
                           self.calculate_user_points(answers[user["user_membership_id"]], questions,
                                                      points_per_question))
            for user in self.riders_poll_db.get_registered_users(league_id, competition_code)
        ]

    def _fetch_league_answers(self, league_id: int, competition_code: str) -> dict[int, list[UserAnswer]]:
        """Everyone's answers by user_membership_id, in one query."""
        answers: dict[int, list[UserAnswer]] = defaultdict(list)
        with self.connection.cursor() as cursor:
            sql = "SELECT user_membership_id, question_id, answer as answer_id FROM questions_poll " \
                  "WHERE " \
                  "  user_membership_id IN (SELECT id FROM user_memberships WHERE league_id=%s) " \
                  "  AND competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
                  "ORDER BY id"
            cursor.execute(sql, (league_id, competition_code))
            for row in cursor.fetchall():
                answers[row["user_membership_id"]].append(UserAnswer.from_db_object(row))
        return answers

    def has_questions_to_answer(self, user_membership_id: int, competition_code: str) -> bool:
        """Whether they lack any answer: a question can be new, or have lost the answer they chose."""
        with self.connection.cursor() as cursor:
            sql = "SELECT id FROM questions " \
                  "WHERE " \
                  "  competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
                  "  AND NOT EXISTS (" \
                  "    SELECT 1 FROM questions_poll WHERE question_id=questions.id AND user_membership_id=%s" \
                  "  ) " \
                  "LIMIT 1"
            cursor.execute(sql, (competition_code, user_membership_id))
            return cursor.fetchone() is not None

    def save_user_answers(self, uid: str, league_id: int, competition_code: str, user_answers: list[UserAnswer]):
        """Replace the user's answers; if anything fails, the previous ones stay."""
        with transaction(), self.connection.cursor() as cursor:
            self.league_db.lock_user_membership(uid, league_id)
            self.clear_user_answers(uid, league_id, competition_code)
            for user_answer in user_answers:
                sql = "INSERT INTO questions_poll (" \
                      "  user_membership_id, " \
                      "  question_id, " \
                      "  competition_id, " \
                      "  answer" \
                      ") VALUES (" \
                      "  (SELECT id FROM user_memberships WHERE user_id IN (SELECT id FROM users WHERE uid=%s) AND league_id=%s), " \
                      "  %s, " \
                      "  (SELECT id FROM competitions WHERE code=%s), " \
                      "  %s" \
                      ")"
                cursor.execute(sql, (uid, league_id, user_answer.question_id, competition_code, user_answer.answer_id))
            db_commit(self.connection)

    def clear_user_answers(self, uid: str, league_id: int, competition_code: str):
        with self.connection.cursor() as cursor:
            sql = "DELETE FROM questions_poll " \
                  "WHERE " \
                  "  user_membership_id IN (SELECT id FROM user_memberships WHERE user_id IN (SELECT id FROM users WHERE uid=%s) AND league_id=%s) " \
                  "  AND competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            cursor.execute(sql, (uid, league_id, competition_code))
            db_commit(self.connection)

    def select_answers(self, competition_code: str, selected_answers: list[UserAnswer]):
        """Save the right answers. Without an id, the question is left without one."""
        with self.connection.cursor() as cursor:
            for selected_answer in selected_answers:
                sql = "UPDATE questions SET answer_id=%s, state=%s " \
                      "WHERE id=%s AND competition_id IN (SELECT id FROM competitions WHERE code=%s)"
                state = QuestionState.NOT_ANSWERED if selected_answer.answer_id is None else QuestionState.ANSWERED
                cursor.execute(sql, (selected_answer.answer_id, state.value, selected_answer.question_id,
                                     competition_code))
            db_commit(self.connection)

    @staticmethod
    def calculate_user_points(user_answers: list[UserAnswer], questions: list[Question],
                              points_per_question: int) -> int:
        points = 0
        for user_answer in user_answers:
            question_list = list(filter(lambda q: q.question_id == user_answer.question_id, questions))
            if len(question_list) > 0:
                question = question_list[0]
                points += points_per_question \
                    if question.state == QuestionState.ANSWERED and question.answer_id == user_answer.answer_id else 0
        return points

import pymysql

from app.database import DBAdapter
from app.model import Question, Answer


class QuestionRepository(object):
    def __init__(self):
        self.connection: pymysql.Connection = DBAdapter().connection

    def get_questions_by_competition_and_user(self, token: str, league_id: int, competition_code: str) -> list[Question]:
        all_questions: list[Question] = self.get_questions_by_competition(competition_code)
        selected_answers: dict[int, int] = self.get_selected_answers_by_user(token, league_id, competition_code)
        for question in all_questions:
            selected_answer_id = selected_answers.get(question.question_id)
            if selected_answer_id is not None:
                for answer in question.answers:
                    if answer.answer_id == selected_answer_id:
                        answer.selected = True
        return all_questions

    def get_questions_by_competition(self, competition_code: str) -> list[Question]:
        with self.connection.cursor() as cursor:
            sql = "SELECT id, state, text, answer_id FROM questions " \
                  "WHERE competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            cursor.execute(sql, (competition_code,))
            questions: list[Question] = list(map(lambda q: Question.from_db_object(q), cursor.fetchall()))
            for question in questions:
                question.answers = self.get_answers_for_question(question.question_id)
            return questions

    def get_answers_for_question(self, question_id: int) -> list[Answer]:
        with self.connection.cursor() as cursor:
            sql = "SELECT id, text FROM answers WHERE question_id=%s"
            cursor.execute(sql, (question_id,))
            return list(map(lambda a: Answer.from_db_object(a), cursor.fetchall()))

    def get_selected_answers_by_user(self, token: str, league_id: int, competition_code: str) -> dict[int, int]:
        with self.connection.cursor() as cursor:
            sql = "SELECT question_id, answer FROM questions_poll " \
                  "WHERE " \
                  "  user_membership_id IN (SELECT id FROM user_memberships WHERE user_id IN (SELECT id FROM users WHERE token=%s) AND league_id=%s) " \
                  "  AND competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            cursor.execute(sql, (token, league_id, competition_code))
            return {int(answer["question_id"]): int(answer["answer"]) for answer in cursor.fetchall()}

    def add_question(self, competition_code: str, question: Question) -> None:
        with self.connection.cursor() as cursor:
            sql = "INSERT INTO questions (competition_id, text, state) " \
                  "VALUES ((SELECT id FROM competitions WHERE code=%s), %s, 'NOT_ANSWERED')"
            cursor.execute(sql, (competition_code, question.text))
            question_id = cursor.lastrowid
            for answer in question.answers:
                sql = "INSERT INTO answers (question_id, text) " \
                      "VALUES (%s, %s)"
                cursor.execute(sql, (question_id, answer.text))
            self.connection.commit()

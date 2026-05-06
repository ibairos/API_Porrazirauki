import pymysql

from app.database import DBAdapter
from app.model import Question, Answer


class QuestionRepository(object):
    def __init__(self):
        self.connection: pymysql.Connection = DBAdapter().connection

    def get_questions_by_competition_and_user(self, uid: str, league_id: int, competition_code: str) -> list[Question]:
        all_questions: list[Question] = self.get_questions_by_competition(competition_code)
        selected_answers: dict[int, int] = self.get_selected_answers_by_user(uid, league_id, competition_code)
        for question in all_questions:
            selected_answer_id = selected_answers.get(question.question_id)
            if selected_answer_id is not None:
                for answer in question.answers:
                    if answer.answer_id == selected_answer_id:
                        answer.selected = True
        return all_questions

    def get_questions_by_competition(self, competition_code: str) -> list[Question]:
        """Fetch all questions and their answers for a competition in a single round-trip.

        Collapses the previous 1 + N pattern (one query for questions + one per
        question for its answers) into a single LEFT JOIN grouped in Python.
        """
        with self.connection.cursor() as cursor:
            sql = "SELECT q.id AS question_id, q.state AS state, q.text AS text, " \
                  "q.answer_id AS answer_id, " \
                  "a.id AS answer_option_id, a.text AS answer_option_text " \
                  "FROM questions q " \
                  "LEFT JOIN answers a ON a.question_id = q.id " \
                  "WHERE q.competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
                  "ORDER BY q.id, a.id"
            cursor.execute(sql, (competition_code,))
            rows = cursor.fetchall()
        questions: list[Question] = []
        questions_by_id: dict[int, Question] = {}
        for row in rows:
            qid = row["question_id"]
            question = questions_by_id.get(qid)
            if question is None:
                question = Question.from_db_object({
                    "id": qid,
                    "state": row["state"],
                    "text": row["text"],
                    "answer_id": row["answer_id"],
                })
                questions_by_id[qid] = question
                questions.append(question)
            if row["answer_option_id"] is not None:
                question.answers.append(Answer.from_db_object({
                    "id": row["answer_option_id"],
                    "text": row["answer_option_text"],
                }))
        return questions

    def get_answers_for_question(self, question_id: int) -> list[Answer]:
        with self.connection.cursor() as cursor:
            sql = "SELECT id, text FROM answers WHERE question_id=%s"
            cursor.execute(sql, (question_id,))
            return list(map(lambda a: Answer.from_db_object(a), cursor.fetchall()))

    def get_selected_answers_by_user(self, uid: str, league_id: int, competition_code: str) -> dict[int, int]:
        with self.connection.cursor() as cursor:
            sql = "SELECT question_id, answer FROM questions_poll " \
                  "WHERE " \
                  "  user_membership_id IN (SELECT id FROM user_memberships WHERE user_id IN (SELECT id FROM users WHERE uid=%s) AND league_id=%s) " \
                  "  AND competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            cursor.execute(sql, (uid, league_id, competition_code))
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

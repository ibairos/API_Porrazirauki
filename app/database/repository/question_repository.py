import pymysql

from app.database import DBAdapter, commit as db_commit, transaction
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

    def get_times_answered(self, competition_code: str) -> dict[int, int]:
        """How many players have answered each question, in all the leagues. The ones nobody has answered aren't there."""
        with self.connection.cursor() as cursor:
            sql = "SELECT question_id, COUNT(*) AS times FROM questions_poll " \
                  "WHERE competition_id IN (SELECT id FROM competitions WHERE code=%s) " \
                  "GROUP BY question_id"
            cursor.execute(sql, (competition_code,))
            return {row["question_id"]: row["times"] for row in cursor.fetchall()}

    def add_question(self, competition_code: str, question: Question) -> None:
        with transaction(), self.connection.cursor() as cursor:
            sql = "INSERT INTO questions (competition_id, text, state) " \
                  "VALUES ((SELECT id FROM competitions WHERE code=%s), %s, 'NOT_ANSWERED')"
            cursor.execute(sql, (competition_code, question.text))
            question_id = cursor.lastrowid
            for answer in question.answers:
                sql = "INSERT INTO answers (question_id, text) " \
                      "VALUES (%s, %s)"
                cursor.execute(sql, (question_id, answer.text))
            db_commit(self.connection)

    def edit_question(self, question: Question) -> None:
        """Change the text and the answers of the question with the same id.

        An answer with an id is the one it had, maybe with another text, and
        whoever chose it still has it. The ones that are missing are deleted,
        and whoever chose one of those has the question to answer again.
        """
        kept = {answer.answer_id for answer in question.answers}
        with transaction(), self.connection.cursor() as cursor:
            cursor.execute("UPDATE questions SET text=%s WHERE id=%s", (question.text, question.question_id))
            for answer in self.get_answers_for_question(question.question_id):
                if answer.answer_id not in kept:
                    cursor.execute("DELETE FROM questions_poll WHERE question_id=%s AND answer=%s",
                                   (question.question_id, answer.answer_id))
                    cursor.execute("DELETE FROM answers WHERE id=%s", (answer.answer_id,))
            for answer in question.answers:
                if answer.answer_id is None:
                    cursor.execute("INSERT INTO answers (question_id, text) VALUES (%s, %s)",
                                   (question.question_id, answer.text))
                else:
                    cursor.execute("UPDATE answers SET text=%s WHERE id=%s AND question_id=%s",
                                   (answer.text, answer.answer_id, question.question_id))
            db_commit(self.connection)

    def delete_question(self, question_id: int) -> None:
        """Delete it with its answers and with what the players had answered."""
        with transaction(), self.connection.cursor() as cursor:
            cursor.execute("DELETE FROM questions_poll WHERE question_id=%s", (question_id,))
            cursor.execute("DELETE FROM answers WHERE question_id=%s", (question_id,))
            cursor.execute("DELETE FROM questions WHERE id=%s", (question_id,))
            db_commit(self.connection)

    def copy_questions(self, from_code: str, to_code: str) -> int:
        """Add the questions of a competition to another one, except those it already has. Return how many."""
        with transaction():
            present = {question.text for question in self.get_questions_by_competition(to_code)}
            missing = [question for question in self.get_questions_by_competition(from_code)
                       if question.text not in present]
            for question in missing:
                self.add_question(to_code, question)
        return len(missing)

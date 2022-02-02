from app.database import DBAdapter
from app.model import AllAnswersItem, UserAnswer, Question, QuestionState
from app.common import points_per_result


class QuestionsPollRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection

    def get_all_answers(self, league_id: int, competition_code: str, questions: list[Question]) -> list[AllAnswersItem]:
        registered_users = self.get_registered_users(league_id, competition_code)
        all_lineups = list()
        for registered_user in registered_users:
            user_answers = self.fetch_user_answers(registered_user["user_id"], competition_code)
            points = self.calculate_user_points(user_answers, questions)
            all_lineups.append(
                AllAnswersItem(registered_user["user_id"], registered_user["username"], user_answers, points))
        return all_lineups

    def get_registered_users(self, league_id: int, competition_code: str) -> dict:
        with self.connection.cursor() as cursor:
            sql = "SELECT DISTINCT users.name as username, users.id as user_id " \
                  "FROM users JOIN user_memberships JOIN riders_poll " \
                  "ON (users.id=user_memberships.user_id AND users.id=riders_poll.user_id) " \
                  "WHERE " \
                  "  user_memberships.league_id=%s " \
                  "  AND users.id IN (" \
                  "    SELECT user_id FROM questions_poll " \
                  "    WHERE competition_id IN (SELECT id FROM competitions WHERE code=%s))"
            cursor.execute(sql, (league_id, competition_code))
            return cursor.fetchall()

    def fetch_user_answers(self, user_id: int, competition_code: str) -> list[UserAnswer]:
        with self.connection.cursor() as cursor:
            sql = "SELECT question_id, answer as answer_id FROM questions_poll " \
                  "WHERE " \
                  "  user_id=%s " \
                  "  AND competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            cursor.execute(sql, (user_id, competition_code))
            return list(map(lambda ua: UserAnswer.from_db_object(ua), cursor.fetchall()))

    def save_user_answers(self, token: str, competition_code: str, user_answers: list[UserAnswer]):
        self.clear_user_answers(token, competition_code)
        with self.connection.cursor() as cursor:
            for user_answer in user_answers:
                sql = "INSERT INTO questions_poll (" \
                      "  user_id, " \
                      "  question_id, " \
                      "  competition_id, " \
                      "  answer" \
                      ") VALUES (" \
                      "  (SELECT id FROM users WHERE token=%s), " \
                      "  %s, " \
                      "  (SELECT id FROM competitions WHERE code=%s), " \
                      "  %s" \
                      ")"
                cursor.execute(sql, (token, user_answer.question_id, competition_code, user_answer.answer_id))
            self.connection.commit()

    def clear_user_answers(self, token: str, competition_code: str):
        with self.connection.cursor() as cursor:
            sql = "DELETE FROM questions_poll " \
                  "WHERE " \
                  "  user_id IN (SELECT id FROM users WHERE token=%s) " \
                  "  AND competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            cursor.execute(sql, (token, competition_code))
            self.connection.commit()

    def select_answers(self, competition_code: str, selected_answers: list[UserAnswer]):
        with self.connection.cursor() as cursor:
            for selected_answer in selected_answers:
                sql = "UPDATE questions SET answer_id=%s, state='ANSWERED' " \
                      "WHERE question_id=%s AND competition_id IN (SELECT id FROM competitions WHERE code=%s)"
                cursor.execute(sql, (selected_answer.answer_id, selected_answer.question_id, competition_code))
            self.connection.commit()

    @staticmethod
    def calculate_user_points(user_answers: list[UserAnswer], questions: list[Question]) -> int:
        points = 0
        for user_answer in user_answers:
            question_list = list(filter(lambda q: q.question_id == user_answer.question_id, questions))
            if len(question_list) > 0:
                question = question_list[0]
                points += points_per_result.QUESTIONS \
                    if question.state == QuestionState.ANSWERED and question.answer_id == user_answer.answer_id else 0
        return points

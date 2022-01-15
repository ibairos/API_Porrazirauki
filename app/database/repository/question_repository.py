from app.database import DBAdapter


class QuestionRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection

    def get_questions(self, competition):
        with self.connection.cursor() as cursor:
            sql = "SELECT id, question, answer_1, answer_2, answer_3, state FROM questions " \
                  "WHERE competition_id IN (SELECT id FROM competitions WHERE code=%s)" \
                  "ORDER BY id ASC"
            cursor.execute(sql, (competition,))
            return cursor.fetchall()

    def get_questions_and_answers(self, league, competition, token):
        with self.connection.cursor() as cursor:
            response = {}
            sql = "SELECT id, question, answer_1, answer_2, answer_3, state FROM questions " \
                  "WHERE competition_id IN (SELECT id FROM competitions WHERE code=%s)" \
                  "ORDER BY id ASC"
            cursor.execute(sql, (competition,))
            response['questions'] = cursor.fetchall()
            sql = "SELECT question_id, answer FROM answers WHERE " \
                  "user_id IN (SELECT id FROM users WHERE token=%s) AND " \
                  "competition_id IN (SELECT id FROM competitions WHERE code=%s) AND " \
                  "league_id IN (SELECT id FROM leagues WHERE name=%s) " \
                  "ORDER BY question_id ASC"
            cursor.execute(sql, (token, competition, league))
            response['answers'] = cursor.fetchall()
            return response

    def save_questions(self, competition, questions):
        with self.connection.cursor() as cursor:
            for question in questions:
                sql = "INSERT INTO questions (competition_id, question, answer_1, answer_2, answer_3, state, answer) " \
                      "VALUES ((SELECT id FROM competitions WHERE code=%s), %s, %s, %s, %s, 'not_answered', 0)"
                cursor.execute(sql, (competition, question['question'], question['answer_1'],
                                     question['answer_2'], question['answer_3']))
            self.connection.commit()
            return True

    def put_questions(self, competition, questions_and_answers):
        with self.connection.cursor() as cursor:
            for q_and_a in questions_and_answers:
                sql = "UPDATE questions " \
                      "SET " \
                      " answer=%s, state='answered' " \
                      "WHERE " \
                      " id=%s" \
                      " AND competition_id IN (SELECT id FROM competitions WHERE code=%s)"
                cursor.execute(sql, (q_and_a['answer'], q_and_a['question_id'], competition))
            self.connection.commit()
            return True

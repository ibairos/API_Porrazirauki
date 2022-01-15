from app.database import DBAdapter


class QuestionsPollRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection

    def get_answers(self, league, competition):
        with self.connection.cursor() as cursor:
            result = {}
            sql = "SELECT id, question, answer_1, answer_2, answer_3, state, answer FROM questions " \
                  "WHERE competition_id IN (SELECT id FROM competitions WHERE code=%s)" \
                  "ORDER BY id ASC"
            cursor.execute(sql, (competition,))
            result['questions'] = cursor.fetchall()
            sql = "SELECT user_id, users.name AS username, question_id, answer FROM answers " \
                  "JOIN users ON (answers.user_id = users.id) " \
                  "WHERE answers.competition_id IN (SELECT id FROM competitions WHERE code=%s) AND " \
                  "answers.league_id IN (SELECT id FROM leagues WHERE name=%s) " \
                  "ORDER BY user_id ASC, question_id ASC"
            cursor.execute(sql, (competition, league))
            result['answers'] = cursor.fetchall()
            return result

    def save_answers(self, token, league, competition, answers):
        with self.connection.cursor() as cursor:
            sql = "DELETE FROM answers WHERE " \
                  "user_id IN (SELECT id FROM users WHERE token=%s) AND " \
                  "league_id IN (SELECT id FROM leagues WHERE name=%s) AND " \
                  "competition_id IN (SELECT id FROM competitions WHERE code=%s)"
            cursor.execute(sql, (token, league, competition))
            for answer in answers:
                sql = "INSERT INTO answers (user_id, question_id, league_id, competition_id, answer) " \
                      "VALUES (" \
                      "(SELECT id FROM users WHERE token=%s), " \
                      "%s, " \
                      "(SELECT id FROM leagues WHERE name=%s), " \
                      "(SELECT id FROM competitions WHERE code=%s), " \
                      "%s)"
                cursor.execute(sql, (token, answer['question_id'], league, competition, answer['answer']))
            self.connection.commit()
            return True

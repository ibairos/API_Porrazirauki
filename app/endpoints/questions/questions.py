import json
from flask import request
from flask.views import MethodView
from app.database.repository.question_repository import QuestionRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.endpoints.questions.question_input import get_question
from app.utils.logger import Logger


class Questions(MethodView):
    def __init__(self):
        self.db = QuestionRepository()
        self.utils = EndpointUtils()
        self.logger = Logger(__name__)

    def get(self, competition_code: str, league_id: int = None):
        """With what the user answered in a league or, for the admin, how many times each one was answered."""
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        if league_id is None:
            return self._get_for_admin(uid, competition_code)
        self.utils.assert_competition_exists(competition_code)
        self.utils.assert_user_in_league(uid, league_id)
        questions = self.db.get_questions_by_competition_and_user(uid, league_id, competition_code)

        external_questions = list(map(lambda c: c.get_external_model(), questions))
        return self.utils.success_response(json.dumps(external_questions))

    def _get_for_admin(self, uid: str, competition_code: str):
        self.utils.assert_admin(uid)
        self.utils.assert_competition_exists(competition_code)
        # Not how many chose each answer: the admin plays too, and until the start it's a secret.
        times = self.db.get_times_answered(competition_code)
        return self.utils.success_response(json.dumps([
            {**question.get_external_model(), "timesAnswered": times.get(question.question_id, 0)}
            for question in self.db.get_questions_by_competition(competition_code)
        ]))

    def put(self, competition_code: str):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        competition = self.utils.assert_competition_exists(competition_code)
        self.utils.assert_competition_not_started(competition_code)
        if not request.is_json or not competition.rules.question:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        self.db.add_question(competition_code, get_question(request.json))

        return self.utils.success_response()

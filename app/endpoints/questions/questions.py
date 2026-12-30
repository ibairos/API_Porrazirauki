import json
from flask import request
from flask.views import MethodView
from app.database.repository.question_repository import QuestionRepository
from app.endpoints.endpoint_utils import EndpointUtils

from app.model import Question
from app.utils.logger import Logger


class Questions(MethodView):
    def __init__(self):
        self.db = QuestionRepository()
        self.utils = EndpointUtils()
        self.logger = Logger(__name__)

    def get(self, competition_code: str, league_id: int):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_competition_exists(competition_code)
        self.utils.assert_user_in_league(uid, league_id)
        questions = self.db.get_questions_by_competition_and_user(uid, league_id, competition_code)

        external_questions = list(map(lambda c: c.get_external_model(), questions))
        return self.utils.success_response(json.dumps(external_questions))

    def put(self, competition_code: str):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        competition = self.utils.assert_competition_exists(competition_code)
        self.utils.assert_competition_not_started(competition_code)
        # In a one-day race questions are worth nothing.
        if not request.is_json or competition.one_day:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        question = Question.from_external_model(request.json['question'])
        self.db.add_question(competition_code, question)

        return self.utils.success_response()

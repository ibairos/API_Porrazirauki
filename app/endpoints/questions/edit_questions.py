import json

from flask import request
from flask.views import MethodView

from app.database.repository.exception import QuestionNotFoundException
from app.database.repository.question_repository import QuestionRepository
from app.endpoints.endpoint_utils import EndpointUtils
from app.endpoints.questions.question_input import get_question
from app.model import Question
from app.utils.logger import Logger


class EditQuestion(MethodView):
    """One question. Only until the start: after it, the players can't answer again."""

    def __init__(self):
        self.db = QuestionRepository()
        self.utils = EndpointUtils()
        self.logger = Logger(__name__)

    def put(self, competition_code: str, question_id: int):
        current = self._get_editable_question(competition_code, question_id)
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        self.db.edit_question(get_question(request.json, current))
        return self.utils.success_response()

    def delete(self, competition_code: str, question_id: int):
        self._get_editable_question(competition_code, question_id)
        self.db.delete_question(question_id)
        return self.utils.success_response()

    def _get_editable_question(self, competition_code: str, question_id: int) -> Question:
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        self.utils.assert_competition_not_started(competition_code)
        for question in self.db.get_questions_by_competition(competition_code):
            if question.question_id == question_id:
                return question
        raise QuestionNotFoundException()


class CopyQuestions(MethodView):
    """Add the questions of another competition, to edit them afterwards."""

    def __init__(self):
        self.db = QuestionRepository()
        self.utils = EndpointUtils()

    def post(self, competition_code: str):
        uid = self.utils.assert_logged_in(request.headers.get('x-auth-token'))
        self.utils.assert_admin(uid)
        competition = self.utils.assert_competition_exists(competition_code)
        self.utils.assert_competition_not_started(competition_code)
        if not request.is_json or not competition.rules.question:
            return self.utils.bad_request()

        source = self.utils.assert_competition_exists(request.json.get('from'))
        copied = self.db.copy_questions(source.code, competition.code)
        return self.utils.success_response(json.dumps({"copied": copied}))

import json
from flask_restful import Resource, reqparse
from flask import request
from app.database.repository.exception import UserForbiddenException, CompetitionDoesNotExistException, \
    LeagueNotFoundException, UserNotInLeagueException, UserNotAdminException, CompetitionStartedException
from app.database.repository.question_repository import QuestionRepository
from app.database.repository.questions_poll_repository import QuestionsPollRepository
from app.utils.logger import Logger
from app.endpoints.endpoint_utils import EndpointUtils
from app.model import UserAnswer

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Answers(Resource):
    def __init__(self):
        self.db = QuestionsPollRepository()
        self.questions_db = QuestionRepository()
        self.utils = EndpointUtils()
        self.logger = Logger(__name__)

    def get(self, competition_code: str, league_id: int):
        args = parser.parse_args()
        try:
            uid = self.utils.assert_logged_in(args.get('x-auth-token'))
            self.utils.assert_competition_exists(competition_code)
            self.utils.assert_user_in_league(uid, league_id)
        except UserForbiddenException as e:
            return e.to_api_output()
        except CompetitionDoesNotExistException as e:
            return e.to_api_output()
        except LeagueNotFoundException as e:
            return e.to_api_output()
        except UserNotInLeagueException as e:
            return e.to_api_output()

        questions = self.questions_db.get_questions_by_competition(competition_code)
        all_answers = self.db.get_all_answers(league_id, competition_code, questions)

        all_answers = sorted(all_answers, reverse=True, key=lambda item: item.points)

        external_questions = list(map(lambda c: c.get_external_model(), questions))
        external_user_polls = list(map(lambda c: c.get_external_model(), all_answers))
        return self.utils.success_response(
            json.dumps({"questions": external_questions, "answers": external_user_polls}))

    def put(self, competition_code: str, league_id: int):
        args = parser.parse_args()
        try:
            uid = self.utils.assert_logged_in(args.get('x-auth-token'))
            self.utils.assert_competition_exists(competition_code)
            self.utils.assert_competition_not_started(competition_code)
            self.utils.assert_user_in_league(uid, league_id)
        except UserForbiddenException as e:
            return e.to_api_output()
        except CompetitionDoesNotExistException as e:
            return e.to_api_output()
        except LeagueNotFoundException as e:
            return e.to_api_output()
        except UserNotInLeagueException as e:
            return e.to_api_output()
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        user_answers = list(map(lambda c: UserAnswer.from_external_model(c), request.json['answers']))
        self.db.save_user_answers(uid, league_id, competition_code, user_answers)

        return self.utils.success_response()

    def post(self, competition_code: str):
        args = parser.parse_args()
        try:
            uid = self.utils.assert_logged_in(args.get('x-auth-token'))
            self.utils.assert_admin(uid)
            self.utils.assert_competition_started(competition_code)
        except UserForbiddenException as e:
            return e.to_api_output()
        except UserNotAdminException as e:
            return e.to_api_output()
        except CompetitionDoesNotExistException as e:
            return e.to_api_output()
        except CompetitionStartedException as e:
            return e.to_api_output()
        if not request.is_json:
            return self.utils.bad_request()
        self.logger.info(f"Input: {request.json}")

        user_answers = list(map(lambda c: UserAnswer.from_external_model(c), request.json['answers']))
        self.db.select_answers(competition_code, user_answers)

        return self.utils.success_response()

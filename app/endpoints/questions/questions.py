import json
from flask_restful import Resource, reqparse
from flask import request
from app.database.repository.exception import UserNotLoggedInException, CompetitionDoesNotExistException, \
    LeagueNotFoundException, UserNotInLeagueException, UserNotAdminException, CompetitionStartedException
from app.database.repository.question_repository import QuestionRepository
from app.endpoints.endpoint_utils import EndpointUtils

from app.model import Question

parser = reqparse.RequestParser()
parser.add_argument('x-auth-token', location='headers')


class Questions(Resource):
    def __init__(self):
        self.db = QuestionRepository()
        self.utils = EndpointUtils()

    def get(self, competition_code: str, league_id: int):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        try:
            self.utils.assert_logged_in(auth_token)
            self.utils.assert_competition_exists(competition_code)
            self.utils.assert_user_in_league(auth_token, league_id)
        except UserNotLoggedInException as e:
            return e.to_api_output()
        except CompetitionDoesNotExistException as e:
            return e.to_api_output()
        except LeagueNotFoundException as e:
            return e.to_api_output()
        except UserNotInLeagueException as e:
            return e.to_api_output()

        questions = self.db.get_questions_by_competition_and_user(auth_token, league_id, competition_code)

        external_questions = list(map(lambda c: c.get_external_model(), questions))
        return self.utils.success_response(json.dumps(external_questions))

    def put(self, competition_code: str):
        args = parser.parse_args()
        auth_token = args.get('x-auth-token')
        try:
            self.utils.assert_admin(auth_token)
            self.utils.assert_competition_not_started(competition_code)
        except UserNotAdminException as e:
            return e.to_api_output()
        except CompetitionDoesNotExistException as e:
            return e.to_api_output()
        except CompetitionStartedException as e:
            return e.to_api_output()
        if not request.is_json:
            return self.utils.bad_request()
        print("Input: ", request.json)

        question = Question.from_external_model(request.json['question'])
        self.db.add_question(competition_code, question)

        return self.utils.success_response()

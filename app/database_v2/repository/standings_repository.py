from functools import reduce

import pymysql

from app.database_v2 import DBAdapter
from app.database_v2.repository import QuestionsPollRepository, RidersPollRepository, QuestionRepository
from app.model import StandingsItem


class StandingsRepository(object):
    def __init__(self):
        self.connection: pymysql.Connection = DBAdapter().connection
        self.questions_poll_db = QuestionsPollRepository()
        self.riders_poll_db = RidersPollRepository()
        self.questions_db = QuestionRepository()

    def get_standings(self, competition_code: str, league_id: int) -> list[StandingsItem]:
        standings_items = list()
        rider_polls = self.riders_poll_db.get_lineups(league_id, competition_code)
        question_polls = self.questions_poll_db.get_all_answers(
            league_id, competition_code, self.questions_db.get_questions_by_competition(competition_code))
        for rider_poll in rider_polls:
            questions_poll = list(filter(lambda p: p.user_id == rider_poll.user_id, question_polls))
            standings_items.append(StandingsItem(
                position=0,
                user=rider_poll.username,
                points=rider_poll.points + (questions_poll[0].points if len(questions_poll) > 0 else 0),
                value=reduce((lambda x, y: x + y), list(map(lambda l: l.value, rider_poll.riders)))
            ))
        return standings_items

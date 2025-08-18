from functools import reduce

from app.database.repository.penalties_repository import PenaltyRepository
from app.database.repository.question_repository import QuestionRepository
from app.database.repository.questions_poll_repository import QuestionsPollRepository
from app.database.repository.riders_poll_repository import RidersPollRepository
from app.database.repository.league_repository import LeagueRepository
from app.model import StandingsItem


class StandingsRepository(object):
    def __init__(self):
        self.questions_poll_db = QuestionsPollRepository()
        self.riders_poll_db = RidersPollRepository()
        self.questions_db = QuestionRepository()
        self.penalty_db = PenaltyRepository()
        self.league_db = LeagueRepository()

    def get_standings(self, competition_code: str, league_id: int) -> list[StandingsItem]:
        standings_items = list()
        rider_polls = self.riders_poll_db.get_lineups(league_id, competition_code)
        question_polls = self.questions_poll_db.get_all_answers(
            league_id, competition_code, self.questions_db.get_questions_by_competition(competition_code))
        penalty_points = self.penalty_db.get_penalties(competition_code, league_id)
        for rider_poll in rider_polls:
            questions_poll = list(filter(lambda p: p.user_membership_id == rider_poll.user_membership_id, question_polls))
            user_id = self.league_db.get_user_id_from_membership(rider_poll.user_membership_id)
            user_penalty_points = list(filter(lambda p: p.user_id == user_id, penalty_points))
            user_penalty = int(user_penalty_points[0].points) if user_penalty_points else 0
            lineup_points = rider_poll.points
            answered_questions = len(questions_poll) > 0
            questions_points = questions_poll[0].points if answered_questions else 0
            total_points = lineup_points + questions_points - user_penalty
            standings_items.append(StandingsItem(
                position=0,
                user=rider_poll.username,
                points=total_points,
                value=reduce((lambda x, y: x + y), list(map(lambda l: l.value, rider_poll.riders))),
                lineup_points=lineup_points,
                questions_points=questions_points,
                penalty_points=user_penalty,
                answered_questions=answered_questions
            ))
        standings_items = sorted(standings_items, reverse=True, key=lambda item: item.points)
        for index, standings_item in enumerate(standings_items):
            standings_item.position = index + 1
        return standings_items

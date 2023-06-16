from app.database.repository.competition_repository import CompetitionRepository
from app.database.repository.league_repository import LeagueRepository
from app.database.repository.questions_poll_repository import QuestionsPollRepository
from app.database.repository.riders_poll_repository import RidersPollRepository
from app.model import Competition
from app.model.notification import Notification
from app.model.notification_code import NotificationCode


class NotificationRepository(object):
    def __init__(self):
        self.competition_db = CompetitionRepository()
        self.league_db = LeagueRepository()
        self.riders_poll_db = RidersPollRepository()
        self.questions_poll_db = QuestionsPollRepository()

    def get_notifications(self, token: str, league_id: int) -> list[Notification]:
        user_membership_id = self.league_db.get_user_membership(token, league_id)
        competitions = self.competition_db.get_competitions()
        return \
                self.get_lineup_not_done_notification(user_membership_id, competitions) \
                + self.get_questions_not_answered_notification(user_membership_id, competitions)

    def get_lineup_not_done_notification(self, user_membership_id: int, competitions: list[Competition]) -> list[
        Notification]:
        notifications = list()
        for competition in list(filter(lambda c: c.state == "NOT_STARTED", competitions)):
            if not self.riders_poll_db.fetch_user_lineups(user_membership_id, competition.code):
                notifications.append(Notification(NotificationCode.LINEUP_NOT_DONE, competition.code))
        return notifications

    def get_questions_not_answered_notification(self, user_membership_id: int, competitions: list[Competition]) -> list[
        Notification]:
        notifications = list()
        for competition in list(filter(lambda c: c.state == "NOT_STARTED", competitions)):
            if not self.questions_poll_db.fetch_user_answers(user_membership_id, competition.code):
                notifications.append(Notification(NotificationCode.QUESTIONS_NOT_ANSWERED, competition.code))
        return notifications

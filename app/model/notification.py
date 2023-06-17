from __future__ import annotations

from app.model import Competition
from app.model.notification_code import NotificationCode


class Notification(object):
    def __init__(self, code: NotificationCode, competition: Competition = None):
        self.code = code
        self.competition = competition

    def get_external_model(self) -> dict:
        return {
            "code": self.code.name,
            "competition": self.competition.get_external_model()
        }

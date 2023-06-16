from __future__ import annotations

from app.model.notification_code import NotificationCode


class Notification(object):
    def __init__(self, code: NotificationCode, competition_code: str = None):
        self.code = code
        self.competition_code = competition_code

    def get_external_model(self) -> dict:
        return {
            "code": self.code.name,
            "competition_code": self.competition_code
        }

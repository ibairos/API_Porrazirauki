from app.model.user_answer import UserAnswer


class AllAnswersItem(object):
    def __init__(self, user_membership_id: int, username: str, user_answers: list[UserAnswer], points):
        self.user_membership_id = user_membership_id
        self.username = username
        self.user_answers = user_answers
        self.points = points

    def get_external_model(self) -> dict:
        return {
            "username": self.username,
            "userAnswers": list(map(lambda ua: ua.get_external_model(), self.user_answers)),
            "points": self.points
        }

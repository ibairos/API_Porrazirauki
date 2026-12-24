class RaceResult(object):
    """A row of a classification, with the names as the results site writes them."""

    def __init__(self, name: str, team: str, position: int):
        self.name = name
        self.team = team
        self.position = position

    def get_external_model(self) -> dict:
        return {
            "name": self.name,
            "team": self.team,
            "position": self.position
        }

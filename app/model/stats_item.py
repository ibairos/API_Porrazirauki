class StatsItem(object):
    def __init__(self, ideal: bool, name: str, team: str, points: int, value: float, efficiency: float,
                 picked_percentage: float):
        self.ideal = ideal
        self.name = name
        self.team = team
        self.points = points
        self.value = value
        self.efficiency = efficiency
        self.picked_percentage = picked_percentage

    def get_external_model(self) -> dict:
        return {
            "ideal": self.ideal,
            "name": self.name,
            "team": self.team,
            "points": self.points,
            "value": self.value,
            "efficiency": self.efficiency,
            "pickedPercentage": self.picked_percentage
        }

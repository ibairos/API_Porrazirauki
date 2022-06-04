class StatsItem(object):
    def __init__(self, ideal: bool, name: str, team: str, country: str, points: int, value: float, efficiency: float,
                 picked_percentage: float, img: str, link: str):
        self.ideal = ideal
        self.name = name
        self.team = team
        self.country = country
        self.points = points
        self.value = value
        self.efficiency = efficiency
        self.picked_percentage = picked_percentage
        self.img = img
        self.link = link

    def get_external_model(self) -> dict:
        return {
            "ideal": self.ideal,
            "name": self.name,
            "team": self.team,
            "country": self.country,
            "points": self.points,
            "value": self.value,
            "efficiency": self.efficiency,
            "pickedPercentage": self.picked_percentage,
            "img": self.img,
            "link": self.link
        }

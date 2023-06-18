from collections import defaultdict

from app.database.repository.competition_repository import CompetitionRepository
from app.database.repository.standings_repository import StandingsRepository
from app.model.palmares_item import PalmaresItem


class PalmaresRepository(object):
    def __init__(self):
        self.competitions_db = CompetitionRepository()
        self.standings_db = StandingsRepository()

    def get_palmares(self, league_id: int) -> list[PalmaresItem]:
        competitions = self.competitions_db.get_competitions()
        standings_arrays = [self.standings_db.get_standings(c.code, league_id) for c in competitions]

        user_points = defaultdict(int)

        for standings_array in standings_arrays:
            for standings_item in standings_array:
                user_points[standings_item.user] += standings_item.points

        result_with_position = [
            PalmaresItem(idx + 1, user, points)
            for idx, (user, points) in enumerate(sorted(user_points.items(), key=lambda x: x[1], reverse=True))
        ]

        return result_with_position

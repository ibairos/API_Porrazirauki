from collections import defaultdict
from typing import Optional

from app.database.repository.competition_repository import CompetitionRepository
from app.database.repository.standings_repository import StandingsRepository
from app.model import PalmaresItem, PalmaresResult


class PalmaresRepository(object):
    def __init__(self):
        self.competitions_db = CompetitionRepository()
        self.standings_db = StandingsRepository()

    def get_palmares(self, league_id: int, kind: Optional[str] = None) -> list[PalmaresItem]:
        """Total points of every player, and their result in each finished competition.

        Of one kind of race, or of all of them.

        A running competition adds to the points but isn't a result yet, so
        nobody wins it before it ends.
        """
        # Keyed by name, not by user id: some players have two accounts (Google
        # and password) and have played some competitions with each.
        points: dict[str, int] = defaultdict(int)
        results: dict[str, list[PalmaresResult]] = defaultdict(list)

        all_standings = self.standings_db.get_all_standings(league_id)
        for competition in self.competitions_db.get_competitions():
            if kind not in (None, competition.kind):
                continue
            standings = all_standings.get(competition.code, [])
            for item in standings:
                points[item.user] += item.points
                if competition.state == "FINISHED":
                    # Unlike in the standings, players with the same points
                    # share the position: a tie at the top has two winners.
                    position = 1 + sum(other.points > item.points for other in standings)
                    results[item.user].append(PalmaresResult(competition.code, position, item.points))

        ranking = sorted(points.items(), key=lambda user_and_points: (-user_and_points[1], user_and_points[0] or ""))
        return [
            PalmaresItem(index + 1, user, user_points, results[user])
            for index, (user, user_points) in enumerate(ranking)
        ]

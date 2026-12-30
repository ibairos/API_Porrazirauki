from app.model.rider import Rider
from app.model.rider_and_synonyms import RiderAndSynonyms
from app.model.team_and_synonyms import TeamAndSynonyms

# The right one is nearly always among the first.
MAX_SUGGESTIONS = 20


class RidersPreview(object):
    """What a list of riders would change in a competition, before it changes anything."""
    def __init__(self, new: list[Rider], kept: list[tuple[Rider, Rider]], removed: list[tuple[Rider, int]],
                 unknown_riders: list[RiderAndSynonyms], unknown_teams: list[TeamAndSynonyms]):
        self.new = new
        # Each one as it is in the competition, and as it is on the list.
        self.kept = kept
        # Each one with how many lineups would lose it.
        self.removed = removed
        self.unknown_riders = unknown_riders
        self.unknown_teams = unknown_teams

    def get_external_model(self) -> dict:
        return {
            "newRiders": [self._describe(rider) for rider in self.new],
            "keptRiders": [{**self._describe(rider), "listedValue": listed.value} for rider, listed in self.kept],
            "removedRiders": [{**self._describe(rider), "lineups": lineups} for rider, lineups in self.removed],
            "unknownRiders": [self._suggest(rider) for rider in self.unknown_riders],
            "unknownTeams": [self._suggest(team) for team in self.unknown_teams],
        }

    @staticmethod
    def _describe(rider: Rider) -> dict:
        return {"name": rider.name, "team": rider.team, "value": rider.value}

    @staticmethod
    def _suggest(unknown) -> dict:
        external = unknown.get_external_model()
        return {**external, "synonyms": external["synonyms"][:MAX_SUGGESTIONS]}

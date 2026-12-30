from __future__ import annotations

from typing import Optional

from app.database.repository.exception import IncompleteResultsException
from app.model import Competition, RaceResult
from app.results.source import ResultsSource
from app.results.web import read

# The rankings of the feed that the game uses.
STAGE = "ite"
TEAM_TIME_TRIAL = "ttt"
OVERALL = "itg"
POINTS = "ipg"
MOUNTAINS = "img"
YOUTH = "ijg"
TEAMS = "etg"
COMBATIVE = "ice"


class AsoResults(ResultsSource):
    """The Tour, the Vuelta, Paris-Roubaix and Liège, from the feed behind their live race page.

    It is the timing itself: riders show up seconds after they cross the
    line. Right after the winner that is a handful of riders, and an overall
    classification of only those. So nothing is returned until everyone who
    started the stage has finished or abandoned.
    """

    def __init__(self, competition: Competition, site: str):
        super().__init__(competition)
        self.site = site
        self.files = {}

    def stage(self, stage: int) -> list[RaceResult]:
        # Riders who abandon are in the ranking too, with a position below 1,
        # so it has as many rows as riders were left the day before.
        rows = self._ranking(stage, STAGE)
        self._check_over(stage, rows, self._riders_before(stage), "riders")
        return [row for row in rows if row.position > 0]

    def overall(self, stage: int) -> list[RaceResult]:
        overall = self._ranking(stage, OVERALL)
        if self._ranking(stage, STAGE):
            self._check_over(stage, overall, self.stage(stage), "riders of the overall")
        else:
            teams = {rider.team for rider in self._teams_in_time_trial(stage)}
            self._check_over(stage, {rider.team for rider in overall}, teams, "teams of the overall")
        return overall

    def team_time_trial(self, stage: int) -> list[RaceResult]:
        positions = {row.team: row.position for row in self._teams_in_time_trial(stage)}
        return sorted((RaceResult(rider.name, rider.team, positions[rider.team]) for rider in self.overall(stage)),
                      key=lambda rider: rider.position)

    def final_overall(self) -> list[RaceResult]:
        return self.overall(self.competition.number_of_stages)

    def final_points(self) -> list[RaceResult]:
        return self._final(POINTS)

    def final_mountains(self) -> list[RaceResult]:
        return self._final(MOUNTAINS)

    def final_youth(self) -> list[RaceResult]:
        return self._final(YOUTH)

    def final_team(self) -> list[RaceResult]:
        winner = self._final(TEAMS)[:1]
        return [rider for rider in self.final_overall() if winner and rider.team == winner[0].team]

    def combative(self, stage: int) -> Optional[RaceResult]:
        riders = self._ranking(stage, COMBATIVE)
        return riders[0] if riders else super().combative(stage)

    def _final(self, kind: str) -> list[RaceResult]:
        last = self.competition.number_of_stages
        self.stage(last)
        return self._ranking(last, kind)

    def _teams_in_time_trial(self, stage: int) -> list[RaceResult]:
        rows = self._ranking(stage, TEAM_TIME_TRIAL)
        self._check_over(stage, rows, {rider.team for rider in self._riders_before(stage)}, "teams")
        return rows

    def _check_over(self, stage: int, done, expected, who: str) -> None:
        if not done or len(done) < len(expected):
            raise IncompleteResultsException(
                "{site} has {done} of the {expected} {who} in stage {stage}: it isn't over yet, or it was "
                "cancelled. Nothing was written, try again in some minutes.".format(
                    site=self.site, done=len(done), expected=len(expected), who=who, stage=stage))

    def _riders_before(self, stage: int) -> list[RaceResult]:
        """The riders left in the race when that stage started."""
        for previous in range(stage - 1, 0, -1):
            riders = self._ranking(previous, OVERALL)
            if riders:
                return riders
        return list(self._people(stage).values())

    def _ranking(self, stage: int, kind: str) -> list[RaceResult]:
        for entry in self._file(stage):
            # "A" marks the finish line; the others are taken along the way.
            if entry.get("type") == kind and "A" in entry.get("types", []) and "rankings" in entry:
                people = self._people(stage)
                rows = []
                for row in entry["rankings"]:
                    rider = people.get(row["$rider"].split(":")[-1])
                    rows.append(RaceResult(rider.name if rider else "number {}".format(row["bib"]),
                                           rider.team if rider else "", row["position"]))
                return sorted(rows, key=lambda row: row.position)
        return []

    def _people(self, stage: int) -> dict[str, RaceResult]:
        teams, riders = {}, {}
        for entry in self._file(stage):
            kind = entry.get("_bind", "").split("-")[0]
            if kind == "team":
                teams[entry["_id"]] = entry["name"]
            elif kind == "allCompetitors":
                riders[entry["_id"]] = entry
        return {key: RaceResult("{} {}".format(rider["firstname"], rider["lastname"]),
                                teams.get(rider["$team"].split(":")[-1], ""), 0)
                for key, rider in riders.items()}

    def _file(self, stage: int) -> list[dict]:
        if stage not in self.files:
            response = read("https://{}/api/rankingType-{}-{}".format(self.site, self.competition.year, stage))
            # No content: a year or a stage it doesn't have.
            self.files[stage] = response.json() if response.content else []
        return self.files[stage]

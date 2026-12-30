"""The rules of each kind of race: how big a team is and what every result is worth.

The web app gets them from ``GET /rules``, so this is the only copy. The tables
of points are Tropela's (tropela.eus).

Each competition can leave out some of its features (``FEATURES``), so its own
rules are ``Competition.rules``, not the ones of its kind.
"""
from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass, replace

GRAND_TOUR = "GRAND_TOUR"
ONE_WEEK = "ONE_WEEK"
ONE_DAY = "ONE_DAY"

QUESTIONS = "QUESTIONS"
CAPTAIN = "CAPTAIN"
COMBATIVE = "COMBATIVE"
LAST_RIDER = "LAST_RIDER"
FIRST_BASQUE = "FIRST_BASQUE"
JERSEYS = "JERSEYS"

# What the admin can switch off in a competition, and the rule that says it's off when it's 0.
FEATURES = {
    QUESTIONS: "question",
    CAPTAIN: "captain",
    COMBATIVE: "combative",
    LAST_RIDER: "last_rider",
    FIRST_BASQUE: "first_basque",
    JERSEYS: "jerseys",
}

# The "stage" with the points of the final classifications.
FINAL_STAGE = 0

# Budgets are whole millions; this absorbs the rounding of the stored values.
# Keep equal to BUDGET_ROUNDING in the web app (src/common/const.ts), or
# players will see lineups that their page allows rejected on save.
BUDGET_ROUNDING = 0.05


@dataclass(frozen=True)
class Rules:
    """Points by position, best first, or for the only one who gets them. 0 or empty: it doesn't score."""

    team_size: int
    budget: int  # in millions

    # The result of each stage. In a one-day race, of the race.
    stage: tuple[int, ...]
    first_basque: int  # of the final overall, or of the one-day race

    # After each stage but the last one, which counts with the final classifications.
    overall: tuple[int, ...] = ()
    team_time_trial: tuple[int, ...] = ()
    combative: int = 0

    final_overall: tuple[int, ...] = ()
    final_points: int = 0
    final_mountains: int = 0
    final_youth: int = 0
    final_team: int = 0  # for each rider of the winning team
    last_rider: int = 0  # of the final overall

    question: int = 0
    captain: bool = True
    jerseys: bool = True  # the players' ones, and the winner of the day

    # Possible, but a competition only has them if the admin says so.
    unusual_features: tuple[str, ...] = ()

    @property
    def features(self) -> list[str]:
        """The ones that these rules have."""
        return [feature for feature, rule in FEATURES.items() if getattr(self, rule)]

    @property
    def usual_features(self) -> list[str]:
        return [feature for feature in self.features if feature not in self.unusual_features]

    def only_with(self, features: Collection[str]) -> Rules:
        """The same rules without the rest of the features."""
        return replace(self, **{rule: type(getattr(self, rule))()  # 0 or False
                                for feature, rule in FEATURES.items() if feature not in features})

    def get_external_model(self) -> dict:
        return {
            "teamSize": self.team_size,
            "budget": self.budget,
            "stage": self.stage,
            "firstBasque": self.first_basque,
            "overall": self.overall,
            "teamTimeTrial": self.team_time_trial,
            "combative": self.combative,
            "finalOverall": self.final_overall,
            "finalPoints": self.final_points,
            "finalMountains": self.final_mountains,
            "finalYouth": self.final_youth,
            "finalTeam": self.final_team,
            "lastRider": self.last_rider,
            "question": self.question,
            "features": self.features,
            "usualFeatures": self.usual_features,
        }


# The final overall of a one-week race is worth the same as a one-day race.
SMALL_RACE = (250, 190, 150, 120, 100, 80, 70, 60, 50, 45, 40, 35, 30, 25, 20, 17, 15, 13, 11, 9, 7, 5, 3, 2, 1)

RULES: dict[str, Rules] = {
    GRAND_TOUR: Rules(
        team_size=12,
        budget=150,
        stage=(125, 80, 70, 60, 50, 40, 30, 25, 20, 17, 15, 13, 11, 9, 7, 5, 4, 3, 2, 1),
        overall=(30, 15, 10, 5, 2, 1),
        team_time_trial=(50, 25, 5),
        combative=25,
        final_overall=(500, 400, 325, 225, 190, 160, 135, 120, 105, 90, 75, 65, 55, 45, 35, 30, 25, 20, 15, 10, 7, 5,
                       3, 2, 1),
        final_points=100,
        final_mountains=100,
        final_youth=100,
        final_team=50,
        first_basque=100,
        last_rider=50,
        question=50,
    ),
    ONE_WEEK: Rules(
        team_size=8,
        budget=100,
        stage=(80, 60, 50, 40, 35, 30, 25, 22, 19, 17, 15, 13, 11, 9, 7, 5, 4, 3, 2, 1),
        overall=(20, 10, 7, 4, 2, 1),
        team_time_trial=(35, 15, 5),
        combative=15,
        final_overall=SMALL_RACE,
        final_points=75,
        final_mountains=75,
        final_youth=75,
        final_team=35,
        first_basque=50,
        last_rider=25,
        question=25,
    ),
    # With only one stage, the jerseys would just say who won it.
    ONE_DAY: Rules(team_size=8, budget=100, stage=SMALL_RACE, first_basque=40, question=25, jerseys=False,
                   unusual_features=(QUESTIONS,)),
}

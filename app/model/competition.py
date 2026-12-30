from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from app.common.rules import GRAND_TOUR, ONE_DAY, QUESTIONS, RULES, Rules

# Start times are typed and sent in the game's time zone, whatever the
# device's. The database holds them in UTC.
GAME_TIME_ZONE = ZoneInfo("Europe/Madrid")


class Competition(object):
    def __init__(self, name: str, year: int, state: str, code: str, number_of_stages: int, short_name: str,
                 logo_url: str, last_stage=-1, updating=False, starts_at: Optional[datetime] = None,
                 kind: str = GRAND_TOUR, mountain_stages: Optional[list[int]] = None,
                 features: Optional[list[str]] = None, any_question: bool = False,
                 points_updated_at: Optional[datetime] = None):
        self.name = name
        self.year = year
        self.state = state
        self.code = code
        self.number_of_stages = number_of_stages
        self.short_name = short_name
        self.last_stage = last_stage
        self.updating = updating
        self.logo_url = logo_url
        # Without one, the admin starts the competition by hand.
        self.starts_at = starts_at
        self.kind = kind
        # None while nobody has said which ones they are.
        self.mountain_stages = mountain_stages
        # None: the usual ones of its kind. ``rules`` says what they mean.
        self.features = features
        # Whether the admin has added at least one.
        self.any_question = any_question
        # The last time that anything changed the standings. None: not since that is noted.
        self.points_updated_at = points_updated_at

    def get_external_model(self) -> dict:
        return {
            "name": self.name,
            "year": self.year,
            "state": self.state,
            "code": self.code,
            "numberOfStages": self.number_of_stages,
            "shortName": self.short_name,
            "lastStage": self.last_stage,
            "updating": self.updating,
            "logoUrl": self.logo_url,
            "startsAt": self.starts_at.astimezone(GAME_TIME_ZONE).isoformat() if self.starts_at else None,
            "secondsToStart": self.seconds_to_start,
            "kind": self.kind,
            "teamSize": self.rules.team_size,
            "budget": self.rules.budget,
            "mountainStages": self.mountain_stages,
            "features": self.rules.features,
            "hasQuestions": self.has_questions,
            "pointsUpdatedAt": self.points_updated_at.isoformat() if self.points_updated_at else None
        }

    @property
    def seconds_to_start(self) -> Optional[int]:
        """What is left to play, for a countdown that doesn't trust the device's clock."""
        if self.state != "NOT_STARTED" or self.starts_at is None:
            return None
        return max(0, math.ceil((self.starts_at - datetime.now(timezone.utc)).total_seconds()))

    @property
    def race(self) -> str:
        """The code without the year: "tour_de_france"."""
        return self.code.replace("_{}".format(self.year), "")

    @property
    def rules(self) -> Rules:
        """The ones of its kind, without the features that this one doesn't have."""
        rules = RULES[self.kind]
        return rules.only_with(rules.usual_features if self.features is None else self.features)

    @property
    def has_questions(self) -> bool:
        """Something to answer. Until the admin adds the first one, nobody should be sent to an empty page."""
        return self.any_question and QUESTIONS in self.rules.features

    @property
    def one_day(self) -> bool:
        """Only one stage, so no overall and no other classifications."""
        return self.kind == ONE_DAY

    def has_stage(self, stage: int) -> bool:
        """0 is the final classifications."""
        return (1 if self.one_day else 0) <= stage <= self.number_of_stages

    @staticmethod
    def from_db_object(db_object: dict) -> Competition:
        """The competition as it is now: started once its start time has passed.

        Every reader of a competition comes through here, so nothing has to
        run at the start time for lineups to close and to become visible.
        """
        state = db_object.get("state")
        starts_at, points_updated_at = (
            time.replace(tzinfo=timezone.utc) if time else None
            for time in (db_object.get("starts_at"), db_object.get("points_updated_at")))
        if state == "NOT_STARTED" and starts_at is not None and starts_at <= datetime.now(timezone.utc):
            state = "STARTED"
        mountain_stages, features = db_object.get("mountain_stages"), db_object.get("features")
        return Competition(db_object.get("name"), db_object.get("year"), state, db_object.get("code"),
                           db_object.get("number_of_stages"), db_object.get("short_name"), db_object.get("logo_url"),
                           db_object.get("last_stage"), db_object.get("updating"), starts_at, db_object["kind"],
                           None if mountain_stages is None else [int(s) for s in mountain_stages.split(",") if s],
                           None if features is None else [f for f in features.split(",") if f],
                           bool(db_object.get("any_question")), points_updated_at)

    @staticmethod
    def from_external_model(external: dict) -> Competition:
        """Raises ValueError if something is missing or makes no sense."""
        kind = external.get("kind", GRAND_TOUR)
        if kind not in RULES:
            raise ValueError(f"Not a kind of race: {kind}")
        year, number_of_stages = external.get("year"), 1 if kind == ONE_DAY else external.get("numberOfStages")
        # The rules depend on them: with one missing, not even the list of competitions could be read.
        if type(year) is not int or type(number_of_stages) is not int:
            raise ValueError(f"Not a year and a number of stages: {year}, {number_of_stages}")
        return Competition(
            external.get("name"),
            year,
            external.get("state"),
            external.get("code"),
            number_of_stages,
            external.get("shortName"),
            external.get("logoUrl"),
            external.get("lastStage", -1),
            external.get("updating", False),
            parse_start(external.get("startsAt")),
            kind,
            parse_stages(external.get("mountainStages")),
            parse_features(external.get("features"), kind),
        )


def parse_start(text: Optional[str]) -> Optional[datetime]:
    """"2027-05-08T13:00", in the game's time zone unless it says another one."""
    if not text:
        return None
    # Only a date would mean midnight, hours before anyone expects it to close.
    if not isinstance(text, str) or "T" not in text:
        raise ValueError(f"Not a date and time: {text}")
    starts_at = datetime.fromisoformat(text)
    if starts_at.tzinfo is None:
        starts_at = starts_at.replace(tzinfo=GAME_TIME_ZONE)
    return starts_at.astimezone(timezone.utc)


def parse_stages(stages: Optional[list[int]]) -> Optional[list[int]]:
    if stages is None:
        return None
    if not isinstance(stages, list) or not all(type(stage) is int and stage > 0 for stage in stages):
        raise ValueError(f"Not a list of stages: {stages}")
    return sorted(set(stages))


def parse_features(features: Optional[list[str]], kind: str) -> Optional[list[str]]:
    if features is None:
        return None
    possible = RULES[kind].features
    if not isinstance(features, list) or not all(feature in possible for feature in features):
        raise ValueError(f"Not a list of features of {kind}: {features}")
    return [feature for feature in possible if feature in features]

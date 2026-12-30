from __future__ import annotations

import math
from dataclasses import replace
from datetime import datetime, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from app.common.rules import GRAND_TOUR, ONE_DAY, RULES, Rules

# Start times are typed and sent in the game's time zone, whatever the
# device's. The database holds them in UTC.
GAME_TIME_ZONE = ZoneInfo("Europe/Madrid")


class Competition(object):
    def __init__(self, name: str, year: int, state: str, code: str, number_of_stages: int, short_name: str,
                 logo_url: str, last_stage=-1, updating=False, starts_at: Optional[datetime] = None,
                 kind: str = GRAND_TOUR, mountain_stages: Optional[list[int]] = None):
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
            "mountainStages": self.mountain_stages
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
        rules = RULES[self.kind]
        # The ones until 2026 were played without these points. Scoring a stage
        # of theirs again must not add them.
        return rules if self.year >= 2027 else replace(rules, combative=0, last_rider=0)

    @property
    def one_day(self) -> bool:
        """Only one stage, so no overall, no other classifications and no questions."""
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
        starts_at = db_object.get("starts_at")
        if starts_at is not None:
            starts_at = starts_at.replace(tzinfo=timezone.utc)
            if state == "NOT_STARTED" and starts_at <= datetime.now(timezone.utc):
                state = "STARTED"
        mountain_stages = db_object.get("mountain_stages")
        return Competition(db_object.get("name"), db_object.get("year"), state, db_object.get("code"),
                           db_object.get("number_of_stages"), db_object.get("short_name"), db_object.get("logo_url"),
                           db_object.get("last_stage"), db_object.get("updating"), starts_at, db_object["kind"],
                           None if mountain_stages is None else [int(s) for s in mountain_stages.split(",") if s])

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

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Optional
from zoneinfo import ZoneInfo

# Start times are typed and sent in the game's time zone, whatever the
# device's. The database holds them in UTC.
GAME_TIME_ZONE = ZoneInfo("Europe/Madrid")


class Competition(object):
    def __init__(self, name: str, year: int, state: str, code: str, number_of_stages: int, short_name: str,
                 logo_url: str, last_stage=-1, updating=False, starts_at: Optional[datetime] = None):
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
            "secondsToStart": self.seconds_to_start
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
        return Competition(db_object.get("name"), db_object.get("year"), state, db_object.get("code"),
                           db_object.get("number_of_stages"), db_object.get("short_name"), db_object.get("logo_url"),
                           db_object.get("last_stage"), db_object.get("updating"), starts_at)

    @staticmethod
    def from_external_model(external: dict) -> Competition:
        """Raises ValueError if ``startsAt`` isn't a date and time."""
        return Competition(
            external.get("name"),
            external.get("year"),
            external.get("state"),
            external.get("code"),
            external.get("numberOfStages"),
            external.get("shortName"),
            external.get("logoUrl"),
            external.get("lastStage", -1),
            external.get("updating", False),
            parse_start(external.get("startsAt")),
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

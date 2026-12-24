"""Brings the teams and riders of a season into the database.

    python -m app.season 2027          # shows what it would do
    python -m app.season 2027 --apply  # does it, all or nothing

It can be run again at any moment: what is already there stays as it is.
"""
from __future__ import annotations

import argparse
import sys

from app import app
from app.database import transaction
from app.database.repository.exception import APIException
from app.database.repository.rider_repository import RiderRepository
from app.season.plan import SeasonPlan, plan_season
from app.season.repository import SeasonRepository
from app.season.sources import add_names_and_photos, read_teams


def run(year: int, apply: bool) -> SeasonPlan:
    print("Reading the teams, their riders and the photos. It takes a couple of minutes...", flush=True)
    rosters = read_teams(year)
    add_names_and_photos([rider for team in rosters for rider in team.riders])
    with app.app_context(), transaction():
        riders_db, season_db = RiderRepository(), SeasonRepository()
        plan = plan_season(year, rosters, season_db.get_teams(year - 1, year), riders_db.get_all_rider_entities(),
                           riders_db.get_synonyms())
        if apply:
            season_db.save(plan)
    return plan


def show(plan: SeasonPlan) -> None:
    def section(title: str, lines: list[str]) -> None:
        print("\n{}: {}".format(title, len(lines)), *lines, sep="\n  ")

    print("\nAlready there: {} teams and {} riders.".format(plan.known_teams, plan.known_riders))
    section("New teams of {}".format(plan.year), [
        " = ".join((team.name, *team.synonyms)) for team in plan.teams])
    section("Teams of {} that the UCI doesn't list: gone, renamed or not registered yet".format(plan.year - 1),
            plan.missing_teams)
    section("New riders", ["{}, {}{}".format(rider.name, rider.country, "" if rider.img else " (no photo)")
                           for rider in plan.riders])
    print("\nPhotos for riders without one that works: {}".format(len(plan.photos)))
    section("To check by hand, as nothing is done for these", plan.checks)
    if plan.checks:
        print("If it's the same rider, add the name as a synonym. If it isn't, create the rider. Then run this again.")
    if any(rider.country == "Spain" for rider in plan.riders):
        print("\nThe new Spanish riders who are Basque have to be marked in the admin's Basqueness page.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.season", description=__doc__.split("\n")[0])
    parser.add_argument("year", type=int)
    parser.add_argument("--apply", action="store_true", help="write it; without this it only shows it")
    args = parser.parse_args()
    try:
        show(run(args.year, args.apply))
    except APIException as error:
        sys.exit(error.description)
    print("\nSaved." if args.apply else "\nNothing was written. Add --apply to do it.")


if __name__ == "__main__":
    main()

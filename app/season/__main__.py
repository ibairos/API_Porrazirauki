"""Brings the teams and riders of a season into the database.

    python -m app.season 2027          # shows what it would do
    python -m app.season 2027 --apply  # does it, all or nothing

Run it again whenever there may be something new. It only writes what changed
since the last time, and that can be nothing at all.
"""
from __future__ import annotations

import argparse
import sys

from app import app
from app.database import transaction
from app.database.repository.exception import APIException
from app.database.repository.rider_repository import RiderRepository
from app.season.plan import SeasonPlan, plan_season, same_name
from app.season.repository import SeasonRepository
from app.season.sources import add_names_and_photos, read_teams


def run(year: int, apply: bool) -> SeasonPlan:
    print("Reading the teams, their riders and the photos. It takes a couple of minutes...", flush=True)
    rosters = read_teams(year)
    add_names_and_photos([rider for team in rosters for rider in team.riders])
    with app.app_context(), transaction():
        riders_db, season_db = RiderRepository(), SeasonRepository()
        teams = season_db.get_teams(year)  # first, as it waits for any other run to end
        plan = plan_season(year, rosters, teams, riders_db.get_all_rider_entities(), riders_db.get_synonyms(),
                           season_db.get_cq_ids())
        if apply:
            season_db.save(plan)
    return plan


def show(plan: SeasonPlan) -> None:
    def section(title: str, lines: list[str]) -> None:
        if lines:
            print("\n{}: {}".format(title, len(lines)), *lines, sep="\n  ")

    print("\nAlready there: {} teams and {} riders.".format(plan.known_teams, plan.known_riders))
    section("New teams of {}".format(plan.year), [
        " = ".join((team.name, *team.synonyms)) + (
            " (before: {})".format(plan.before[team.link]) if team.link in plan.before else "") for team in plan.teams])
    section("Teams that change", [
        "{} -> {}".format(team.name, after.name) if team.name != after.name else "{}: only its link".format(team.name)
        for team, after in plan.changed_teams])
    section("New riders", ["{}, {}{}".format(rider.name, rider.country, "" if rider.img else " (no photo)")
                           for rider in plan.riders])
    if plan.recognized:
        print("\nRiders of the game who get their number in CQ Ranking: {}".format(len(plan.recognized)))
    section("Of them, those whose name isn't the same", [
        "{} = {}".format(rider.name, person.name) for rider, person in plan.recognized if not same_name(rider, person)])
    section("Riders who change country", [
        "{}: {} -> {}".format(rider.name, rider.country, country) for rider, country in plan.countries])
    if plan.photos:
        print("\nPhotos for riders without one that works: {}".format(len(plan.photos)))
    if not plan.changes:
        print("\nNothing new: everything is up to date.")

    section("Teams of {} that nobody continues, or not yet".format(plan.year - 1), plan.missing_teams)
    section("Teams of {} that aren't in the lists any more. They stay as they are".format(plan.year), plan.gone_teams)
    section("To check by hand, as nothing is done for these", plan.checks)
    if plan.checks:
        print("If it's the same rider, add the name as a synonym. If it isn't, create the rider, with something "
              "else in the name if there is one called the same. Then run this again.")
    if any(rider.country == "Spain" for rider in plan.riders):
        print("\nThe new Spanish riders who are Basque have to be marked in the admin's Basqueness page.")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.season", description=__doc__.split("\n")[0])
    parser.add_argument("year", type=int)
    parser.add_argument("--apply", action="store_true", help="write it; without this it only shows it")
    args = parser.parse_args()
    try:
        plan = run(args.year, args.apply)
    except APIException as error:
        sys.exit(error.description)
    show(plan)
    if plan.changes:
        print("\nSaved." if args.apply else "\nNothing was written. Add --apply to do it.")


if __name__ == "__main__":
    main()

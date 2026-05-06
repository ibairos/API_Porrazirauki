"""
Overwrites the `img`, `country` and `link` fields of all riders in the database
using the data scraped in `teams/teams_<year>.json`.

Riders are matched the same way `new_riders_and_teams.py` matches them during
seeding: by the transposed preferred name, looked up via `rider_names` and
`rider_name_synonyms` tables. This way, riders that were previously seeded under
a different link format (or a synonym name) are still found and updated.

Usage:
    python update_riders_img_country.py
"""
from __future__ import annotations
import json
import pymysql


YEAR = 2026
PCS_BASE_URL = "https://www.procyclingstats.com/"


def to_absolute_url(url: str | None) -> str | None:
    """Prepend PCS_BASE_URL to a relative PCS path. Returns None if url is
    None/empty, returns url unchanged if it is already absolute."""
    if not url:
        return url
    if url.startswith("http://") or url.startswith("https://"):
        return url
    return f"{PCS_BASE_URL}{url.lstrip('/')}"


def get_db_connection() -> pymysql.Connection:
    return pymysql.connect(
        host="localhost",
        user="pz",
        password="***REMOVED***",
        db="porrazirauki",
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )


def transpose_name(name: str) -> str:
    """Same logic as `new_riders_and_teams.py` — turns 'POGAČAR Tadej' into
    'Tadej POGAČAR'. Moves the ALL-CAPS surname (which appears first on PCS)
    to the end."""
    if not name:
        return name
    words = name.split(" ")
    for index, word in enumerate(words):
        if not word.isupper():
            x = index
            return " ".join([*words[x:], *words[:x]])
    return name


def get_rider_name_id(connection: pymysql.Connection, name: str) -> int | None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT id FROM rider_names WHERE name = %s", (name,))
        row = cursor.fetchone()
        if row and row.get("id") is not None:
            return row["id"]
        cursor.execute(
            "SELECT preferred_name_id FROM rider_name_synonyms WHERE synonym = %s",
            (name,),
        )
        row = cursor.fetchone()
        return row["preferred_name_id"] if row else None


def get_rider_id(connection: pymysql.Connection, rider_name: str) -> int | None:
    name_id = get_rider_name_id(connection, rider_name)
    if name_id is None:
        return None
    with connection.cursor() as cursor:
        cursor.execute("SELECT id FROM riders WHERE rider_name_id = %s", (name_id,))
        row = cursor.fetchone()
        return row["id"] if row else None


def update_rider_by_id(
    connection: pymysql.Connection, rider_id: int, link: str, img: str, country: str
) -> int:
    with connection.cursor() as cursor:
        sql = "UPDATE riders SET img = %s, country = %s, link = %s WHERE id = %s"
        cursor.execute(sql, (img, country, link, rider_id))
        connection.commit()
        return cursor.rowcount


def update_all_riders(year: int) -> None:
    with open(f"teams/teams_{year}.json", "r") as f:
        teams = json.load(f)

    connection = get_db_connection()

    total_updated = 0
    total_not_found = 0
    total_missing_data = 0

    for team in teams:
        for rider in team.get("riders", []):
            link = to_absolute_url(rider.get("link"))
            img = to_absolute_url(rider.get("img"))
            country = rider.get("country") or ""
            preferred_name = rider.get("preferred_name") or ""

            if not preferred_name:
                continue

            rider_name = transpose_name(preferred_name)

            if not img and not country:
                total_missing_data += 1
                print(f"  [skip] {rider_name} -> no img and no country scraped")
                continue

            rider_id = get_rider_id(connection, rider_name)
            if rider_id is None:
                total_not_found += 1
                print(f"  [not found] {rider_name} (link={link})")
                continue

            update_rider_by_id(connection, rider_id, link, img, country)
            total_updated += 1
            print(
                f"  [ok] {rider_name} -> img={'yes' if img else 'no'}, country='{country}', link='{link}'"
            )

    connection.close()

    print("")
    print("=" * 60)
    print(f"Updated: {total_updated}")
    print(f"Not found in DB: {total_not_found}")
    print(f"Skipped (no data scraped): {total_missing_data}")


if __name__ == "__main__":
    update_all_riders(YEAR)

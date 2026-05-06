from __future__ import annotations
import json
import pymysql
from pyjarowinkler import distance

PCS_BASE_URL = "https://www.procyclingstats.com/"


def to_absolute_url(url: str | None) -> str | None:
    """Prepend PCS_BASE_URL to a relative PCS path. Returns None if url is
    None/empty, returns url unchanged if it is already absolute."""
    if not url:
        return url
    if url.startswith("http://") or url.startswith("https://"):
        return url
    return f"{PCS_BASE_URL}{url.lstrip('/')}"


class PCSRider(object):
    def __init__(self, preferred_name: str, link: str, img: str, country: str):
        self.preferred_name = preferred_name
        self.link = to_absolute_url(link)
        self.img = to_absolute_url(img)
        self.country = country

    @staticmethod
    def from_external_model(external: dict) -> PCSRider:
        return PCSRider(external.get("preferred_name"), external.get("link"), external.get("img"),
                        external.get("country"))

class PCSTeam(object):
    def __init__(self, name: str, link: str, img: str, riders: list[PCSRider]):
        self.name = name
        self.link = to_absolute_url(link)
        self.img = to_absolute_url(img)
        self.riders = riders

    @staticmethod
    def from_external_model(external: dict) -> PCSTeam:
        return PCSTeam(
            external.get("name"),
            external.get("link"),
            external.get("img"),
            list(map(lambda r: PCSRider.from_external_model(r), external.get("riders"))),
        )

def get_db_connection() -> pymysql.Connection:
    return pymysql.connect(host="localhost",
                           user="pz",
                           password="***REMOVED***",
                           db="porrazirauki",
                           charset="utf8mb4",
                           cursorclass=pymysql.cursors.DictCursor)

def get_rider_name_id(connection: pymysql.Connection, name: str) -> int:
    with connection.cursor() as cursor:
        sql = "SELECT id FROM rider_names WHERE name=%s"
        cursor.execute(sql, (name,))
        name_id = cursor.fetchone()
        if name_id is not None and name_id["id"] is not None:
            return name_id["id"]
        sql = "SELECT preferred_name_id FROM rider_name_synonyms WHERE synonym=%s"
        cursor.execute(sql, (name,))
        synonym_name_id = cursor.fetchone()
        return synonym_name_id["preferred_name_id"] if synonym_name_id is not None else None

def get_rider_id(connection: pymysql.Connection, rider_name: str) -> int:
    name_id = get_rider_name_id(connection, rider_name)
    with connection.cursor() as cursor:
        sql = "SELECT * FROM riders WHERE rider_name_id=%s"
        cursor.execute(sql, (name_id,))
        rider = cursor.fetchone()
        return rider["id"] if rider is not None else None

def save_team_name(connection: pymysql.Connection, team: PCSTeam) -> int:
    with connection.cursor() as cursor:
        sql = "INSERT INTO team_names (name) VALUES (%s)"
        cursor.execute(sql, (team.name,))
        cursor.connection.commit()
        return cursor.lastrowid

def save_team(connection: pymysql.Connection, team: PCSTeam) -> int:
    team_name_id = save_team_name(connection, team)
    with connection.cursor() as cursor:
        sql = "INSERT INTO teams (team_name_id, link, img, year) VALUES (%s, %s, %s, %s)"
        cursor.execute(sql, (team_name_id, team.link, team.img, 2026))
        cursor.connection.commit()
        return cursor.lastrowid

def save_rider(connection: pymysql.Connection, rider: PCSRider, rider_name: str):
    with connection.cursor() as cursor:
        sql = "INSERT INTO rider_names (name) VALUES (%s)"
        cursor.execute(sql, (rider_name,))
        rider_name_id = cursor.lastrowid
        sql = "INSERT INTO riders (rider_name_id, country, link, img) VALUES (%s, %s, %s, %s)"
        cursor.execute(sql, (rider_name_id, rider.country, rider.link, rider.img))
        cursor.connection.commit()

def transpose_name(name: str) -> str:
    words = name.split(" ")
    for index, word in enumerate(words):
        if not word.isupper():
            x = index
            return " ".join([*words[x:], *words[:x]])

def get_all_rider_names(connection: pymysql.Connection) -> dict[str, dict]:
    with connection.cursor() as cursor:
        rider_names = dict()
        sql = "SELECT * FROM rider_names"
        cursor.execute(sql)
        for rider_name in cursor.fetchall():
            rider_names[rider_name["name"]] = {"id": rider_name["id"], "name": rider_name["name"]}
        sql = "SELECT * FROM rider_name_synonyms"
        cursor.execute(sql)
        for rider_synonym in cursor.fetchall():
            rider_names[rider_synonym["synonym"]] = {"id": rider_synonym["preferred_name_id"], "name": rider_synonym["synonym"]}
        return rider_names

def calculate_rider_synonyms(connection: pymysql.Connection, name: str) -> dict[str, dict]:
    new_rider_names: dict[str, dict] = get_all_rider_names(connection)
    for key, rider_name_obj in new_rider_names.items():
        rider_name_obj["distance"] = distance.get_jaro_distance(name, key, winkler=True, scaling=0.01)
    return {k: v for k, v in sorted(new_rider_names.items(), key=lambda item: item[1]["distance"])}

def add_synonym(connection: pymysql.Connection, synonym: str, preferred_name_id: int):
    with connection.cursor() as cursor:
        sql = "INSERT INTO rider_name_synonyms (synonym, preferred_name_id) VALUES (%s, %s)"
        cursor.execute(sql, (synonym, preferred_name_id))
        cursor.connection.commit()

def get_rider_synonyms(connection: pymysql.Connection, rider_name: str, team: PCSTeam) -> bool:
    print(">>>> " + rider_name + " - " + team.name + " <<<<")
    print("")
    synonyms = list(calculate_rider_synonyms(connection, rider_name).values())[-50:]
    synonyms.reverse()
    for index, s in enumerate(synonyms):
        print(str(index + 1) + " -> " + str(s["name"]))
    print("")
    print(">>>> Select ID: ")
    selected_synonym_order = int(input())
    if (selected_synonym_order != 0):
        add_synonym(connection, rider_name, synonyms[selected_synonym_order - 1]["id"])
        print("Added: " + rider_name + " -> " + synonyms[selected_synonym_order - 1]["name"])
        return True
    else:
        return False

def add_riders(connection: pymysql.Connection, parsed_teams: list[PCSTeam]) -> None:
    for team in parsed_teams:
        for rider in team.riders:
            rider_name = transpose_name(rider.preferred_name)
            rider_id = get_rider_id(connection, rider_name)
            if rider_id is None:
                rider_present = get_rider_synonyms(connection, rider_name, team)
                if not rider_present:
                    save_rider(connection, rider, rider_name)
                    print(f'Saved {rider.link}')

def add_teams(connection: pymysql.Connection, parsed_teams: list[PCSTeam]) -> None:
    for team in parsed_teams:
        save_team(connection, team)

def write_teams_to_db(year: int):
    with open(f'teams/teams_{year}.json', 'r') as json_file:
        teams = json.load(json_file)
    parsed_teams = list(map(lambda t: PCSTeam.from_external_model(t), teams))
    db_connection = get_db_connection()
    add_riders(db_connection, parsed_teams)
    #add_teams(db_connection, parsed_teams)


write_teams_to_db(2026)

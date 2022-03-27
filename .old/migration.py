import json
import pymysql
from pyjarowinkler import distance

old_db_connection: pymysql.Connection = pymysql.connect(host="localhost",
                                                        user="pz",
                                                        password="***REMOVED***",
                                                        db="porrazirauki",
                                                        charset="utf8mb4",
                                                        cursorclass=pymysql.cursors.DictCursor)
new_db_connection: pymysql.Connection = pymysql.connect(host="localhost",
                                                        user="pz",
                                                        password="***REMOVED***",
                                                        db="porrazirauki2",
                                                        charset="utf8mb4",
                                                        cursorclass=pymysql.cursors.DictCursor)


# Users
def migrate_users():
    with old_db_connection.cursor() as old_cursor:
        with new_db_connection.cursor() as new_cursor:
            sql = "SELECT * FROM users"
            old_cursor.execute(sql)
            users = old_cursor.fetchall()
            for user in users:
                insert_sql = "INSERT INTO users " \
                             "(id, name, email, method, photo_url, uid, token, sign_up_date, sign_in_date) " \
                             "values " \
                             "(%s, %s, %s, %s, %s, %s, %s, %s, %s)"
                new_cursor.execute(insert_sql, (
                    user["id"], user["name"], user["email"], user["method"], user["photo_url"], user["uid"],
                    user["token"],
                    user["sign_up_date"], user["sign_in_date"]))
                new_cursor.connection.commit()
            sql = "SELECT * FROM users"
            new_cursor.execute(sql)
            new_users = new_cursor.fetchall()
            print(new_users)


def migrate_competitions():
    with old_db_connection.cursor() as old_cursor:
        with new_db_connection.cursor() as new_cursor:
            sql = "SELECT * FROM competitions"
            old_cursor.execute(sql)
            competitions = old_cursor.fetchall()
            for competition in competitions:
                insert_sql = "INSERT INTO competitions " \
                             "(id, name, year, state, code, number_of_stages, short_name, last_stage, updating, logo_url) " \
                             "values " \
                             "(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
                new_cursor.execute(insert_sql, (
                    competition["id"], " ".join(competition["name"].split(" ")[:-1]), competition["year"], "FINISHED",
                    competition["code"], 21, competition["name"].split(" ")[0], -1, False, ""))
                new_cursor.connection.commit()
            sql = "SELECT * FROM competitions"
            new_cursor.execute(sql)
            new_competitions = new_cursor.fetchall()
            print(new_competitions)


def migrate_leagues():
    with old_db_connection.cursor() as old_cursor:
        with new_db_connection.cursor() as new_cursor:
            sql = "SELECT * FROM leagues"
            old_cursor.execute(sql)
            leagues = old_cursor.fetchall()
            for league in leagues:
                insert_sql = "INSERT INTO leagues " \
                             "(id, name, private, members, creation_date, last_sign_in_date)" \
                             "values " \
                             "(%s, %s, FALSE, 44, %s, %s)"
                new_cursor.execute(insert_sql,
                                   (league["id"], league["name"], league["creation_date"], league["last_sign_in_date"]))
                new_cursor.connection.commit()
            sql = "SELECT * FROM leagues"
            new_cursor.execute(sql)
            new_leagues = new_cursor.fetchall()
            print(new_leagues)


def add_memberships():
    with new_db_connection.cursor() as new_cursor:
        sql = "SELECT * FROM users"
        new_cursor.execute(sql)
        users = new_cursor.fetchall()
        for user in users:
            insert_sql = "INSERT INTO user_memberships (user_id, league_id) VALUES (%s, 1)"
            new_cursor.execute(insert_sql, (user["id"],))
        new_cursor.connection.commit()


def add_questions_and_answers():
    with old_db_connection.cursor() as old_cursor:
        with new_db_connection.cursor() as new_cursor:
            sql = "SELECT * FROM questions"
            old_cursor.execute(sql)
            questions = old_cursor.fetchall()
            for question in questions:
                question_sql = "INSERT INTO questions (id, competition_id, text, state) " \
                               "VALUES (%s, %s, %s, %s)"
                new_cursor.execute(question_sql,
                                   (question["id"], question["competition_id"], question["question"], question["state"]))
                answer_1_sql = "INSERT INTO answers (question_id, text) VALUES (%s, %s)"
                new_cursor.execute(answer_1_sql, (question["id"], question["answer_1"]))
                answer_1_id = new_cursor.lastrowid
                answer_2_sql = "INSERT INTO answers (question_id, text) VALUES (%s, %s)"
                new_cursor.execute(answer_2_sql, (question["id"], question["answer_2"]))
                answer_2_id = new_cursor.lastrowid
                answer_3_sql = "INSERT INTO answers (question_id, text) VALUES (%s, %s)"
                new_cursor.execute(answer_3_sql, (question["id"], question["answer_3"]))
                answer_3_id = new_cursor.lastrowid
                add_answer_id_sql = "UPDATE questions SET answer_id=%s WHERE id=%s"
                if question["answer"] == 1:
                    answer_id = answer_1_id
                elif question["answer"] == 2:
                    answer_id = answer_2_id
                elif question["answer"] == 3:
                    answer_id = answer_3_id
                else:
                    raise Exception("Answer not found")
                new_cursor.execute(add_answer_id_sql, (answer_id, question["id"]))

                polls_sql = "SELECT * FROM answers WHERE question_id=%s"
                old_cursor.execute(polls_sql, (question["id"],))
                old_polls = old_cursor.fetchall()
                for poll in old_polls:
                    if poll["answer"] == 1:
                        poll_answer_id = answer_1_id
                    elif poll["answer"] == 2:
                        poll_answer_id = answer_2_id
                    elif poll["answer"] == 3:
                        poll_answer_id = answer_3_id
                    else:
                        raise Exception("Answer not found")
                    add_poll_sql = "INSERT INTO questions_poll (user_id, question_id, competition_id, answer) " \
                                   "VALUES (%s, %s, %s, %s)"
                    new_cursor.execute(add_poll_sql,
                                       (poll["user_id"], poll["question_id"], poll["competition_id"], poll_answer_id))
            new_cursor.connection.commit()


def get_team_id(name: str, year: int) -> int:
    with new_db_connection.cursor() as cursor:
        sql = "SELECT * FROM teams WHERE name=%s AND year=%s"
        cursor.execute(sql, (name, year))
        team = cursor.fetchone()
        return team["id"] if team is not None else None


def get_rider_id(name: str) -> int:
    with new_db_connection.cursor() as cursor:
        sql = "SELECT * FROM riders WHERE rider_name_id IN (SELECT id FROM rider_names WHERE name=%s)"
        cursor.execute(sql, (name,))
        rider = cursor.fetchone()
        return rider["id"] if rider is not None else None


def save_team(name: str, link: str, img: str, year: int):
    with new_db_connection.cursor() as cursor:
        sql = "INSERT INTO teams (name, link, img, year) VALUES (%s, %s, %s, %s)"
        cursor.execute(sql, (name, link, img, year))
        cursor.connection.commit()


def save_rider(rider: dict, rider_name: str):
    with new_db_connection.cursor() as cursor:
        sql = "INSERT INTO rider_names (name) VALUES (%s)"
        cursor.execute(sql, (rider_name,))
        rider_name_id = cursor.lastrowid
        sql = "INSERT INTO riders (rider_name_id, country, link, img) VALUES (%s, %s, %s, %s)"
        cursor.execute(sql, (rider_name_id, rider["country"], rider["link"], rider.get("img")))
        cursor.connection.commit()


def transpose_name(name: str) -> str:
    words = name.split(" ")
    for index, word in enumerate(words):
        if not word.isupper():
            x = index
            return " ".join([*words[x:], *words[:x]])


def add_teams(year: int) -> None:
    f = open("teams_" + str(year) + ".txt", "r")
    teams = json.load(f)
    f.close()
    for team in teams:
        team_id = get_team_id(team["name"], year)
        if team_id is None:
            save_team(team["name"], team["link"], team.get("img"), year)
        for rider in team["riders"]:
            rider_name = transpose_name(rider["preferred_name"])
            rider_id = get_rider_id(rider_name)
            if rider_id is None:
                save_rider(rider, rider_name)


def get_old_riders() -> list:
    with old_db_connection.cursor() as cursor:
        sql = "SELECT * FROM riders"
        cursor.execute(sql)
        return cursor.fetchall()


def get_new_rider_names() -> dict[str, dict]:
    with new_db_connection.cursor() as cursor:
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


def get_rider_name(name: str) -> str:
    with new_db_connection.cursor() as cursor:
        sql = "SELECT * FROM rider_names WHERE name=%s"
        cursor.execute(sql, (name,))
        rider_name = cursor.fetchone()
        return rider_name["name"] if rider_name is not None else None


def get_rider_synonym(name: str) -> str:
    with new_db_connection.cursor() as cursor:
        sql = "SELECT * FROM rider_name_synonyms WHERE synonym=%s"
        cursor.execute(sql, (name,))
        rider_name = cursor.fetchone()
        return rider_name["synonym"] if rider_name is not None else None


def calculate_rider_synonyms(name: str) -> dict[str, dict]:
    new_rider_names: dict[str, dict] = get_new_rider_names()
    for key, rider_name_obj in new_rider_names.items():
        rider_name_obj["distance"] = distance.get_jaro_distance(name, key, winkler=True, scaling=0.01)
        # rider_name_obj["distance"] = distance(name, key)
    return {k: v for k, v in sorted(new_rider_names.items(), key=lambda item: item[1]["distance"])}


def add_synonym(synonym: str, preferred_name_id: int):
    with new_db_connection.cursor() as cursor:
        sql = "INSERT INTO rider_name_synonyms (synonym, preferred_name_id) VALUES (%s, %s)"
        cursor.execute(sql, (synonym, preferred_name_id))
        cursor.connection.commit()


def get_rider_synonyms():
    for rider in get_old_riders():
        rider_name = get_rider_name(rider["name"])
        rider_synonym = get_rider_synonym(rider["name"])
        if rider_name is not None:
            print("")
            print("****************************")
            print(rider["name"] + " -> " + rider_name)
            print("****************************")
            print("")
            pass
        elif rider_synonym is not None:
            print("")
            print("****************************")
            print(rider["name"] + " -> " + rider_synonym)
            print("****************************")
            print("")
            pass
        else:
            print(">>>> " + rider["name"] + " - " + rider["team"] + " <<<<")
            print("")
            synonyms = list(calculate_rider_synonyms(rider["name"]).values())[-50:]
            synonyms.reverse()
            for index, s in enumerate(synonyms):
                print(str(index + 1) + " -> " + str(s["name"]))
            print("")
            print(">>>> Select ID: ")
            selected_synonym_order = int(input())
            add_synonym(rider["name"], synonyms[selected_synonym_order - 1]["id"])
            print("Added: " + rider["name"] + " -> " + synonyms[selected_synonym_order - 1]["name"])
            print("")


def get_new_teams() -> list[dict]:
    with new_db_connection.cursor() as cursor:
        sql = "SELECT * FROM teams"
        cursor.execute(sql)
        return cursor.fetchall()


def get_team_name_and_year(name: str) -> tuple[str, str]:
    with new_db_connection.cursor() as cursor:
        sql = "SELECT name, year FROM teams WHERE name=%s"
        cursor.execute(sql, (name,))
        team = cursor.fetchone()
        return (team["name"], team["year"]) if team is not None else (None, None)


def get_old_teams() -> list[dict]:
    with old_db_connection.cursor() as cursor:
        sql = "SELECT riders.team as team, competitions.year as year FROM riders JOIN competitions ON riders.competition_id = competitions.id"
        cursor.execute(sql)
        return list(map(lambda x: {"team": x["team"], "year": x["year"]}, cursor.fetchall()))


def calculate_team_synonyms(name: str) -> list[dict]:
    teams = get_new_teams()
    for team in teams:
        team["distance"] = distance.get_jaro_distance(name, team["name"], winkler=True, scaling=0.01)
    return sorted(teams, key=lambda item: item["distance"])


def change_old_team(old_name: str, new_team: dict) -> None:
    with old_db_connection.cursor() as cursor:
        sql = "UPDATE riders SET team=%s WHERE team=%s AND competition_id IN (SELECT id FROM competitions WHERE year=%s)"
        cursor.execute(sql, (new_team["name"], old_name, new_team["year"]))
        cursor.connection.commit()


def get_team_synonyms():
    for old_team in get_old_teams():
        team_name, team_year = get_team_name_and_year(old_team["team"])
        if team_name is not None:
            print("")
            print("****************************")
            print(old_team["team"] + " (" + str(old_team["year"]) + ") -> " + team_name + " (" + str(team_year) + ")")
            print("****************************")
            print("")
            pass
        else:
            print(">>>> " + old_team["team"] + " (" + str(old_team["year"]) + ") <<<<")
            print("")
            synonyms = calculate_team_synonyms(old_team["team"])[-10:]
            synonyms.reverse()
            for index, s in enumerate(synonyms):
                print(str(index + 1) + " -> " + str(s["name"]) + " (" + str(s["year"]) + ")")
            print("")
            print(">>>> Select ID: ")
            selected_synonym_order = int(input())
            change_old_team(old_team["team"], synonyms[selected_synonym_order - 1])
            print("Modified: " + old_team["team"] + " -> " + synonyms[selected_synonym_order - 1]["name"])
            print("")


def get_old_riders() -> list:
    with old_db_connection.cursor() as cursor:
        sql = "SELECT * FROM riders"
        cursor.execute(sql)
        return cursor.fetchall()


def get_old_points(rider_id: int) -> list:
    with old_db_connection.cursor() as cursor:
        sql = "SELECT * FROM points WHERE rider_id=%s"
        cursor.execute(sql, (rider_id,))
        return cursor.fetchall()


def get_old_lineups(rider_id: int) -> list:
    with old_db_connection.cursor() as cursor:
        sql = "SELECT * FROM lineups WHERE rider_id=%s"
        cursor.execute(sql, (rider_id,))
        return cursor.fetchall()


def get_team_id(name: str, competition_id: int) -> int:
    with new_db_connection.cursor() as cursor:
        sql = "SELECT * FROM teams WHERE name=%s AND year IN (SELECT year FROM competitions WHERE id=%s)"
        cursor.execute(sql, (name, competition_id))
        team = cursor.fetchone()
        return team["id"] if team is not None else None


def get_rider_id_by_name(name: str) -> int:
    with new_db_connection.cursor() as cursor:
        sql = "SELECT id FROM riders WHERE rider_name_id IN (SELECT id FROM rider_names WHERE name=%s)"
        cursor.execute(sql, (name,))
        rider = cursor.fetchone()
        return rider["id"] if rider is not None else None


def get_rider_id_by_synonym(name: str) -> int:
    with new_db_connection.cursor() as cursor:
        sql = "SELECT id FROM riders WHERE rider_name_id IN (SELECT id FROM rider_names WHERE id IN (SELECT preferred_name_id FROM rider_name_synonyms WHERE synonym=%s))"
        cursor.execute(sql, (name,))
        rider = cursor.fetchone()
        return rider["id"] if rider is not None else None


def add_rider_membership(rider_id: int, team_id: int, competition_id: int) -> int:
    with new_db_connection.cursor() as cursor:
        sql = "INSERT INTO rider_memberships (rider_id, team_id, competition_id) VALUES (%s, %s, %s)"
        cursor.execute(sql, (rider_id, team_id, competition_id))
        cursor.connection.commit()
        return cursor.lastrowid


def add_rider_inscription(rider_membership_id: int, value: float, points: int, ideal: bool) -> int:
    with new_db_connection.cursor() as cursor:
        sql = "INSERT INTO rider_inscriptions (rider_membership_id, value, points, ideal) VALUES (%s, %s, %s, %s)"
        cursor.execute(sql, (rider_membership_id, value, points, ideal))
        cursor.connection.commit()
        return cursor.lastrowid


def add_points(rider_inscription_id: int, stage: int, points: int):
    with new_db_connection.cursor() as cursor:
        sql = "INSERT INTO points (rider_inscription_id, stage, points) VALUES (%s, %s, %s)"
        cursor.execute(sql, (rider_inscription_id, stage, points))
        cursor.connection.commit()


def add_riders_poll(user_id: int, competition_id: int, rider_inscription_id: int):
    with new_db_connection.cursor() as cursor:
        sql = "INSERT INTO riders_poll (user_id, competition_id, rider_inscription_id) VALUES (%s, %s, %s)"
        cursor.execute(sql, (user_id, competition_id, rider_inscription_id))
        cursor.connection.commit()


def update_riders():
    for old_rider in get_old_riders():
        rider_id_by_name = get_rider_id_by_name(old_rider["name"])
        rider_id_by_synonym = get_rider_id_by_synonym(old_rider["name"])
        if rider_id_by_name is not None:
            rider_id = rider_id_by_name
        elif rider_id_by_synonym is not None:
            rider_id = rider_id_by_synonym
        else:
            raise Exception("No rider name")
        team_id = get_team_id(old_rider["team"], old_rider["competition_id"])
        rider_membership_id = add_rider_membership(rider_id, team_id, old_rider["competition_id"])
        rider_inscription_id = add_rider_inscription(rider_membership_id, old_rider["value"], old_rider["points"],
                                                     old_rider["ideal"])
        old_points = get_old_points(old_rider["id"])
        for old_point in old_points:
            add_points(rider_inscription_id, old_point["stage"], old_point["points"])
        old_lineups = get_old_lineups(old_rider["id"])
        for old_lineup in old_lineups:
            add_riders_poll(old_lineup["user_id"], old_lineup["competition_id"], rider_inscription_id)
        print(json.dumps(old_rider))


def get_new_teams():
    with new_db_connection.cursor() as cursor:
        sql = "SELECT id, name FROM teams"
        cursor.execute(sql)
        return cursor.fetchall()


def add_team_name(team_name: str) -> int:
    with new_db_connection.cursor() as cursor:
        sql = "INSERT INTO team_names (name) VALUES (%s)"
        cursor.execute(sql, (team_name,))
        cursor.connection.commit()
        return cursor.lastrowid


def add_team_name_id(team_name_id: int, team_id: int):
    with new_db_connection.cursor() as cursor:
        sql = "UPDATE teams SET team_name_id=%s WHERE id=%s"
        cursor.execute(sql, (team_name_id, team_id))
        cursor.connection.commit()


def migrate_team_synonyms():
    teams = get_new_teams()
    for team in teams:
        team_name_id = add_team_name(team["name"])
        print("Added team_name='" + team["name"] + "' with team_name_id=" + str(team_name_id) + " for team_id=" + str(team["id"]))
        add_team_name_id(team_name_id, team["id"])
        print("Added team_name_id=" + str(team_name_id) + " for team_id=" + str(team["id"]))


migrate_team_synonyms()



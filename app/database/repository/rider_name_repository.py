import json

from app.database import DBAdapter
from pyjarowinkler import distance

from app.model import RiderSynonym


class RiderNameRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection

    def create_rider_name(self, rider_name: str) -> int:
        with self.connection.cursor() as cursor:
            sql = "INSERT INTO rider_names (name) VALUES (%s)"
            cursor.execute(sql, (rider_name,))
            self.connection.commit()
            return self.connection.insert_id()

    def create_rider_name_synonym(self, rider_name_id: int, synonym: str) -> int:
        with self.connection.cursor() as cursor:
            sql = "INSERT INTO rider_name_synonyms (synonym, preferred_name_id) VALUES (%s, %s)"
            cursor.execute(sql, (synonym, rider_name_id))
            self.connection.commit()
            return self.connection.insert_id()

    def add_rider_synonyms(self, synonyms: list[RiderSynonym]):
        for synonym in synonyms:
            self.create_rider_name_synonym(synonym.preferred_name_id, synonym.synonym)

    def get_new_rider_names(self) -> dict[str, RiderSynonym]:
        with self.connection.cursor() as cursor:
            rider_names = dict()
            sql = "SELECT * FROM rider_names"
            cursor.execute(sql)
            for rider_name in cursor.fetchall():
                rider_names[rider_name["name"]] = RiderSynonym(rider_name["id"], rider_name["name"])
            sql = "SELECT * FROM rider_name_synonyms"
            cursor.execute(sql)
            for rider_synonym in cursor.fetchall():
                rider_names[rider_synonym["synonym"]] = RiderSynonym(rider_synonym["preferred_name_id"],
                                                                     rider_synonym["synonym"])
            return rider_names

    def calculate_rider_synonyms(self, name: str) -> list[RiderSynonym]:
        rider_synonyms: dict[str, RiderSynonym] = self.get_new_rider_names()
        for key, rider_synonym in rider_synonyms.items():
            rider_synonym.distance = distance.get_jaro_distance(name, key, winkler=True, scaling=0.01)
        ordered_synonyms = sorted(rider_synonyms.values(), key=lambda s: s.distance, reverse=True)
        return ordered_synonyms[0:100]

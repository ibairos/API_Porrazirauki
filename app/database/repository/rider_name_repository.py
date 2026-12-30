import json
from typing import Optional

from app.database import DBAdapter
from pyjarowinkler import distance

from app.model import RiderSynonym


class RiderNameRepository(object):
    def __init__(self):
        self.connection = DBAdapter().connection

    def get_rider_name_id(self, rider_name: str) -> Optional[int]:
        """Resolve a preferred name to its rider_names.id, or None.

        Deliberately does NOT join riders, unlike
        RiderRepository.get_rider_id_from_name. An orphan rider_names row (one
        with no riders row) is invisible to that join, which would otherwise
        cause a duplicate name insert — rider_names.name has no UNIQUE
        constraint.
        """
        with self.connection.cursor() as cursor:
            sql = "SELECT id FROM rider_names WHERE name=%s"
            cursor.execute(sql, (rider_name,))
            result = cursor.fetchone()
            return result["id"] if result is not None else None

    def create_rider_name(self, rider_name: str) -> int:
        with self.connection.cursor() as cursor:
            sql = "INSERT INTO rider_names (name) VALUES (%s)"
            cursor.execute(sql, (rider_name,))
            self.connection.commit()
            return cursor.lastrowid

    def create_rider_name_synonym(self, rider_name_id: int, synonym: str) -> int:
        with self.connection.cursor() as cursor:
            sql = "INSERT INTO rider_name_synonyms (synonym, preferred_name_id) VALUES (%s, %s)"
            cursor.execute(sql, (synonym, rider_name_id))
            self.connection.commit()
            return cursor.lastrowid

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

    def calculate_rider_synonyms(self, name: str, known_names: dict[str, RiderSynonym]) -> list[RiderSynonym]:
        """The names of ``known_names`` most like ``name``, which are left as they were."""
        rider_synonyms = list()
        for key, known_name in known_names.items():
            rider_synonym = RiderSynonym(known_name.preferred_name_id, known_name.synonym)
            # Called "distance", but it is a similarity: 1 is the same name.
            rider_synonym.distance = distance.get_jaro_winkler_similarity(name, key, scaling=0.01)
            rider_synonyms.append(rider_synonym)
        ordered_synonyms = sorted(rider_synonyms, key=lambda s: s.distance, reverse=True)
        return ordered_synonyms[0:100]

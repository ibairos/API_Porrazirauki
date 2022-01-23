from app.database_v2 import DBAdapter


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

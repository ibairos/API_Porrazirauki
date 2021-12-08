import os
import pymysql


class DBAdapter(object):
    def __init__(self):
        self.connection: pymysql.Connection = self.get_db_connection()

    @staticmethod
    def get_db_connection():
        connection = pymysql.connect(host=os.environ.get('DB_HOST'),
                                     user=os.environ.get('DB_USER'),
                                     password=os.environ.get('DB_PWD'),
                                     db=os.environ.get('DB_NAME'),
                                     charset=os.environ.get('DB_CHARSET'),
                                     cursorclass=pymysql.cursors.DictCursor)
        return connection

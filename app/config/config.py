import os


class Config(object):
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'pz-api-secret-key'
    HOME_FOLDER = os.environ.get('HOME_FOLDER') or '/home/pi/dev/API_Porrazirauki'

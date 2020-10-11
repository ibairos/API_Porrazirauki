import os

from dotenv import load_dotenv

from app import app_instance

project_folder = os.path.expanduser(app_instance.config['HOME_FOLDER'])
load_dotenv(os.path.join(project_folder, '.env'))


if __name__ == "__main__":
    app_instance.run(debug=False, port='5000', host='0.0.0.0', threaded=True)

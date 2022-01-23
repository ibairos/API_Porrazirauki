import os

from dotenv import load_dotenv

from app import app

project_folder = os.path.expanduser(app.config['HOME_FOLDER'])
load_dotenv(os.path.join(project_folder, '.env'))


if __name__ == "__main__":
    app.run(debug=True, ssl_context='adhoc', port=5000, host='0.0.0.0', threaded=True)

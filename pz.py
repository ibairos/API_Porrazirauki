from dotenv import load_dotenv

from app import app_instance

load_dotenv()
if __name__ == "__main__":
    app_instance.run(debug=False, port='5000', host='0.0.0.0', threaded=True)

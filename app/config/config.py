import os

# Repo root = parent of the `app` package. Used as the default HOME_FOLDER
# so that the app works out-of-the-box regardless of deploy location.
_REPO_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _resolve_secret_key() -> str:
    """Return the SECRET_KEY env var, falling back to a dev-only default.

    In production (FLASK_ENV/APP_ENV not set to a dev value) this raises
    RuntimeError rather than silently accepting a hardcoded secret.
    """
    secret = os.environ.get('SECRET_KEY')
    if secret:
        return secret
    env = (os.environ.get('FLASK_ENV') or os.environ.get('APP_ENV') or '').lower()
    if env in ('development', 'dev', 'local', 'test', 'testing'):
        return 'pz-api-dev-secret-key-do-not-use-in-prod'
    raise RuntimeError(
        "SECRET_KEY environment variable is required (non-dev mode). "
        "Set SECRET_KEY in your environment or .env file, or set "
        "FLASK_ENV=development if you are running locally.")


class Config(object):
    SECRET_KEY = _resolve_secret_key()
    HOME_FOLDER = os.environ.get('HOME_FOLDER') or _REPO_ROOT
    CORS_ORIGINS = os.environ.get('CORS_ORIGINS') or '*'

"""Explicit local environment. Never connects to DATABASE_URL or production data."""
from .settings import *
import secrets

local_dir = BASE_DIR / '.local'
local_dir.mkdir(exist_ok=True)
key_path = local_dir / 'secret-key'
if not key_path.exists():
    with key_path.open('x') as key:
        key.write(secrets.token_urlsafe(48))
    key_path.chmod(0o600)
SECRET_KEY = key_path.read_text().strip()
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': os.getenv('LOCAL_DATABASE_PATH', str(local_dir / 'development.sqlite3'))}}
DEBUG = True

SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
SECURE_HSTS_SECONDS = 0

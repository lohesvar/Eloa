import os
from urllib.parse import parse_qs, unquote, urlparse

from django.core.exceptions import ImproperlyConfigured

from .base import *


DEBUG = False

required = {
    "DJANGO_SECRET_KEY": os.getenv("DJANGO_SECRET_KEY") or os.getenv("SECRET_KEY"),
    "DATABASE_URL": os.getenv("DATABASE_URL"),
}
missing = [name for name, value in required.items() if not value]
if missing:
    raise ImproperlyConfigured(
        "Missing required production environment variable(s): " + ", ".join(missing)
    )

database_url = required["DATABASE_URL"]
parsed = urlparse(database_url)
if parsed.scheme not in {"postgres", "postgresql", "postgresql+psycopg2"}:
    raise ImproperlyConfigured(
        "Production DATABASE_URL must use the PostgreSQL scheme."
    )

query = parse_qs(parsed.query)
sslmode = query.get("sslmode", ["require"])[0]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": parsed.path.lstrip("/"),
        "USER": unquote(parsed.username or ""),
        "PASSWORD": unquote(parsed.password or ""),
        "HOST": parsed.hostname,
        "PORT": parsed.port or 5432,
        "CONN_MAX_AGE": int(os.getenv("DJANGO_CONN_MAX_AGE", "60")),
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {"sslmode": sslmode},
    }
}

if not ALLOWED_HOSTS:
    raise ImproperlyConfigured(
        "DJANGO_ALLOWED_HOSTS must contain the deployed hostnames."
    )

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True

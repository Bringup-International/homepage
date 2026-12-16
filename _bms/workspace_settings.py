"""Production settings for the Google Cloud Run service and migration job."""

import json
import os
from django.core.exceptions import ImproperlyConfigured
from config import *  # noqa: F403


def required(key):
    value = os.getenv(key, "").strip()
    if not value:
        raise ImproperlyConfigured(f"Missing {key}")
    return value


SECRET_KEY = required("BMS_SECRET")
if len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 10:
    raise ImproperlyConfigured("Generate a random BMS_SECRET")
ALLOWED_HOSTS = [required("BMS_HOST")]
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 3600
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
SESSION_COOKIE_AGE = 8 * 3600
SESSION_COOKIE_NAME = "__Host-bringup"
STATIC_ROOT = BASE / "staticfiles"  # noqa: F405
MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")  # noqa: F405
INSTANCE = required("CLOUD_SQL_INSTANCE")
if "/" in INSTANCE or INSTANCE.count(":") != 2:
    raise ImproperlyConfigured("Expected project:region:instance")
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": "/cloudsql/" + INSTANCE,
        "NAME": required("PGDATABASE"),
        "USER": required("PGUSER"),
        "PASSWORD": required("PGPASSWORD"),
        "OPTIONS": {"connect_timeout": 8},
    }
}
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "bringup_cache",
    }
}
WORKSPACE_DOMAIN = os.getenv("WORKSPACE_DOMAIN", "bringupus.org").lower()
GOOGLE_CLIENT_ID = required("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = required("GOOGLE_CLIENT_SECRET")
WORKSPACE_STAFF = json.loads(required("WORKSPACE_STAFF"))
if (
    not isinstance(WORKSPACE_STAFF, dict)
    or not WORKSPACE_STAFF
    or any(
        not sub
        or not isinstance(email, str)
        or not email.endswith("@" + WORKSPACE_DOMAIN)
        for sub, email in WORKSPACE_STAFF.items()
    )
    or len(set(WORKSPACE_STAFF.values())) != len(WORKSPACE_STAFF)
):
    raise ImproperlyConfigured("Expected unique Google subject to staff email mappings")
AUTHENTICATION_BACKENDS = [
    "portal.workspace.MemberBackend",
    "portal.workspace.StaffBackend",
]
EMAIL_BACKEND = "portal.workspace.GmailBackend"
GMAIL_USER = required("GMAIL_USER")
if not GMAIL_USER.endswith("@" + WORKSPACE_DOMAIN):
    raise ImproperlyConfigured("GMAIL_USER must belong to the organization")
DEFAULT_FROM_EMAIL = f"BRINGUP <{GMAIL_USER}>"
GMAIL_CREDENTIALS = required("GMAIL_CREDENTIALS")
SHEETS_CREDENTIALS = os.getenv("SHEETS_CREDENTIALS")
WSGI_APPLICATION = "wsgi.application"

import os, secrets
from pathlib import Path

BASE = Path(__file__).resolve().parent
DATA = Path(os.getenv("BMS_DATA", Path.home() / ".bringup-local")).resolve()
if DATA.is_relative_to(BASE.parent):
    raise RuntimeError("Keep BMS data outside public site")
DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
SECRET_KEY = os.getenv("BMS_SECRET") or secrets.token_hex(48)
DEBUG = False
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]
ROOT_URLCONF = "portal.views"
INSTALLED_APPS = [
    "django.contrib." + s
    for s in ["admin", "auth", "contenttypes", "sessions", "messages", "staticfiles"]
] + ["portal"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "portal.language.member_language",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DATA / "local.sqlite3",
        "OPTIONS": {"transaction_mode": "IMMEDIATE"},
    }
}
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "DIRS": [BASE / "portal" / "templates"],
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "portal.workspace.context",
            ]
        },
    }
]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
STATIC_URL = "/static/"
TIME_ZONE = "America/Los_Angeles"
USE_TZ = True
LOGIN_URL = "/member-login"
LOGIN_REDIRECT_URL = "/dashboard"
LOGOUT_REDIRECT_URL = "/"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation." + x}
    for x in [
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
        "UserAttributeSimilarityValidator",
    ]
]
EMAIL_BACKEND = "django.core.mail.backends.filebased.EmailBackend"
EMAIL_FILE_PATH = DATA / "mail"
DEFAULT_FROM_EMAIL = "BRINGUP <contact@bringupus.org>"
if os.getenv("BMS_SMTP_HOST"):
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = os.environ["BMS_SMTP_HOST"]
    EMAIL_PORT = 587
    EMAIL_USE_TLS = True
    EMAIL_HOST_USER = os.environ["BMS_SMTP_USER"]
    EMAIL_HOST_PASSWORD = os.environ["BMS_SMTP_PASSWORD"]
    EMAIL_TIMEOUT = 10

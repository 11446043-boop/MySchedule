"""
Django settings for the MySchedule（我的課表）project.

Student ID / 學號: 11446043

The defaults below are chosen so the project runs on a fresh classroom
computer with no extra configuration:
- SQLite database stored next to manage.py (db.sqlite3, not committed to Git)
- DEBUG is OFF by default so visitors see the Traditional Chinese error pages
  (404 / 403 / 500) instead of Django's English debug pages.
  Set the environment variable DJANGO_DEBUG=1 while developing.
"""

import os
from pathlib import Path

from django.contrib.messages import constants as message_constants

BASE_DIR = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# Security
# ---------------------------------------------------------------------------
# For local coursework a development key is fine. For any real deployment,
# set DJANGO_SECRET_KEY in the environment instead of editing this file.
SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "django-insecure-local-classroom-demo-key-do-not-use-in-production",
)

DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"

ALLOWED_HOSTS = ["127.0.0.1", "localhost", "[::1]"]
# Optional extra hosts, comma separated, e.g. DJANGO_ALLOWED_HOSTS=192.168.0.10
ALLOWED_HOSTS += [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",") if h.strip()]

# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Project apps
    "accounts",  # registration, login/logout, profile, roles, admin pages
    "courses",  # the Course model, timetable and CRUD pages
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # WhiteNoise serves files from /static/ even when DEBUG is off.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                # Adds the student ID, today's date and the user's role to every page.
                "courses.context_processors.site_context",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# ---------------------------------------------------------------------------
# Database — SQLite file, survives server restarts
# ---------------------------------------------------------------------------
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "accounts:login"
# Enabled by the launcher for its loopback-only demo server.
DEMO_LOGIN_PASSWORD = os.environ.get("MYSCHEDULE_DEMO_LOGIN_PASSWORD", "")
LOGIN_REDIRECT_URL = "courses:dashboard"
LOGOUT_REDIRECT_URL = "accounts:login"

SESSION_COOKIE_HTTPONLY = True
CSRF_FAILURE_VIEW = "config.views.csrf_failure"

# ---------------------------------------------------------------------------
# Language and time — Traditional Chinese (Taiwan)
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "zh-hant"
TIME_ZONE = "Asia/Taipei"
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------------------
# Static files (CSS, JavaScript, Bootstrap) — all stored locally, no CDN
# ---------------------------------------------------------------------------
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
# No STATIC_ROOT / collectstatic needed: WhiteNoise serves straight from static/.
WHITENOISE_USE_FINDERS = True
WHITENOISE_AUTOREFRESH = DEBUG

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Use Bootstrap's "danger" style for error messages.
MESSAGE_TAGS = {message_constants.ERROR: "danger"}

# ---------------------------------------------------------------------------
# Semester rules (change these each semester)
# ---------------------------------------------------------------------------
SEMESTER_NAME = "115 學年度第 1 學期"
SEMESTER_START = "2026-09-14"  # first Monday of the semester (YYYY-MM-DD)
CREDIT_MIN = 15  # a student must take at least this many credits
CREDIT_MAX = 24  # and at most this many

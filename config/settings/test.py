"""
Test settings. Uses DATABASE_URL when set (CI and local PostgreSQL);
otherwise falls back to in-memory SQLite so the suite runs on a bare machine.
"""

import os

os.environ.setdefault("DJANGO_SECRET_KEY", "test-secret-key-not-for-production-use-0123456789")
os.environ.setdefault("DATABASE_URL", "sqlite://:memory:")

from .base import *  # noqa: F403
from .base import ELASTICSEARCH, REST_FRAMEWORK

DEBUG = False
ALLOWED_HOSTS = ["testserver", "localhost"]
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
WHITENOISE_AUTOREFRESH = True  # no collected static files in tests
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
ELASTICSEARCH = {**ELASTICSEARCH, "AUTO_SYNC": False, "INDEX_PREFIX": "test_ourtemples_"}
REST_FRAMEWORK = {**REST_FRAMEWORK, "NUM_PROXIES": None}
LOGGING = {"version": 1, "disable_existing_loggers": False}

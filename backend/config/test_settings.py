"""
Settings for the automated tests: run them with

    python manage.py test --settings=config.test_settings

They use a throw-away in-memory SQLite database, so they never touch the real
(shared PostgreSQL) data, and they can never send a real email.
"""
from .settings import *  # noqa: F401,F403

DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}

RESEND_API_KEY = ''  # force Django's in-memory mailer
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']  # fast tests
CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}

# Send JSON in API tests (lets a test post null values)
REST_FRAMEWORK = {**REST_FRAMEWORK, 'TEST_REQUEST_DEFAULT_FORMAT': 'json'}

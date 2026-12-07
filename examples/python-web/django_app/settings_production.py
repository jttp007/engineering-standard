"""Production settings: secrets from the environment, HTTPS everywhere, no debug.

`python manage.py check --deploy --settings=django_app.settings_production`
must report no issues; tests/test_django_app.py runs that check.
"""

from __future__ import annotations

import os

from django.core.exceptions import ImproperlyConfigured

from django_app.settings import *  # noqa: F403

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if len(SECRET_KEY) < 50:
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set to at least 50 random characters")

DEBUG = False
ALLOWED_HOSTS = ["app.example.com"]
SECURE_SSL_REDIRECT = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")  # only behind a proxy that sets it
SECURE_HSTS_SECONDS = 31_536_000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = False  # preloading is a separate, hard-to-undo decision
# W021 asks for HSTS preloading. It is silenced on purpose, by ID, with the reason above.
SILENCED_SYSTEM_CHECKS = ["security.W021"]
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True

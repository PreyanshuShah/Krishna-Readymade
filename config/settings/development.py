"""Local development settings for Krishna Readymade."""

import os

from django.core.management.utils import get_random_secret_key

from .base import *  # noqa: F401,F403

DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"

SECRET_KEY = (
    os.environ.get("DJANGO_SECRET_KEY")
    or os.environ.get("SECRET_KEY")
    or get_random_secret_key()
)

ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver").split(",")
    if host.strip()
]

SERVE_MEDIA_FILES = (
    DEBUG
    or os.environ.get("DJANGO_SERVE_MEDIA", "0") == "1"
    or bool(RENDER_EXTERNAL_HOSTNAME)
)

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]

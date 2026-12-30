"""Production settings for Krishna Readymade (Render + PostgreSQL)."""

import os

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403

DEBUG = False

_ENV_SECRET_KEY = (
    os.environ.get("DJANGO_SECRET_KEY") or os.environ.get("SECRET_KEY") or ""
).strip()

if not _ENV_SECRET_KEY:
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY environment variable must be set in production."
    )
if _ENV_SECRET_KEY.startswith("django-insecure-"):
    raise ImproperlyConfigured(
        "Production DJANGO_SECRET_KEY must not use a 'django-insecure-' placeholder value."
    )
SECRET_KEY = _ENV_SECRET_KEY

ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]
if RENDER_EXTERNAL_HOSTNAME and RENDER_EXTERNAL_HOSTNAME not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)
if CUSTOM_DOMAIN:
    for host in (CUSTOM_DOMAIN, f"www.{CUSTOM_DOMAIN}" if not CUSTOM_DOMAIN.startswith("www.") else ""):
        if host and host not in ALLOWED_HOSTS:
            ALLOWED_HOSTS.append(host)

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]
if RENDER_EXTERNAL_HOSTNAME:
    render_origin = f"https://{RENDER_EXTERNAL_HOSTNAME}"
    if render_origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(render_origin)
if CUSTOM_DOMAIN:
    for host in (CUSTOM_DOMAIN, f"www.{CUSTOM_DOMAIN}" if not CUSTOM_DOMAIN.startswith("www.") else ""):
        origin = f"https://{host}"
        if host and origin not in CSRF_TRUSTED_ORIGINS:
            CSRF_TRUSTED_ORIGINS.append(origin)

DATABASE_URL = os.environ.get("DATABASE_URL")
if DATABASE_URL:
    DATABASES["default"] = dj_database_url.parse(
        DATABASE_URL,
        conn_max_age=600,
        conn_health_checks=True,
    )

SERVE_MEDIA_FILES = (
    os.environ.get("DJANGO_SERVE_MEDIA", "0") == "1"
    or bool(RENDER_EXTERNAL_HOSTNAME)
)

if not RUNNING_TESTS:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = os.environ.get("DJANGO_SECURE_SSL_REDIRECT", "1") == "1"
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_SECURE_HSTS_SECONDS", "3600"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = (
        os.environ.get("DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS", "0") == "1"
    )
    SECURE_HSTS_PRELOAD = os.environ.get("DJANGO_SECURE_HSTS_PRELOAD", "0") == "1"

LOGGING["loggers"]["django.request"]["level"] = "ERROR"

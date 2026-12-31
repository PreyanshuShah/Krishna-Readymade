"""Production settings for Krishna Readymade (Render Free + Neon Free + Cloudinary Free)."""

import os

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403

DEBUG = False

IS_RENDER = bool(os.environ.get("RENDER")) or bool(RENDER_EXTERNAL_HOSTNAME)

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

# PostgreSQL (Neon Free in production). Fail closed on Render so production can never
# silently fall back to an ephemeral SQLite file.
DATABASE_URL = (os.environ.get("DATABASE_URL") or "").strip()
if IS_RENDER and not RUNNING_TESTS and not DATABASE_URL:
    raise ImproperlyConfigured(
        "DATABASE_URL must be set on Render (Neon Free PostgreSQL). "
        "SQLite fallback is disabled in production."
    )
if DATABASE_URL:
    default_ssl = not DATABASE_URL.startswith("sqlite")
    ssl_require = (
        os.environ.get("DATABASE_SSL_REQUIRE", "1" if default_ssl else "0") == "1"
    )
    DATABASES["default"] = dj_database_url.parse(
        DATABASE_URL,
        conn_max_age=600,
        conn_health_checks=True,
        ssl_require=ssl_require,
    )

# Cloudinary Free for uploaded media. WhiteNoise always stays on staticfiles to save
# Cloudinary credits. Fail closed on Render so uploads never hit the temporary filesystem.
CLOUDINARY_URL = (os.environ.get("CLOUDINARY_URL") or "").strip()
CLOUDINARY_CLOUD_NAME = (os.environ.get("CLOUDINARY_CLOUD_NAME") or "").strip()
CLOUDINARY_API_KEY = (os.environ.get("CLOUDINARY_API_KEY") or "").strip()
CLOUDINARY_API_SECRET = (os.environ.get("CLOUDINARY_API_SECRET") or "").strip()

HAS_CLOUDINARY_PARTS = all(
    (CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, CLOUDINARY_API_SECRET)
)
CLOUDINARY_CONFIGURED = bool(CLOUDINARY_URL) or HAS_CLOUDINARY_PARTS

if IS_RENDER and not RUNNING_TESTS and not CLOUDINARY_CONFIGURED:
    raise ImproperlyConfigured(
        "Cloudinary credentials (CLOUDINARY_URL or CLOUDINARY_CLOUD_NAME / "
        "CLOUDINARY_API_KEY / CLOUDINARY_API_SECRET) must be set on Render. "
        "Local ephemeral media storage is disabled in production."
    )

if CLOUDINARY_CONFIGURED:
    INSTALLED_APPS = list(INSTALLED_APPS)
    static_idx = INSTALLED_APPS.index("django.contrib.staticfiles") + 1
    for pkg in ("cloudinary", "cloudinary_storage"):
        if pkg not in INSTALLED_APPS:
            INSTALLED_APPS.insert(static_idx, pkg)

    CLOUDINARY_STORAGE = {"SECURE": True}
    if HAS_CLOUDINARY_PARTS:
        CLOUDINARY_STORAGE.update(
            {
                "CLOUD_NAME": CLOUDINARY_CLOUD_NAME,
                "API_KEY": CLOUDINARY_API_KEY,
                "API_SECRET": CLOUDINARY_API_SECRET,
            }
        )

    STORAGES = {
        **STORAGES,
        "default": {
            "BACKEND": "cloudinary_storage.storage.MediaCloudinaryStorage",
        },
    }
    # Uploaded media is delivered directly by Cloudinary CDN, never Render disk.
    SERVE_MEDIA_FILES = False
else:
    SERVE_MEDIA_FILES = os.environ.get("DJANGO_SERVE_MEDIA", "0") == "1"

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

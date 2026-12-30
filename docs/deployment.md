# Deployment Guide — Krishna Readymade

This project is configured for **Render** with PostgreSQL, Gunicorn, and WhiteNoise.

## Build & Start Commands

- **Build command (`build.sh`):**
  ```bash
  python -m pip install -r requirements.txt
  python manage.py collectstatic --noinput
  python manage.py migrate
  python manage.py ensure_admin
  ```
- **Start command (`Procfile` & `render.yaml`):**
  ```bash
  gunicorn config.wsgi:application --workers 2 --timeout 60
  ```
- **Health check endpoint:** `/health/` (returns HTTP 200 JSON with database check)

## Render Blueprint (`render.yaml`)

`render.yaml` defines:

- Web service `krishna-readymade` with `DJANGO_SETTINGS_MODULE=config.settings.production`, `DJANGO_DEBUG=0`, generated `DJANGO_SECRET_KEY`, and `DATABASE_URL` wired from `krishna-readymade-db`.
- PostgreSQL database `krishna-readymade-db`.
- Variables marked `sync: false` (`DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_CUSTOM_DOMAIN`, `DJANGO_SUPERUSER_EMAIL`, `DJANGO_SUPERUSER_PASSWORD`) must be entered in the Render dashboard before launch.

## Media Persistence Warning

Render's free tier uses an ephemeral filesystem — uploaded product images will be lost on redeploy unless you either:

1. Upgrade to a Render Starter plan, uncomment the `disk` block in `render.yaml` (`/var/data`), and set `DJANGO_MEDIA_ROOT=/var/data/media`, **or**
2. Configure object storage (e.g. S3 or Cloudinary).

## Custom Domain & DNS

See [DEPLOYMENT.md](../DEPLOYMENT.md) for exact custom domain, TLS, and DNS record steps. Do not deploy or modify DNS until owner approval.

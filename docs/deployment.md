# Deployment Guide — Krishna Readymade (100% Free Stack)

This project is configured for **100% free hosting with no credit card**:

- **GitHub Free** — Source code + weekly encrypted database backup workflow
- **Render Free** — Django web service (`https://<service>.onrender.com`) + WhiteNoise static files
- **Neon Free** — Persistent PostgreSQL database (no 30-day expiry)
- **Cloudinary Free** — Persistent uploaded product/drop media CDN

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
- **Health check endpoint:** `/health/` (returns HTTP 200 JSON with database connectivity check)

## Fail-Closed Production Guarantees

When running on Render (`RENDER` env var set), `config/settings/production.py` refuses to start if:

- `DJANGO_SECRET_KEY` is missing or uses `django-insecure-...`
- `DATABASE_URL` (Neon PostgreSQL) is missing (prevents silent fallback to SQLite)
- Cloudinary credentials are missing (prevents silent fallback to Render's ephemeral disk)

## Full Setup, Monitoring & Restore Steps

See [DEPLOYMENT.md](../DEPLOYMENT.md) for step-by-step free account setup, required environment variables, usage limit warnings (Neon & Cloudinary), and encrypted backup restoration instructions.

Do not commit, push, deploy, or change DNS without explicit owner approval.

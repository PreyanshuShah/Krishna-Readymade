# Development Setup — Krishna Readymade

## Prerequisites

- **Python 3.12+** (required for `Pillow==13.0.0`; Python 3.10 is not supported by Pillow 13)
- **Git**
- **Node.js** (optional, for `node --check` JS syntax verification)

## Local Setup

```bash
# 1. Create and activate a Python 3.12 virtual environment
python3.12 -m venv .venv
source .venv/bin/activate

# 2. Install development dependencies
pip install -r requirements/development.txt

# 3. Copy environment template (optional; dev defaults work out of the box)
cp .env.example .env

# 4. Run database checks / migrations (uses backend/db.sqlite3 locally)
python manage.py check
python manage.py migrate

# 5. Collect static assets into staticfiles/ (required for WhiteNoise manifest storage)
python manage.py collectstatic --noinput

# 6. Start the development server
python manage.py runserver
```

## Settings Selection

`manage.py` chooses the settings module automatically:

- When `DJANGO_DEBUG=0` → `config.settings.production`
- Otherwise (default) → `config.settings.development`

You can also set `DJANGO_SETTINGS_MODULE` explicitly:

```bash
DJANGO_SETTINGS_MODULE=config.settings.development python manage.py runserver
```

`config/wsgi.py` and `config/asgi.py` always default to `config.settings.production`.

## Creating a Staff User Locally

```bash
python manage.py createsuperuser
```

Or set `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL`, and `DJANGO_SUPERUSER_PASSWORD` and run:

```bash
python manage.py ensure_admin
```

## Running the Test Suite

```bash
python manage.py test tests --verbosity=1
```

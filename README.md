# Krishna Readymade

Modern clothing e-commerce platform built with **Django 5.2 LTS**, vanilla HTML/CSS/JavaScript, **WhiteNoise**, **SQLite** (local development), and **PostgreSQL** (production on Render). Currently operates with **Cash on Delivery (COD)** checkout across Nepal.

## Features

- Responsive storefront with mobile navigation drawer, hero banner (WebP + PNG fallback), product search, category/size/price/availability filters, and sorting.
- Size-wise inventory tracking (`S`, `M`, `L`, `XL`, `XXL`) with transactional `select_for_update()` stock reservation, overselling prevention, and cancellation restoration.
- Persistent customer cart, idempotent COD checkout (Nepal phone/province/ward validation), order confirmation, order history, order tracking timeline, and on-site notifications.
- Customer accounts with editable profile, saved delivery address, checkout pre-fill, and wishlist with move-to-cart.
- Staff dashboard for business overview, low-stock alerts, order status management, product CRUD with validated image uploads, and New Drop management.
- SEO & reliability: Open Graph/Twitter metadata, canonical URLs, JSON-LD, `/robots.txt`, `/sitemap.xml`, `/health/`, custom error pages, and fail-closed production settings.

## Tech Stack

- **Backend:** Python 3.12+, Django 5.2.20, Gunicorn, dj-database-url, psycopg 3
- **Database:** SQLite (`backend/db.sqlite3` local dev) / PostgreSQL (production)
- **Frontend:** Django Templates, modular vanilla CSS & JavaScript
- **Static & Media:** WhiteNoise manifest storage, Pillow 13.0.0 upload validation
- **Hosting:** Render (`render.yaml`, `build.sh`, `Procfile`)

## Quick Start

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements/development.txt
cp .env.example .env
python manage.py collectstatic --noinput
python manage.py migrate
python manage.py runserver
```

Run the automated test suite (74 tests):

```bash
python manage.py test tests --verbosity=1
```

## Project Layout

```text
config/         Split settings (base/dev/prod), root URLs, WSGI/ASGI
apps/           Modular Django apps (core, accounts, store, categories, products, inventory, cart, orders, wishlist, dashboard)
templates/      Base layouts, shared components, domain-organized templates, error pages
static/         Organized CSS (layout/pages/dashboard), JS (components/features/dashboard), images
tests/          Split Django test modules (74 tests total)
requirements/   base.txt, development.txt, production.txt
backend/        Preserved local db.sqlite3 and media/ directory
docs/           Architecture, setup, database, deployment, env vars, testing, maintenance, operations
```

## Documentation

- [Architecture](docs/architecture.md)
- [Development Setup](docs/development-setup.md)
- [Project Structure](docs/project-structure.md)
- [Database & Migrations](docs/database.md)
- [Deployment Guide](docs/deployment.md) ([Render Launch Guide](DEPLOYMENT.md))
- [Environment Variables](docs/environment-variables.md)
- [Testing Guide](docs/testing.md)
- [Maintenance & Operations](docs/maintenance.md) ([Operations Runbook](docs/OPERATIONS.md))

> **Note:** Live eSewa and Khalti payment gateways are disabled architectural stubs in `apps/orders/payments.py`. Cash on Delivery is the only active payment method.

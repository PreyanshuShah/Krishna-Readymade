# Krishna Readymade

Django clothing store, customer account & order-tracking platform, and staff management dashboard for **Krishna Readymade**.

> **Current Payment Mode:** Cash on Delivery (COD) is the only active payment method. eSewa and Khalti gateway interfaces are prepared as disabled stubs until live merchant credentials and verification flows are added.

## Project Structure

```text
KrishnaReadymade/
├── backend/
│   ├── accounts/          # Auth, CustomerProfile, saved Nepal delivery address
│   ├── krishna_backend/   # Django settings, WSGI/ASGI, root URLs
│   ├── store/             # Catalog, stock, cart, wishlist, orders, notifications, SEO, APIs
│   └── manage.py
├── frontend/
│   ├── static/
│   │   ├── css/           # Page styles, orders.css, mobile.css, admin-products.css
│   │   ├── images/        # Brand hero (WebP + PNG fallback) and favicon.svg
│   │   └── js/            # Storefront, mobile nav, product detail, cart, admin scripts
│   └── templates/         # Storefront, checkout, orders, wishlist, info, admin templates
├── docs/
│   └── OPERATIONS.md      # Env vars, backup/restore, staff guide, troubleshooting
├── .env.example           # Environment variable template (no real secrets)
├── build.sh               # Production build script (Render)
├── Procfile               # Gunicorn start command
├── render.yaml            # Render Blueprint configuration
├── requirements.txt       # Pinned Python 3.12+ dependencies (Django 5.2 LTS, Pillow 13)
└── runtime.txt            # Production Python version (python-3.12.8)
```

## Local Setup (Python 3.12+)

Pillow 13.0.0 requires Python 3.11 or newer (matching `runtime.txt`).

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Local development requires DJANGO_DEBUG=1 (settings fail closed to DEBUG=False by default)
export DJANGO_DEBUG=1
python backend/manage.py migrate
python backend/manage.py collectstatic --noinput
python backend/manage.py createsuperuser
python backend/manage.py runserver
```

## Running Tests & Production Checks

```bash
# Run full automated test suite
python backend/manage.py test store

# Check for pending migrations
DJANGO_DEBUG=1 python backend/manage.py makemigrations --check --dry-run

# Verify production settings locally
DJANGO_DEBUG=0 \
DJANGO_SECRET_KEY="$(python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())')" \
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1 \
python backend/manage.py check --deploy
```

## Key URLs

- **Storefront:** `/`, `/collection/`, `/shop/`, `/products/<slug>/`, `/new-drop/`, `/gallery/`, `/about/`
- **Store Info:** `/contact/`, `/shipping-policy/`, `/returns-policy/`, `/privacy-policy/`, `/terms/`
- **Customer:** `/register/`, `/login/`, `/profile/`, `/wishlist/`, `/cart/`, `/checkout/`, `/orders/`, `/orders/<order_number>/`
- **Staff Dashboard:** `/dashboard/`, `/dashboard/orders/`, `/admin-products/`, `/dashboard/products/add/`, `/dashboard/new-drop/`, `/admin/`
- **System & SEO:** `/health/`, `/robots.txt`, `/sitemap.xml`

## Documentation

- [Deployment Guide (Render & Custom Domain DNS)](DEPLOYMENT.md)
- [Operations, Env Vars, Backup/Restore, Staff Guide & Troubleshooting](docs/OPERATIONS.md)
- [Environment Variable Template](.env.example)

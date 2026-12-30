# Testing Guide — Krishna Readymade

## Automated Test Suite (74 Tests)

Tests are organized under `tests/`:

| File | Count | Coverage |
|---|---|---|
| `tests/test_products_and_store.py` | 54 | Products API, inactive product hiding, cart API/UI, auth/register/POST-only logout, RBAC, upload & URL validation, mobile nav drawer, new drop, error pages |
| `tests/test_media.py` | 1 | Media route serving when `DEBUG=False` and `SERVE_MEDIA_FILES=True` |
| `tests/test_orders_inventory.py` | 10 | Out-of-stock sizes, stock limits, COD checkout transactions, overselling prevention, idempotency, gateway rejection, cancellation restore, staff order search/filter |
| `tests/test_phase4_experience.py` | 6 | Profile updates & checkout prefill, order notifications, wishlist dedup/move-to-cart, search/filter/sort discovery, dashboard overview, policy pages |
| `tests/test_e2e_launch.py` | 3 | `/health/`, `/robots.txt`, `/sitemap.xml` & SEO tags, 11-step customer-to-staff E2E journey, `DATABASE_URL` Postgres config parsing |

## Commands

```bash
# Full test suite
python manage.py test tests --verbosity=1

# Single module
python manage.py test tests.test_orders_inventory --verbosity=2

# System & deployment checks
python manage.py check
DJANGO_SETTINGS_MODULE=config.settings.production DJANGO_DEBUG=0 \
  DJANGO_SECRET_KEY="<50+ char test key>" DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1 \
  python manage.py check --deploy

# Verify migrations match models
python manage.py makemigrations --check --dry-run

# Verify JS syntax
for f in $(find static/js -name "*.js" | sort); do node --check "$f"; done
```

## WhiteNoise Manifest Note

Because tests run with manifest-backed staticfiles storage, always run `python manage.py collectstatic --noinput` after adding, renaming, or editing files inside `static/` before running tests.

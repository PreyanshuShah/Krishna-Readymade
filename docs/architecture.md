# Architecture — Krishna Readymade

Krishna Readymade is a modular Django 5.2 LTS e-commerce application serving a Cash-on-Delivery (COD) clothing storefront across Nepal, using PostgreSQL in production (Render), SQLite for local development, WhiteNoise for static assets, and vanilla HTML/CSS/JavaScript with Django templates.

## Architectural Layers

```
config/        Project entrypoint (split settings, root URL routing, WSGI/ASGI)
apps/          Domain-scoped Django applications
  core/        Homepage, editorial/policy pages, SEO, health check, media route, shared validators/constants
  accounts/    Registration, login/logout (POST-only), customer profile & saved delivery address, ensure_admin command
  store/       Canonical database models & intact migrations (app_label="store")
  categories/  Category views and grouped product-count selectors
  products/    Catalog views, product detail, search/filter/sort selectors, product REST API
  inventory/   Size-wise stock selectors & transactional stock adjustment services
  cart/        Persistent database cart views, selectors, and API
  orders/      COD checkout, order creation/tracking/history, lifecycle services, payment gateway stubs
  wishlist/    Customer wishlist page, toggle API, move-to-cart flow
  dashboard/   Staff-only overview, order management, product/new-drop management, permissions
templates/     Shared base layouts, reusable components, domain-grouped templates, error pages
static/        Organized CSS (layout/pages/dashboard), JS (components/features/dashboard), and images
tests/         Split Django test suites (74 tests across 5 modules)
requirements/  Split dependency files (base.txt, development.txt, production.txt)
```

## Option A Compatibility Strategy

To preserve 100% database and migration safety with zero destructive changes:

- **`apps.accounts`** preserves `label = "accounts"` and `migrations/0001_initial.py` (`accounts_customerprofile`).
- **`apps.store`** preserves `label = "store"` and `migrations/0001`–`0009` (`store_product`, `store_productstock`, `store_cartitem`, `store_newdrop`, `store_order`, `store_orderitem`, `store_wishlistitem`, `store_notification`).
- **`backend/db.sqlite3`** and **`backend/media/`** remain in their original paths (`config/settings/base.py` resolves them via `BACKEND_DIR = BASE_DIR / "backend"`).
- All domain apps (`products`, `categories`, `inventory`, `cart`, `orders`, `wishlist`, `dashboard`, `core`) import models from `apps.store.models` without duplicating tables or redefining migrations.

## Request Flow

1. `config/urls.py` mounts:
   - `admin/` (Django admin)
   - `apps.core.urls` (homepage, new drop, gallery, about, policies, `/health/`, `/robots.txt`, `/sitemap.xml`)
   - `apps.accounts.urls` (login, logout, register, profile)
   - `apps.categories.urls` (`/collection/`)
   - `apps.products.urls` (`/shop/`, `/products/<slug>/`, `/api/products/`, `/api/new-drop/`)
   - `apps.cart.urls` (`/cart/`, `/api/cart/`)
   - `apps.orders.urls` (`/checkout/`, `/orders/...`)
   - `apps.wishlist.urls` (`/wishlist/`, `/api/wishlist/`)
   - `apps.dashboard.urls` (`/dashboard/...`)
2. Views handle HTTP validation, auth/staff checks, and template rendering.
3. Complex transactional logic (order placement, `select_for_update()` stock reservation, cancellation stock restoration, product stock sync) lives in `apps/orders/services.py` and `apps/inventory/services.py`.
4. Reusable ORM queries (filtering, sorting, category counts, cart/wishlist payloads) live in `selectors.py` modules.

## Security Boundaries

- **Fail-closed production settings:** `config/settings/production.py` defaults `DEBUG = False`, requires `DJANGO_SECRET_KEY`, and enforces secure cookies, SSL redirect, HSTS, and `ALLOWED_HOSTS`.
- **Auth & RBAC:** Registration never auto-promotes users to staff/superuser; `ensure_admin` skips safely without `DJANGO_SUPERUSER_PASSWORD`; logout is POST-only; inactive products are hidden from non-staff; orders are isolated to owner or staff.
- **Payment Integrity:** Only Cash on Delivery (`cod`) is active. eSewa and Khalti stubs in `apps/orders/payments.py` explicitly reject submissions until live credentials and server-side verification are implemented.
- **XSS & Upload Safety:** JS escapes dynamic content and restricts URL schemes; image uploads reject SVGs and malformed files via Pillow verification.

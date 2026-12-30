# Project Structure — Krishna Readymade

```text
KrishnaReadymade/
├── config/
│   ├── settings/
│   │   ├── __init__.py
│   │   ├── base.py              # Shared settings, INSTALLED_APPS, templates, static/media paths
│   │   ├── development.py       # Local dev overrides (DEBUG=True, SQLite default)
│   │   └── production.py        # Fail-closed production settings (HTTPS, HSTS, Postgres via DATABASE_URL)
│   ├── urls.py                  # Root URL routing and custom error handlers
│   ├── wsgi.py                  # Production WSGI entrypoint (defaults to config.settings.production)
│   └── asgi.py                  # ASGI entrypoint (defaults to config.settings.production)
│
├── apps/
│   ├── core/                    # Homepage, new drop, gallery, about, policy pages, SEO, health, media serving
│   ├── accounts/                # Auth views, CustomerProfile model + migration 0001, ensure_admin command
│   ├── store/                   # Canonical models + intact migrations 0001–0009 (app_label="store")
│   ├── categories/              # Collection view & grouped category count selectors
│   ├── products/                # Shop, product detail, selectors, services, REST API
│   ├── inventory/               # Size-wise stock selectors & adjustment services
│   ├── cart/                    # Shopping cart view, selectors, API
│   ├── orders/                  # COD checkout, order services, tracking, history, payment stubs
│   ├── wishlist/                # Wishlist view, selectors, toggle API, move-to-cart
│   └── dashboard/               # Staff dashboard overview, orders, products, new drop, permissions
│
├── templates/
│   ├── base/                    # base.html, auth_base.html, dashboard_base.html
│   ├── components/              # header.html, footer.html, seo.html
│   ├── pages/                   # home.html, new_drop.html, gallery.html, about.html, info_page.html
│   ├── accounts/                # login.html, register.html, profile.html
│   ├── products/                # shop.html, product_detail.html, category.html
│   ├── cart/                    # cart.html
│   ├── orders/                  # checkout.html, order_confirmation.html, order_history.html, order_tracking.html
│   ├── wishlist/                # wishlist.html
│   ├── dashboard/               # overview.html, products.html, product_form.html, new_drop.html, orders.html, order_detail.html, sidenav.html
│   └── errors/                  # base.html, 400.html, 403.html, 404.html, 500.html
│
├── static/
│   ├── css/
│   │   ├── layout/mobile.css
│   │   ├── pages/               # home.css, shop.css, collection.css, new-drop.css, editorial.css, auth.css, orders.css
│   │   └── dashboard/dashboard.css
│   ├── js/
│   │   ├── components/          # navigation.js, product-card.js, editorial.js
│   │   ├── features/            # home.js, shop.js, collection.js, product-detail.js, cart.js
│   │   └── dashboard/product-management.js
│   └── images/
│       ├── branding/favicon.svg
│       ├── banners/             # homepage-collection.webp, homepage-collection.png
│       └── (preserved legacy unused images: d.svg, h.png, homepage-collection copy.png, s.png)
│
├── tests/
│   ├── test_products_and_store.py  # 54 tests (API, auth, security, RBAC, uploads, pages)
│   ├── test_media.py               # 1 test (media route serving)
│   ├── test_orders_inventory.py    # 10 tests (COD checkout, stock transactions, cancellations)
│   ├── test_phase4_experience.py   # 6 tests (profile, notifications, wishlist, discovery, dashboard, policies)
│   └── test_e2e_launch.py          # 3 tests (SEO/health, 11-step E2E journey, Postgres URL parsing)
│
├── requirements/
│   ├── base.txt
│   ├── development.txt
│   └── production.txt
│
├── backend/
│   ├── db.sqlite3               # Preserved local SQLite database
│   └── media/                   # Preserved uploaded product images
│
├── docs/                        # Architecture, setup, database, deployment, env, testing, maintenance, OPERATIONS.md
├── manage.py                    # Root Django CLI entrypoint
├── requirements.txt             # Points to -r requirements/production.txt
├── Procfile                     # Gunicorn start command (config.wsgi:application)
├── build.sh                     # Render build script
├── render.yaml                  # Render Blueprint configuration
├── runtime.txt                  # Python runtime pin for hosting
├── .env.example                 # Environment variable template
├── DEPLOYMENT.md                # Step-by-step Render launch guide
└── README.md
```

# Maintenance & Operations — Krishna Readymade

## Backups & Restore

### Local SQLite (`backend/db.sqlite3`)

```bash
# Backup
cp backend/db.sqlite3 "backup_db_$(date +%Y%m%d).sqlite3"
shasum -a 256 backend/db.sqlite3

# Restore (stop server first)
cp backup_db_YYYYMMDD.sqlite3 backend/db.sqlite3
```

### Production PostgreSQL (Render)

```bash
# Backup
pg_dump "$DATABASE_URL" --format=custom --file="krishna_$(date +%Y%m%d).dump"

# Restore
pg_restore --clean --if-exists --dbname="$DATABASE_URL" krishna_YYYYMMDD.dump
```

See [OPERATIONS.md](OPERATIONS.md) for ongoing staff workflows, incident checklists, and troubleshooting.

## Static & Media Updates

- When modifying files in `static/`, run `python manage.py collectstatic --noinput` before deploying or running tests.
- Never store uploaded product images inside `static/` — uploaded files belong under `MEDIA_ROOT` (`backend/media/` locally, persistent disk or object storage in production).

## Known Technical Debt (Safe Follow-Ups)

1. **Duplicate JS helpers:** `getCsrfToken`, `escapeHtml`, `safeImageUrl`, and `copyTextToClipboard` are still defined locally in individual scripts (`home.js`, `shop.js`, `cart.js`, `product-detail.js`, `product-management.js`, `collection.js`, `product-card.js`, `editorial.js`). Extracting `static/js/core/{csrf,utils}.js` can be done later with thorough browser regression testing.
2. **Legacy unused images in `static/images/`:** `d.svg`, `h.png` (2.5 MB), `homepage-collection copy.png` (2.5 MB), and `s.png` (2.8 MB) were intentionally preserved untouched; remove them only after owner confirmation.
3. **Zero-byte root `db.sqlite3`:** Preserved untouched per Option A; safe to delete once confirmed unused.
4. **Live payment gateways & email:** eSewa/Khalti remain disabled stubs in `apps/orders/payments.py`; transactional email/SMS is not configured yet (notifications are on-site).
5. **Local `.venv` Python version:** Upgrade local `.venv` from Python 3.10 to Python 3.12+ to match `Pillow==13.0.0`.
6. **CSS base token extraction:** Shared resets, typography, and color tokens currently live inside page CSS files rather than `static/css/base/`.

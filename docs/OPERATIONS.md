# Krishna Readymade — Operations, Backup & Staff Guide

## 1. Environment Variables Reference

See [.env.example](../.env.example) for the complete template. Never commit real secret values or `.env` files to Git.

## 2. Database Backup & Restore Guide

### PostgreSQL (Production / Render)

#### Backup
```bash
# Export compressed custom-format dump (safe, portable, restorable)
pg_dump --format=custom --no-owner --no-acl "$DATABASE_URL" > "krishna_backup_$(date +%Y%m%d_%H%M).dump"
```
Store backups securely outside Render (encrypted cloud storage or local offline drive). Enable Render's scheduled automated backups if on a paid PostgreSQL plan.

#### Restore (Staging or Recovery)
```bash
# Verify the dump table of contents first
pg_restore --list krishna_backup_YYYYMMDD_HHMM.dump

# Restore into target database (DESTRUCTIVE if using --clean on existing DB — test on staging first!)
pg_restore --no-owner --no-acl --clean --if-exists --dbname="$TARGET_DATABASE_URL" krishna_backup_YYYYMMDD_HHMM.dump
```

### SQLite (Local Development Only)
```bash
# Safe consistent copy even while app is idle
cp backend/db.sqlite3 "backend/db.backup.$(date +%Y%m%d).sqlite3"
```

### Recovery Verification Checklist
1. Restore latest dump to a **temporary database**, never overwrite live data first.
2. Run `python backend/manage.py check` and `python backend/manage.py migrate --check`.
3. Verify record counts for `auth_user`, `store_product`, `store_productstock`, `store_order`, and `store_orderitem`.
4. Confirm media files are also backed up separately (Render Persistent Disk or S3/Cloudinary).

## 3. Staff Dashboard Usage Guide

Access the staff dashboard at `/dashboard/` (requires a staff or superuser account).

- **Overview (`/dashboard/`):** View Total Orders, Pending Orders, Delivered Orders, Active Order Revenue (NPR, excluding cancelled), Active Products, Recent Orders, and **Low Stock Alerts** (`<= 3` remaining).
- **Orders (`/dashboard/orders/`):**
  - Search by order number (`KR-...`), customer name, phone, or email.
  - Filter by status (`Pending`, `Confirmed`, `Processing`, `Shipped`, `Delivered`, `Cancelled`).
  - Open an order (`/dashboard/orders/<order_number>/`) to view full Nepal delivery address, items, snapshot prices, and notes.
  - Updating status to **Cancelled** automatically restores deducted size stock once inside a database transaction. Reopening a cancelled order re-validates and re-deducts stock.
- **Products (`/admin-products/` or `/dashboard/products/`):**
  - Add/Edit products including `description`, `price`, optional `old_price`, `sizes`, `colors`, **per-size numeric stock**, badge, image (JPG/PNG/WEBP/GIF, max 5 MB, max 4096×4096), and Active/Hidden toggle.
- **New Drop (`/dashboard/new-drop/`):** Manage the featured seasonal campaign block shown on the homepage and `/new-drop/`.
- **Django Admin (`/admin/`):** Full low-level admin access including inline `ProductStock` and `OrderItem` inspection, `CustomerProfile`, `WishlistItem`, and `Notification` records.

## 4. Troubleshooting Guide

| Symptom | Cause | Fix |
| :--- | :--- | :--- |
| `ImproperlyConfigured: DJANGO_SECRET_KEY...` on startup | Running with `DJANGO_DEBUG=0` (default) without `DJANGO_SECRET_KEY` | Set `DJANGO_DEBUG=1` for local dev, or set a strong random `DJANGO_SECRET_KEY` in production |
| `ValueError: Missing staticfiles manifest entry` | New CSS/JS added without rebuilding WhiteNoise manifest | Run `DJANGO_DEBUG=1 python backend/manage.py collectstatic --noinput` |
| `Pillow` install fails on Python 3.10 | Pillow 13 requires Python 3.11+ | Use Python 3.12 (`python3.12 -m venv .venv && pip install -r requirements.txt`) |
| Uploaded product images disappear on Render | Render free plan uses an ephemeral filesystem | Attach a Render Persistent Disk (`/var/data/media`) on Starter+ or migrate to S3/Cloudinary |
| `403 Forbidden` CSRF error on login/checkout | Domain missing from `DJANGO_CSRF_TRUSTED_ORIGINS` or HTTP mismatch | Add full `https://yourdomain.com` origin to `DJANGO_CSRF_TRUSTED_ORIGINS` |
| `/health/` returns `503` | Database unreachable or credentials invalid | Check `DATABASE_URL` and Render PostgreSQL service status/logs |
| `Insufficient stock` on checkout | Per-size `ProductStock` quantity is lower than requested | Restock the specific size in `/dashboard/products/<id>/edit/` or Django Admin |
| `ensure_admin` skips creating admin | `DJANGO_SUPERUSER_PASSWORD` is blank/unset (intentional safe behavior) | Set `DJANGO_SUPERUSER_PASSWORD` in Render env or run `python backend/manage.py createsuperuser` once |

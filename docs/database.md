# Database & Migrations — Krishna Readymade

## Engines

- **Local Development:** SQLite stored at `backend/db.sqlite3` (configured via `BACKEND_DIR / "db.sqlite3"` in `config/settings/base.py`).
- **Production:** PostgreSQL configured through the `DATABASE_URL` environment variable using `dj-database-url` and `psycopg[binary]`.

## Apps & Tables

All tables retain their original Django app labels (`accounts` and `store`) to guarantee zero migration drift:

| App Label | Migration Count | Tables |
|---|---|---|
| `accounts` | 1 (`0001_initial`) | `accounts_customerprofile` |
| `store` | 9 (`0001`–`0009`) | `store_product`, `store_productstock`, `store_cartitem`, `store_newdrop`, `store_order`, `store_orderitem`, `store_wishlistitem`, `store_notification` |

## Key Integrity Guarantees

- **Transaction-Safe Orders:** `apps/orders/services.py` uses `transaction.atomic()` and `select_for_update()` when validating and deducting size-wise stock during COD checkout.
- **Idempotency:** Orders store a unique `idempotency_key` to prevent duplicate submissions.
- **Cancellation Restoration:** Transitioning an eligible order to `cancelled` restores size stock once; reopening re-deducts stock safely.
- **Indexes:** Migration `store.0009` adds targeted indexes for catalog filters, order lookups, and notification feeds.

## Safe Migration Commands

Always check before applying:

```bash
python manage.py makemigrations --check --dry-run
python manage.py showmigrations
python manage.py migrate
```

Never delete existing migration files or reset `backend/db.sqlite3` in place.

## Backups

See [OPERATIONS.md](OPERATIONS.md) and [maintenance.md](maintenance.md) for SQLite and PostgreSQL backup/restore commands.

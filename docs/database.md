# Database & Migrations — Krishna Readymade

## Engines

- **Local Development:** SQLite stored at `backend/db.sqlite3` (preserved untouched via `BACKEND_DIR / "db.sqlite3"` in `config/settings/base.py`).
- **Production (100% Free):** **Neon Free PostgreSQL** configured through `DATABASE_URL` with `ssl_require=True`. When running on Render (`RENDER` env var set), `config/settings/production.py` raises `ImproperlyConfigured` if `DATABASE_URL` is missing — SQLite fallback is disabled.

## Neon Free Tier Limits

- **1 GB storage** per project (no 30-day expiry, no credit card)
- **100 CU-hours/month** compute (~400 hrs/mo at 0.25 CU; scales to zero after 5 min idle)
- **5 GB public egress/month**
- **Action threshold:** Export/prune old data or review usage at **75%** (750 MB storage / 75 CU-hrs / 3.75 GB egress).

## Apps & Tables

All tables retain their original Django app labels (`accounts` and `store`) to guarantee zero migration drift:

| App Label | Migration Count | Tables |
|---|---|---|
| `accounts` | 1 (`0001_initial`) | `accounts_customerprofile` |
| `store` | 9 (`0001`–`0009`) | `store_product`, `store_productstock`, `store_cartitem`, `store_newdrop`, `store_order`, `store_orderitem`, `store_wishlistitem`, `store_notification` |

## Safe Migration Commands

```bash
python manage.py makemigrations --check --dry-run
python manage.py showmigrations
python manage.py migrate
```

Never delete existing migration files or reset `backend/db.sqlite3` in place.

## Automated Encrypted Backups (GitHub Actions)

[.github/workflows/db-backup.yml](../.github/workflows/db-backup.yml) runs every **Sunday at 03:00 UTC** (and manually via `workflow_dispatch`):

1. Requires two GitHub repository secrets: `NEON_DATABASE_URL` and `BACKUP_AGE_RECIPIENT` (an `age1...` **public key** — the private key stays strictly offline).
2. Dumps Neon with `pg_dump --format=custom --no-owner --no-privileges` (under `umask 077`) and checks archive integrity via `pg_restore --list`.
3. Encrypts with **`age` authenticated asymmetric encryption** (X25519 + ChaCha20-Poly1305) — any tampering fails decryption.
4. Generates and verifies a `.sha256` checksum, shreds the plaintext dump via `trap EXIT`, and uploads only `.dump.age` + `.sha256` (90-day retention on GitHub Free).

## Restoring a Backup

```bash
# 1. Verify SHA-256 checksum (`shasum -a 256 -c` on macOS)
sha256sum -c krishna_db_YYYYMMDD_HHMMSS.dump.age.sha256

# 2. Decrypt locally with your private age key (never commit age-key.txt)
age --decrypt -i age-key.txt \
  -o krishna_restore.dump \
  krishna_db_YYYYMMDD_HHMMSS.dump.age

# 3. Verify archive table of contents
pg_restore --list krishna_restore.dump | head -n 30

# 4. Restore into a test Neon branch first, then target DB if verified
pg_restore --clean --if-exists --no-owner --no-privileges \
  --dbname="$TARGET_DATABASE_URL" krishna_restore.dump

# 5. Clean up plaintext file
rm -f krishna_restore.dump
```

## Manual Exports (Local & Production)

```bash
# Local SQLite backup
cp backend/db.sqlite3 "backup_db_$(date +%Y%m%d).sqlite3"

# Manual PostgreSQL dump (authenticated age encryption)
pg_dump --format=custom --no-owner --no-privileges --dbname="$DATABASE_URL" --file=manual.dump
age --encrypt --recipient "$BACKUP_AGE_RECIPIENT" --output manual.dump.age manual.dump
rm -f manual.dump

# Portable Django JSON export (cross-DB migration aid)
python manage.py dumpdata --natural-foreign --natural-primary \
  --exclude contenttypes --exclude auth.permission --indent 2 > krishna_data.json
```

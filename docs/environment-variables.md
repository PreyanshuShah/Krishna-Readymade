# Environment Variables — Krishna Readymade

Never commit real secrets or `.env` files to Git. Copy `.env.example` to `.env` for local overrides, or set production values in the Render Dashboard / GitHub Secrets.

## Render / Django Environment Variables

| Variable | Required on Render | Default (Dev) | Purpose |
|---|---|---|---|
| `PYTHON_VERSION` | Recommended (`3.12.8`) | Local Python | Pins Python runtime on Render |
| `DJANGO_SETTINGS_MODULE` | Yes (`config.settings.production`) | Auto | Selects dev or prod settings module |
| `DJANGO_DEBUG` | Yes (`"0"`) | `"1"` | Disables debug mode in production |
| `DJANGO_SECRET_KEY` | **Yes** (fail-closed) | Dev fallback only | Django signing key (50+ random chars) |
| `DATABASE_URL` | **Yes** (fail-closed) | Unset (`backend/db.sqlite3`) | Neon Free PostgreSQL URL (`?sslmode=require`) |
| `DATABASE_SSL_REQUIRE` | Optional | `"1"` for non-SQLite | Enforces SSL on PostgreSQL connections |
| `CLOUDINARY_URL` | **Yes*** (fail-closed) | Unset (local `backend/media`) | `cloudinary://API_KEY:API_SECRET@CLOUD_NAME` |
| `CLOUDINARY_CLOUD_NAME` | Alt* | Unset | Separate Cloudinary credential |
| `CLOUDINARY_API_KEY` | Alt* | Unset | Separate Cloudinary credential |
| `CLOUDINARY_API_SECRET` | Alt* | Unset | Separate Cloudinary credential |
| `DJANGO_SERVE_MEDIA` | Optional | `"0"` | Keep `"0"` when Cloudinary is active |
| `DJANGO_ALLOWED_HOSTS` | Recommended | `localhost,127.0.0.1` | Comma-separated hostnames (`RENDER_EXTERNAL_HOSTNAME` added automatically) |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Recommended | Empty | Comma-separated HTTPS origins |
| `DJANGO_CUSTOM_DOMAIN` | Optional | Empty | Leave blank until using a custom domain |
| `DJANGO_LOG_LEVEL` | Optional | `INFO` | Console logger verbosity |
| `DJANGO_SECURE_SSL_REDIRECT` | Optional | `"1"` in prod | Redirect HTTP → HTTPS |
| `DJANGO_SECURE_HSTS_SECONDS` | Optional | `"3600"` in prod | HSTS max-age |
| `DJANGO_SUPERUSER_USERNAME` | Optional | `admin` | Username used by `ensure_admin` |
| `DJANGO_SUPERUSER_EMAIL` | Optional | Empty | Email used by `ensure_admin` |
| `DJANGO_SUPERUSER_PASSWORD` | Optional | Empty | Empty skips promotion safely |

*\*Provide either `CLOUDINARY_URL` OR all three `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, and `CLOUDINARY_API_SECRET`.*

## GitHub Actions Repository Secrets (Weekly Encrypted Backup)

| Secret | Purpose |
|---|---|
| `NEON_DATABASE_URL` | Neon PostgreSQL connection string used by `pg_dump` in `.github/workflows/db-backup.yml` |
| `BACKUP_AGE_RECIPIENT` | `age` **public key** (`age1...`) used for authenticated encryption (X25519 + ChaCha20-Poly1305) in `.github/workflows/db-backup.yml`. Never store the private key in GitHub. |

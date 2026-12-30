# Environment Variables — Krishna Readymade

Never commit real secrets to Git. Copy `.env.example` to `.env` for local overrides, or configure these in the Render dashboard.

| Variable | Required in Prod | Default (Dev) | Purpose |
|---|---|---|---|
| `DJANGO_SETTINGS_MODULE` | Yes (Render sets it) | Auto (`development` if `DJANGO_DEBUG!=0`, else `production`) | Selects `config.settings.development` or `config.settings.production` |
| `DJANGO_DEBUG` | Yes (`"0"`) | `"1"` | Enables/disables debug mode |
| `DJANGO_SECRET_KEY` | **Yes** (fail-closed) | Dev fallback only | Django cryptographic signing key (50+ random chars) |
| `DATABASE_URL` | **Yes** | Unset (`backend/db.sqlite3`) | PostgreSQL connection URL parsed by `dj-database-url` |
| `DJANGO_ALLOWED_HOSTS` | **Yes** | `localhost,127.0.0.1` | Comma-separated allowed hostnames |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | **Yes** | Empty | Comma-separated HTTPS origins for CSRF checks |
| `DJANGO_CUSTOM_DOMAIN` | Optional | Empty | Custom domain appended to allowed hosts/CSRF origins |
| `DJANGO_LOG_LEVEL` | Optional | `INFO` | Console logger verbosity |
| `DJANGO_SECURE_SSL_REDIRECT` | Optional | `1` in prod | Redirect HTTP to HTTPS |
| `DJANGO_SECURE_HSTS_SECONDS` | Optional | `3600` in prod | HTTP Strict Transport Security max-age |
| `DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS` | Optional | `0` in prod | Set `1` only if all subdomains use HTTPS |
| `DJANGO_SECURE_HSTS_PRELOAD` | Optional | `0` in prod | Set `1` only when submitting to HSTS preload list |
| `DJANGO_MEDIA_ROOT` | Optional | `backend/media` | Filesystem directory for uploaded media (e.g. `/var/data/media` on Render Disk) |
| `DJANGO_SERVE_MEDIA` | Optional | `1` in `render.yaml` | Serves uploaded `/media/` files via Django when `DEBUG=False` |
| `DJANGO_SUPERUSER_USERNAME` | Optional | `admin` | Username used by `manage.py ensure_admin` |
| `DJANGO_SUPERUSER_EMAIL` | Optional | Empty | Email used by `manage.py ensure_admin` |
| `DJANGO_SUPERUSER_PASSWORD` | Optional | Empty | If unset, `ensure_admin` safely skips without promoting any user |

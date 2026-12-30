# Production Deployment Guide (Render)

Krishna Readymade is a Django 5.2 LTS application backed by PostgreSQL and served via Gunicorn + WhiteNoise.

> **Important:** Do not deploy automatically or change DNS without explicit approval. Make sure all `[Owner confirmation required: ...]` placeholders on policy/contact pages are finalized before opening to real customers.

## 1. Render Service Setup

1. Ensure your repository is pushed to GitHub **without** `.env`, `backend/db.sqlite3`, or personal untracked documents (`Documents.PNG`, `P0190998.pdf`, `krishna_readymade_domain_request.png`).
2. Create a **Render PostgreSQL** database (recommended Starter plan for production backups).
3. Create a **Render Web Service** (or use `render.yaml` Blueprint):
   - **Runtime:** Python (`python-3.12.8` from `runtime.txt`)
   - **Build Command:** `./build.sh`
   - **Start Command:** `gunicorn --chdir backend krishna_backend.wsgi:application --workers 2 --timeout 60`
   - **Health Check Path:** `/health/`

## 2. Required Environment Variables

| Variable | Value / Notes |
| :--- | :--- |
| `DJANGO_DEBUG` | `0` (production fail-closed default) |
| `DJANGO_SECRET_KEY` | Long random 50+ char value (never `django-insecure-...`) |
| `DATABASE_URL` | Render PostgreSQL internal connection string |
| `DJANGO_ALLOWED_HOSTS` | `<service>.onrender.com,yourdomain.com,www.yourdomain.com` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://<service>.onrender.com,https://yourdomain.com,https://www.yourdomain.com` |
| `DJANGO_CUSTOM_DOMAIN` | Optional: `yourdomain.com` (auto-adds apex + `www` to allowed hosts & CSRF origins) |
| `DJANGO_SERVE_MEDIA` | `1` when serving uploads directly from Django / persistent disk |
| `DJANGO_MEDIA_ROOT` | `/var/data/media` when using a Render Persistent Disk |
| `DJANGO_LOG_LEVEL` | `INFO` (or `WARNING`) |
| `DJANGO_SECURE_SSL_REDIRECT` | `1` |
| `DJANGO_SECURE_HSTS_SECONDS` | `3600` initially; raise to `31536000` once HTTPS is fully verified |
| `DJANGO_SUPERUSER_USERNAME` | e.g. `admin` |
| `DJANGO_SUPERUSER_EMAIL` | Your admin email (do not hardcode personal email in git) |
| `DJANGO_SUPERUSER_PASSWORD` | Strong private password (set in Render dashboard only) |

> If `DJANGO_SUPERUSER_PASSWORD` is left blank, `ensure_admin` safely skips without promoting any existing user.

## 3. Persistent Media Storage (CRITICAL)

Render's **free plan** uses an ephemeral filesystem — uploaded product images are wiped on every redeploy or restart.

Before launching with real product uploads, pick one of:
- **Option A — Render Persistent Disk (Starter plan+):**
  1. Attach a persistent disk mounted at `/var/data` (1 GB+ to start).
  2. Set `DJANGO_MEDIA_ROOT=/var/data/media` and `DJANGO_SERVE_MEDIA=1`.
  3. Copy initial media assets if needed.
- **Option B — Object Storage (Recommended long-term):** S3, Cloudflare R2, or Cloudinary via `django-storages`.

## 4. Custom Domain & DNS Instructions

Once your Render Web Service is live and passing `/health/`:

1. In Render → Service → **Settings → Custom Domains**, add:
   - `yourdomain.com` (apex/root)
   - `www.yourdomain.com`
2. Configure these DNS records at your registrar (e.g., Mercantile / `.com.np` DNS manager or Cloudflare):
   - **Apex (`@`):** `A` record pointing to Render's provided IP address (typically shown in Render Custom Domains UI).
   - **Subdomain (`www`):** `CNAME` record pointing to `<your-service>.onrender.com`.
3. Wait for DNS propagation and verify Render automatically provisions the TLS/SSL certificate.
4. Confirm `DJANGO_CUSTOM_DOMAIN`, `DJANGO_ALLOWED_HOSTS`, and `DJANGO_CSRF_TRUSTED_ORIGINS` match your final domain.
5. Verify HTTPS redirect works (`http://yourdomain.com` → `https://yourdomain.com`) and test a CSRF-protected form (`POST /login/`, checkout).

## 5. Pre-Launch Verification Commands

```bash
DJANGO_DEBUG=0 \
DJANGO_SECRET_KEY="<set-in-env-only>" \
DJANGO_ALLOWED_HOSTS="yourdomain.com,www.yourdomain.com" \
python backend/manage.py check --deploy
```

Check live endpoints after deploy:
- `GET /health/` → `{"status": "ok", "database": "ok"}` (`200`)
- `GET /robots.txt` → valid robots rules + sitemap URL
- `GET /sitemap.xml` → valid XML with public pages & active products
- Complete one real test COD order, verify stock deduction, update status in `/dashboard/orders/`, cancel test order, and confirm stock restored.

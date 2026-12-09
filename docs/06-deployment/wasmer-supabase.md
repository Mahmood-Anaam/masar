# Deployment Guide — Wasmer Edge + Supabase

| Item | Value |
|---|---|
| Phase | Deployment (SDLC 6) |
| Applies to | Masar ≥ 0.1 (milestone M0 onwards) |
| Supabase project | `masar` — ref `blyyesxuoevwztkarbfq` — `https://blyyesxuoevwztkarbfq.supabase.co` |
| Last updated | 2026-12-09 |

Masar is deployed **once per organization**: one Wasmer Edge app (the web application) and
one Supabase project (PostgreSQL database and authentication). The same steps are used for
staging and production.

---

## 1. How the deployment works

```
GitHub (branch develop / main) ──push──▶ Wasmer Edge (build + run Django via WSGI)
                                               │
                                               ├──▶ Supabase PostgreSQL (transaction pooler, port 6543)
                                               └──▶ Supabase Auth (HTTPS API)
```

- Wasmer detects a Django project from `pyproject.toml` / `requirements.txt` and `manage.py`,
  installs the dependencies, runs the app through WSGI and runs Django migrations after
  deploying.
- The WSGI entrypoint is `config.wsgi:app` (`WSGI_APPLICATION = "config.wsgi.app"`), the
  convention used by Wasmer's Django starter.
- Static files (CSS, fonts, JavaScript) are committed to the repository and served by
  WhiteNoise directly from the app's static directories; no `collectstatic` step is required.
- Every `migrate` automatically enables Row Level Security on all tables, so Supabase's
  public REST API cannot read Masar data.

## 2. Environments

| Environment | Wasmer app (suggested name) | Git branch | Supabase project |
|---|---|---|---|
| Staging | `masar-staging` | `develop` | `masar` (shared during development) |
| Production | `masar` | `main` | `masar` (or a dedicated production project before go-live) |

> Recommendation: before go-live, create a separate Supabase project for production so test
> data and real continuity data never share a database.

## 3. Collect the Supabase values

In the Supabase dashboard of the project:

| Value | Where | Used as |
|---|---|---|
| Project URL | Project Settings → API (or *Connect*) | `SUPABASE_URL` = `https://blyyesxuoevwztkarbfq.supabase.co` |
| Anon / publishable key | Project Settings → API keys | `SUPABASE_ANON_KEY` |
| Service role / secret key | Project Settings → API keys | `SUPABASE_SERVICE_ROLE_KEY` (**secret**, server only) |
| Transaction pooler connection string | *Connect* button → **Transaction pooler** (port **6543**) | `DATABASE_URL` (replace `[YOUR-PASSWORD]` with the database password) |

The transaction pooler is used because the direct database host is IPv6-only. Masar detects
port 6543 and automatically disables server-side cursors and prepared statements, which the
pooler does not support.

If the database password contains special characters (`@ : / ? # %`), URL-encode them in
`DATABASE_URL` (for example `@` → `%40`).

## 4. Create and connect the Wasmer app

1. Sign in to the Wasmer dashboard and create a new app (or open the existing one).
2. Open the app's **Git** settings, choose **GitHub**, authorize Wasmer for the repository
   `Mahmood-Anaam/masar`, and select the branch (`develop` for staging, `main` for
   production).
3. Open the app's **Settings → Environment variables / Secrets** and add the variables in
   §5 **before the first deployment**.
4. Deploy. Later pushes to the selected branch deploy automatically.

## 5. Environment variables

Add as **Secrets** (values hidden):

| Name | Example / rule |
|---|---|
| `DJANGO_SECRET_KEY` | 64+ random characters: `python -c "import secrets; print(secrets.token_urlsafe(64))"`. Different per environment. |
| `DATABASE_URL` | `postgresql://postgres.blyyesxuoevwztkarbfq:<password>@aws-0-<region>.pooler.supabase.com:6543/postgres` |
| `SUPABASE_ANON_KEY` | from §3 |
| `SUPABASE_SERVICE_ROLE_KEY` | from §3 |

Add as plain environment variables:

| Name | Value |
|---|---|
| `DJANGO_SETTINGS_MODULE` | `config.settings.prod` (**required** — also used by the post-deploy `migrate`) |
| `ALLOWED_HOSTS` | the app host, e.g. `masar-staging.wasmer.app` (comma-separated if several) |
| `CSRF_TRUSTED_ORIGINS` | e.g. `https://masar-staging.wasmer.app` |
| `SUPABASE_URL` | `https://blyyesxuoevwztkarbfq.supabase.co` |
| `TIME_ZONE` | `Asia/Riyadh` (optional) |
| `MASAR_BRAND_NAME` | organization display name (optional) |
| `MASAR_VERSION` | release tag or commit, shown in the footer and `/health/` (optional) |

Production settings refuse to start without `DJANGO_SECRET_KEY` and `ALLOWED_HOSTS`.

## 6. Verify a deployment

| # | Check | Expected |
|---|---|---|
| 1 | `GET https://<host>/health/` | HTTP 200, `{"status":"ok","database":"ok","supabase_auth":"ok"}` |
| 2 | `GET https://<host>/` | Redirects to `/ar/` (or `/en/` for English browsers) |
| 3 | `/ar/` | Arabic, right-to-left, Cairo font, Masar styling |
| 4 | `/en/` | English, left-to-right |
| 5 | `http://<host>/ar/` | Redirects to HTTPS |
| 6 | `/en/does-not-exist/` | Branded "Page not found" page, no technical details |
| 7 | Supabase → Advisors (or Supabase connector `get_issues`) | No "RLS disabled in public" findings |
| 8 | Supabase → Table editor | Django tables exist (`django_migrations`, `accounts_user`, …) |

If `/health/` reports `"database":"error"`, check `DATABASE_URL` (pooler host, port 6543,
password encoding) and the Wasmer logs. If it reports `"supabase_auth":"error"`, check
`SUPABASE_URL` and `SUPABASE_ANON_KEY`.

## 7. First administrator

From milestone M2 a management command creates the first administrator and sends the
Supabase invitation. Until then no user accounts are needed.

## 8. Supabase Auth configuration (needed from milestone M2)

Configured in the Supabase dashboard (Authentication section); the exact screens are
documented in M2:

- Disable public sign-ups (accounts are created only by invitation).
- Site URL and redirect allow-list = the Masar host.
- E-mail templates for *Invite user* and *Reset password* link to
  `{{ .SiteURL }}/auth/confirm?token_hash={{ .TokenHash }}&type=invite|recovery`.
- Custom SMTP before go-live (the built-in sender is rate-limited and not for production).

## 9. Spike log (M0)

| Date | Check | Result | Notes |
|---|---|---|---|
| 2026-12-09 | Supabase advisors baseline (`get_issues`, all types) | Pass | No issues before any table existed. |
| 2026-12-09 | Production settings served locally through `config.wsgi:app` | Pass | `/health/` ok, `/ar/` 200, static CSS/fonts/admin assets 200 without `collectstatic`, HTTP → HTTPS redirect, branded 404. |
| pending | First Wasmer deployment of `develop` | — | Needs stakeholder action §4–§5. |
| pending | psycopg (binary) runs on Wasmer | — | Fallback: switch dependency to pure-Python `psycopg`. |
| pending | Post-deploy migrations + RLS on Supabase | — | Verify with checks 7–8. |

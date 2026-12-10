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

- Wasmer (Anybuild) detects a Django project, installs the dependencies as WASIX wheels
  (including a WASIX build of `psycopg-binary`), runs the app with **uvicorn** on the ASGI
  entrypoint `config.asgi:application`, and runs Django migrations after each deployment.
- `config.wsgi:app` is also exported (Wasmer's WSGI convention) for alternative setups.
- Static files (CSS, fonts, JavaScript) are committed to the repository and served by
  WhiteNoise directly from the app's static directories; no `collectstatic` step is required.
- Every `migrate` automatically enables Row Level Security on all tables, so Supabase's
  public REST API cannot read Masar data.

## 2. Environments

| Environment | Wasmer app (suggested name) | Git branch | Supabase project |
|---|---|---|---|
| Staging | `masar-staging` | `develop` | `masar` (shared during development) |
| Production | `masar` → <https://masar.wasmer.app> | `main` | `masar` (or a dedicated production project before go-live) |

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

1. Open <https://wasmer.io/new> → **Import from GitHub** → search `masar` → **Import**.
   Wasmer imports the repository's **default branch (`main`)**; the import page has no branch
   selector, so `main` must contain the release to deploy.
2. **Project preset:** `django`. **Enable Database:** off (Masar uses Supabase).
3. **Build Settings** (verified on the first deployment, 2026-12-10):

   | Setting | Value |
   |---|---|
   | Start Command | **on** — `python -m masar.serve` (from v0.2.1: invites the bootstrap administrators, then starts uvicorn on `config.asgi:application`, port 8000; before that, `python -m uvicorn config.asgi:application --host 0.0.0.0 --port 8000`). The start command runs **without a shell**, so `cmd1 && cmd2` must not be used. |
   | Build Command | **off** (Wasmer's default) |
   | Install Command | **off** (Wasmer's default) |

   Why: Wasmer installs the `[project]` dependencies itself as WASIX (WebAssembly) wheels and
   adds `uvicorn`; a custom `uv sync` install runs before the project files are copied and
   fails. Wasmer cannot auto-detect the entrypoint for our `config/` layout ("no main file was
   detected"), so the start command is required. Migrations run automatically in Wasmer's
   `after_deploy` step (`python manage.py migrate`, using `DJANGO_SETTINGS_MODULE`).
4. **Environment variables:** add every variable in §5 before deploying.
5. Press **Deploy**. Later pushes to `main` deploy automatically.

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
| `MASAR_SITE_URL` | `https://masar.wasmer.app` — **required from M2**; used in invitation and password-reset links; must equal the Supabase Site URL |
| `MASAR_BOOTSTRAP_ADMIN_EMAIL` | e-mail of the first administrator, or several separated by commas (from M2). The start command invites these addresses once, when no active administrator exists. |
| `MASAR_BOOTSTRAP_ADMIN_NAME` | display name of the first administrator (optional) |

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

`python manage.py bootstrap_admin` (run by `python -m masar.serve` on every start) invites every address in
`MASAR_BOOTSTRAP_ADMIN_EMAIL` (comma-separated) as administrator when no active administrator exists. It is
idempotent, never blocks start-up, and logs what it did (`bootstrap_admin: …`). The invited
person opens the e-mail link, sets a password and can then invite everyone else from
**Users → Invite user**. The variable can be removed after the first sign-in.

## 8. Supabase Auth configuration (from M2)

Follow [`supabase-auth.md`](supabase-auth.md): disable public sign-up, set the Site URL and
redirect URL, install the invitation and password-reset e-mail templates, set the password
policy, and configure SMTP before go-live.

## 9. Spike log (M0)

| Date | Check | Result | Notes |
|---|---|---|---|
| 2026-12-09 | Supabase advisors baseline (`get_issues`, all types) | Pass | No issues before any table existed. |
| 2026-12-09 | Production settings served locally through `config.wsgi:app` | Pass | `/health/` ok, `/ar/` 200, static CSS/fonts/admin assets 200 without `collectstatic`, HTTP → HTTPS redirect, branded 404. |
| 2026-12-10 | Bootstrap on start | Change | Replaced the planned `bootstrap_admin && uvicorn …` start command (no shell on WASIX) with the single-process entry point `python -m masar.serve`. |
| 2026-12-10 | First deployment attempt (custom install/build commands) | Fail | `uv sync` install ran before `pyproject.toml` was copied; fixed by using Wasmer's default install/build and an explicit start command (§4). |
| 2026-12-10 | First Wasmer deployment of `main` (v0.1.0) to `https://masar.wasmer.app` | Pass | Build + deploy succeeded. |
| 2026-12-10 | `/health/` | Pass | `{"status":"ok","database":"ok","supabase_auth":"ok"}` |
| 2026-12-10 | psycopg on Wasmer | Pass | Wasmer provides `psycopg_binary …+wasix` wheels; no fallback needed (risk R3 retired). |
| 2026-12-10 | UI checks | Pass | `/ar/` RTL and `/en/` LTR with fonts and CSS, branded Arabic 404. |
| 2026-12-10 | Post-deploy migrations + RLS (Supabase advisors) | Pass | 10 Django tables created, all with RLS; only informational findings: "RLS enabled, no policy" (intended deny-all for the Data API) and "unused index" (empty database). |
| 2026-12-10 | v0.2.1 configuration | Pass | Wasmer variables `MASAR_SITE_URL` and `MASAR_BOOTSTRAP_ADMIN_EMAIL` (runtime) saved; start command set to `python -m masar.serve`. Build settings apply only to the *next* deployment, so a new deployment of `main` is required after changing them. |

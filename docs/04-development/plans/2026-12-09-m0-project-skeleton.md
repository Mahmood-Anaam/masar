# M0 — Project Skeleton, Tooling and Deployment Spike — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A deployable, bilingual (AR/EN, RTL/LTR) Django 5.2 skeleton with the design system, security baseline, CI, and a verified deployment to Wasmer Edge connected to Supabase PostgreSQL.

**Architecture:** Django monolith (`config/` project, apps under `masar/`), settings split by environment and read from environment variables, server-rendered templates with Tailwind/HTMX/Alpine vendored locally. A `/health/` endpoint proves database and Supabase Auth reachability on Wasmer.

**Tech Stack:** Python 3.13, Django 5.2 LTS, psycopg 3, django-environ, WhiteNoise, django-csp, httpx, pytest/pytest-django, ruff, uv, Tailwind CSS 3 (Node at dev time only), HTMX 2, Alpine.js 3 (CSP build), Chart.js 4, Cairo + Inter fonts.

**Spec:** `docs/03-design/architecture-design.md` (§3, §4.2, §5.1, §9.1, §10, §11, §13 M0)

**Branch:** `feature/project-skeleton` from `develop`; PR into `develop` at the end.

## Global Constraints

- Django `>=5.2,<5.3`; Python `>=3.12`; packaging with `uv` (`pyproject.toml` + `uv.lock`) plus exported `requirements.txt`.
- No organization-specific value in code; every deploy-specific value comes from environment variables.
- Default language Arabic (`ar`), second English (`en`); URLs prefixed `/ar/…`, `/en/…`.
- No CDN: all JS, CSS and fonts served from `static/`.
- Secrets never committed: `.env` git-ignored; `.env.example` lists names only.
- Wasmer entrypoint `config.wsgi:app` (module also exports `application`).
- Supabase: Row Level Security enabled on every table in schema `public`.
- Commits: Conventional Commits, ending with the Co-Authored-By / Claude-Session lines.
- Colours (design §9.1): primary `#0E5E6F`, accent `#C8963E`, background `#F6F8F9`, success `#15803D`, warning `#B45309`, danger `#B42318`, info `#1D4ED8`.

## Review Focus

1. Request to `/` with `Accept-Language: en` → redirected to `/en/`; with no header → `/ar/` (Task 4 test).
2. Database unreachable → `/health/` returns HTTP 503 with `"database": "error"`, never a 500 page or a stack trace (Task 3 test).
3. Production settings with `DEBUG` missing from env → `DEBUG` is `False` and startup fails fast if `DJANGO_SECRET_KEY` is missing (Task 2 test).
4. `DATABASE_URL` pointing at the Supabase transaction pooler (port 6543) → server-side cursors disabled and prepared statements off (Task 2 test).
5. Mixed Arabic/English user text rendered inside an LTR page keeps correct direction via `dir="auto"` (Task 5 test on the component template).

---

## File structure

```
pyproject.toml, uv.lock, requirements.txt, .python-version, .env.example, .gitignore,
.pre-commit-config.yaml, package.json, tailwind.config.js, manage.py
config/__init__.py, config/urls.py, config/wsgi.py, config/asgi.py
config/settings/{__init__,base,dev,test,prod}.py
masar/__init__.py
masar/core/{__init__,apps,views,urls,db,context_processors}.py
masar/core/management/commands/enable_rls.py
masar/accounts/{__init__,apps,models,admin}.py + migrations/0001_initial.py
templates/base.html, templates/layouts/app_shell.html, templates/components/*.html
templates/core/home.html, templates/core/styleguide.html, templates/{400,403,404,500}.html
static/src/tailwind.css → static/css/app.css (compiled, committed)
static/vendor/{htmx.min.js, alpine-csp.min.js, chart.umd.min.js}
static/fonts/{cairo,inter}/*.woff2, static/img/logo-masar.svg
locale/{ar,en}/LC_MESSAGES/django.po|.mo
tests/conftest.py, tests/core/*.py, tests/accounts/test_user_model.py
.github/workflows/ci.yml
docs/04-development/{local-setup,git-workflow,coding-standards}.md
docs/06-deployment/wasmer-supabase.md, docs/README.md, README.md
```

---

### Task 1: Python project and tooling

**Files:** Create `pyproject.toml`, `.python-version` (`3.13`), `.env.example`, `.pre-commit-config.yaml`; modify `.gitignore` (add `.env`, `.venv/`, `staticfiles/`, `node_modules/`, `*.sqlite3`, `.ruff_cache/`).

**Interfaces:** Produces the `uv` environment and commands `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .`.

- [ ] **Step 1:** `pyproject.toml` with runtime deps: `django>=5.2,<5.3`, `psycopg[binary]>=3.2`, `django-environ>=0.11`, `whitenoise>=6.9`, `django-csp>=4.0`, `httpx>=0.27`, `openpyxl>=3.1`; dev group: `pytest`, `pytest-django`, `pytest-cov`, `factory-boy`, `hypothesis`, `respx`, `ruff`, `pre-commit`, `pip-audit`. Ruff: line-length 100, target py312, rules `E,F,I,B,UP,DJ,S` (ignore `S101` in tests). Pytest: `DJANGO_SETTINGS_MODULE=config.settings.test`, `--strict-markers`.
- [ ] **Step 2:** `uv sync` → succeeds; `uv export --no-dev --no-hashes -o requirements.txt`.
- [ ] **Step 3:** `.env.example` with names only: `DJANGO_SETTINGS_MODULE, DJANGO_SECRET_KEY, DJANGO_DEBUG, ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS, DATABASE_URL, SUPABASE_URL, SUPABASE_ANON_KEY, SUPABASE_SERVICE_ROLE_KEY`, each with a comment.
- [ ] **Step 4:** Commit `chore: set up uv project, ruff, pytest and pre-commit`.

### Task 2: Settings, database configuration, WSGI entrypoint

**Files:** Create `manage.py`, `config/settings/{base,dev,test,prod}.py`, `config/wsgi.py`, `config/asgi.py`, `config/urls.py`, `masar/core/db.py`; Test `tests/core/test_settings.py`, `tests/core/test_db_config.py`.

**Interfaces:**
- Produces `masar.core.db.build_database_config(url: str) -> dict` (Django `DATABASES['default']` dict).
- `config.wsgi.app` and `config.wsgi.application` (same object).

- [ ] **Step 1: Failing tests**
```python
def test_pooler_url_disables_server_side_cursors_and_prepared_statements():
    cfg = build_database_config("postgresql://u:p@aws-0-eu.pooler.supabase.com:6543/postgres")
    assert cfg["ENGINE"] == "django.db.backends.postgresql"
    assert cfg["DISABLE_SERVER_SIDE_CURSORS"] is True
    assert cfg["OPTIONS"]["prepare_threshold"] is None
    assert cfg["CONN_MAX_AGE"] == 0
    assert cfg["OPTIONS"]["sslmode"] == "require"


def test_direct_url_keeps_persistent_connections():
    cfg = build_database_config("postgresql://u:p@localhost:5432/masar")
    assert cfg["DISABLE_SERVER_SIDE_CURSORS"] is False
    assert cfg["CONN_MAX_AGE"] == 60


def test_prod_settings_require_secret_key(
    monkeypatch,
):  # import config.settings.prod with env unset
    ...  # expect django.core.exceptions.ImproperlyConfigured


def test_prod_settings_security_flags():  # with required env set
    assert prod.DEBUG is False and prod.SECURE_SSL_REDIRECT and prod.SESSION_COOKIE_SECURE
    assert prod.CSRF_COOKIE_SECURE and prod.SECURE_HSTS_SECONDS == 31536000
```
- [ ] **Step 2:** `uv run pytest tests/core -q` → FAIL (modules missing).
- [ ] **Step 3:** Implement. `build_database_config`: port 6543 or host containing `pooler.supabase.com` with port 6543 ⇒ transaction-pooler mode; host not `localhost/127.0.0.1` ⇒ `sslmode=require`. `base.py`: `AUTH_USER_MODEL="accounts.User"`, `LANGUAGE_CODE="ar"`, `LANGUAGES=[("ar","العربية"),("en","English")]`, `TIME_ZONE` from env (default `Asia/Riyadh`), `USE_TZ=True`, `LOCALE_PATHS`, templates dir, WhiteNoise middleware + `CompressedManifestStaticFilesStorage` (prod only), `SESSION_COOKIE_AGE=1800`, `SESSION_SAVE_EVERY_REQUEST=True`. `dev.py`: DEBUG on, default local `DATABASE_URL=postgresql://masar:masar@localhost:5432/masar`. `test.py`: fast password hasher, local Postgres DB. `prod.py`: `env.str("DJANGO_SECRET_KEY")` (no default), HSTS/SSL/cookie flags, `SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO","https")`, JSON-ish logging to stdout.
- [ ] **Step 4:** Tests PASS; `uv run python manage.py check --deploy --settings=config.settings.prod` with dummy env → no errors other than accepted warnings (document any).
- [ ] **Step 5:** Commit `feat(core): add environment-based settings, database config and WSGI entrypoint`.

### Task 3: Custom user model, health endpoint, RLS command

Custom user must exist before the first migration (design §5.1); full auth comes in M2.

**Files:** Create `masar/accounts/{apps,models,admin}.py` + migration; `masar/core/{apps,views,urls}.py`; `masar/core/management/commands/enable_rls.py`; Test `tests/accounts/test_user_model.py`, `tests/core/test_health.py`, `tests/core/test_enable_rls.py`.

**Interfaces:**
- `accounts.User(AbstractBaseUser, PermissionsMixin)`: fields `email` (unique, `USERNAME_FIELD`), `full_name`, `supabase_uid` (UUID, unique, null), `preferred_language` (choices `ar|en`, default `ar`), `is_active`, `is_staff`, `date_joined`; `UserManager.create_user(email, full_name="", **extra)` sets unusable password; `create_superuser(email, password, **extra)`.
- `GET /health/` (not language-prefixed) → JSON `{"status": "ok"|"degraded", "database": "ok"|"error", "supabase_auth": "ok"|"error"|"not_configured", "version": "<git sha or 'dev'>"}`; HTTP 200 if database ok, else 503.
- Management command `enable_rls` → enables RLS on all `public` tables; no-op on non-PostgreSQL; also run automatically from a `post_migrate` handler in `core.apps`.

- [ ] **Step 1: Failing tests**
```python
def test_create_user_has_unusable_password(db):
    u = User.objects.create_user(email="Owner@Example.com", full_name="مالك الخدمة")
    assert u.email == "owner@example.com" and not u.has_usable_password()


def test_health_ok(client, db, settings):
    settings.SUPABASE_URL = ""
    r = client.get("/health/")
    assert r.status_code == 200 and r.json()["database"] == "ok"
    assert r.json()["supabase_auth"] == "not_configured"


def test_health_db_down_returns_503(
    client, monkeypatch
):  # patch connection.ensure_connection to raise OperationalError
    r = client.get("/health/")
    assert r.status_code == 503 and r.json()["database"] == "error"
    assert "Traceback" not in r.content.decode()


def test_health_checks_supabase_auth(client, db, settings, respx_mock):
    settings.SUPABASE_URL = "https://x.supabase.co"
    settings.SUPABASE_ANON_KEY = "anon"
    respx_mock.get("https://x.supabase.co/auth/v1/health").respond(200, json={})
    assert client.get("/health/").json()["supabase_auth"] == "ok"


def test_enable_rls_turns_on_rls_for_public_tables(db):
    call_command("enable_rls")
    # SELECT relname FROM pg_class JOIN pg_namespace … WHERE nspname='public' AND relkind='r' AND NOT relrowsecurity
    assert rows == []
```
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement; email normalized to lower case; Supabase check uses `httpx.get(..., headers={"apikey": anon}, timeout=3)`; health view exempt from login, never cached (`never_cache`).
- [ ] **Step 4:** `uv run python manage.py makemigrations accounts` then tests PASS.
- [ ] **Step 5:** Commit `feat(core): add custom user model, health endpoint and RLS enforcement`.

### Task 4: Internationalization and language switching

**Files:** Modify `config/urls.py`, `config/settings/base.py`; create `masar/core/context_processors.py`, `templates/core/home.html`, `locale/ar|en/LC_MESSAGES/django.po`; Test `tests/core/test_i18n.py`.

**Interfaces:** `i18n_patterns(..., prefix_default_language=True)`; `set_language` view at `/i18n/setlang/`; context processor `masar.core.context_processors.ui` → `{"text_direction": "rtl"|"ltr", "other_language": {"code","name"}}`.

- [ ] **Step 1: Failing tests**
```python
def test_root_redirects_to_arabic_by_default(client):
    assert client.get("/").url == "/ar/"


def test_root_respects_accept_language_en(client):
    assert client.get("/", HTTP_ACCEPT_LANGUAGE="en").url == "/en/"


def test_arabic_page_is_rtl(client):
    html = client.get("/ar/").content.decode()
    assert '<html lang="ar" dir="rtl"' in html and "مسار" in html


def test_english_page_is_ltr(client):
    assert '<html lang="en" dir="ltr"' in client.get("/en/").content.decode()


def test_language_switch_posts_to_setlang(client):
    r = client.post("/i18n/setlang/", {"language": "en", "next": "/ar/"})
    assert r.url == "/en/"
```
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** Implement; home is a placeholder welcome page (brand + "under construction" copy, translated). `uv run python manage.py makemessages -l ar -l en` then `compilemessages`; commit `.po` and `.mo`.
- [ ] **Step 4:** PASS.
- [ ] **Step 5:** Commit `feat(i18n): add Arabic/English URLs, RTL/LTR and language switcher`.

### Task 5: Design system and base layout

**Files:** Create `package.json` (devDeps `tailwindcss@3`, `@tailwindcss/forms`, `@fontsource/cairo`, `@fontsource/inter`, `htmx.org@2`, `@alpinejs/csp@3`, `chart.js@4`; script `build:css`, `vendor` copying JS/fonts into `static/`), `tailwind.config.js`, `static/src/tailwind.css`, compiled `static/css/app.css`, `static/vendor/*`, `static/fonts/*`, `static/img/logo-masar.svg`; templates `base.html`, `layouts/app_shell.html`, `components/{button,badge,card,kpi_card,alert,user_text}.html`, `core/styleguide.html`, error pages `400/403/404/500.html`; Test `tests/core/test_layout.py`.

**Interfaces:**
- Tailwind theme tokens: `colors.primary` 50–900 with 700 = `#0E5E6F`; `colors.accent.DEFAULT = #C8963E`; `colors.surface = #F6F8F9`; semantic `success/warning/danger/info` (Global Constraints); `fontFamily.arabic = ["Cairo", …]`, `fontFamily.latin = ["Inter", "Cairo", …]`. Body uses `font-arabic` when `lang=ar`, `font-latin` when `lang=en`.
- Logical properties only (`ms-/me-/ps-/pe-/start-/end-`); no `ml-/mr-/left-/right-` in templates (enforced by test).
- Component include API: `{% include "components/badge.html" with label=… color=… %}`; `components/user_text.html` renders `<span dir="auto">{{ text }}</span>`.
- `/ar/styleguide/` and `/en/styleguide/` available only when `DEBUG=True`.

- [ ] **Step 1: Failing tests**
```python
def test_base_loads_only_local_assets(client):
    html = client.get("/ar/").content.decode()
    assert "/static/css/app" in html and "/static/vendor/htmx" in html
    assert "cdn" not in html.lower() and "googleapis" not in html


def test_templates_use_logical_spacing_only():
    # scan templates/**/*.html for regex r'\b(ml|mr|pl|pr|left|right)-\d'
    assert offending == []


def test_user_text_component_sets_dir_auto():
    out = render_to_string("components/user_text.html", {"text": "Payment بوابة الدفع"})
    assert 'dir="auto"' in out


def test_styleguide_hidden_in_production(client, settings):
    settings.DEBUG = False
    assert client.get("/ar/styleguide/").status_code == 404


def test_404_page_is_bilingual_and_branded(client, settings):
    settings.DEBUG = False
    r = client.get("/en/does-not-exist/")
    assert r.status_code == 404 and "Masar" in r.content.decode()
```
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3:** `npm install && npm run vendor && npm run build:css`; implement templates. App shell = top bar (logo, organization name placeholder from settings `MASAR_BRAND_NAME` default "Masar | مسار", language switch, user menu placeholder) + collapsible sidebar with the navigation items from design §9.2 (disabled links for future milestones) + content area + footer note. Styleguide shows colour tokens, typography (Arabic/English), buttons, badges for each criticality colour, KPI card, alert, mixed-language text.
- [ ] **Step 4:** PASS; visual check of `/ar/styleguide/` and `/en/styleguide/` by screenshot (Playwright, local) — RTL mirrored correctly, fonts loaded.
- [ ] **Step 5:** Commit `feat(ui): add design system, fonts, vendored assets and base app shell`.

### Task 6: Security headers (CSP)

**Files:** Modify `config/settings/base.py`, `prod.py`; Test `tests/core/test_security_headers.py`.

- [ ] **Step 1: Failing tests**
```python
def test_csp_header_restricts_to_self(client):
    csp = client.get("/ar/")["Content-Security-Policy"]
    assert (
        "default-src 'self'" in csp
        and "script-src 'self'" in csp
        and "unsafe-inline" not in csp.split("script-src")[1].split(";")[0]
    )


def test_frame_and_referrer_headers(client):
    r = client.get("/ar/")
    assert r["X-Frame-Options"] == "DENY" and r["Referrer-Policy"] == "same-origin"
```
- [ ] **Step 2:** Run → FAIL. **Step 3:** Configure `django-csp` 4 (`CONTENT_SECURITY_POLICY` dict: default/script/connect/img(+`data:`)/font/style `'self'`, `frame-ancestors 'none'`, `form-action 'self'`), `X_FRAME_OPTIONS="DENY"`, `SECURE_REFERRER_POLICY="same-origin"`. **Step 4:** PASS. **Step 5:** Commit `feat(security): add content security policy and security headers`.

### Task 7: Continuous integration

**Files:** Create `.github/workflows/ci.yml`.

- [ ] **Step 1:** Workflow on `push`/`pull_request` to `develop` and `main`: service `postgres:16`; steps `astral-sh/setup-uv`, `uv sync --frozen`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run python manage.py makemigrations --check --dry-run`, `uv run python manage.py compilemessages` + `git diff --exit-code locale/`, `uv run pytest --cov=masar --cov-fail-under=85`, `uv run pip-audit`.
- [ ] **Step 2:** Run the same commands locally → all pass.
- [ ] **Step 3:** Commit `ci: add GitHub Actions workflow for lint, migrations, i18n and tests`.

### Task 8: Deployment configuration and spike

**Files:** Create `docs/06-deployment/wasmer-supabase.md`; add `app.yaml` only if Wasmer GitHub auto-detection needs it (decided in Step 2).

- [ ] **Step 1:** Verify Supabase project `blyyesxuoevwztkarbfq` with the Supabase connector: `get_issues(type="all")` baseline recorded in the deployment doc.
- [ ] **Step 2:** Re-read the Wasmer Django starter and Wasmer docs for GitHub-connected Python apps: entrypoint, build command (`collectstatic`), post-deploy `migrate`, Python version, env/secrets. Write the deployment guide: Wasmer app (staging → `develop`), secrets list from `.env.example`, Supabase pooler connection string location (Project Settings → Database → Connection pooling, transaction mode, port 6543), production settings module `config.settings.prod`.
- [ ] **Step 3 (stakeholder action):** User connects the repo to Wasmer, sets secrets, deploys `develop`.
- [ ] **Step 4:** Verify: `https://<app>.wasmer.app/health/` → `{"database":"ok","supabase_auth":"ok"}`; `/ar/` renders RTL with fonts/CSS; Supabase `get_issues(type="security")` shows no "RLS disabled" findings; record results (pass/fail, fixes) in the deployment doc. If psycopg binary fails on Wasmer, switch to pure-Python `psycopg` (no `[binary]`) and redeploy.
- [ ] **Step 5:** Commit `docs(deploy): add Wasmer Edge and Supabase deployment guide and spike results`.

### Task 9: Documentation and pull request

**Files:** `README.md` (overview, features, architecture diagram, tech stack, quick start, project structure, docs index, license), `docs/README.md` (index of all phase docs), `docs/04-development/{local-setup,git-workflow,coding-standards}.md`, `docs/04-development/m0-review.md` (senior review of the milestone: what was built, test results, risks retired, follow-ups).

- [ ] **Step 1:** Write docs; local setup steps verified by running them in a clean venv.
- [ ] **Step 2:** Full check: `uv run ruff check . && uv run pytest --cov=masar` → green.
- [ ] **Step 3:** Commit `docs: add README, docs index, development guides and M0 review`; push `feature/project-skeleton`; open PR → `develop` (gh CLI or GitHub web) with summary and test evidence; merge after CI is green.

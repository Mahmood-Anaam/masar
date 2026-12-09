# M0 Review — Project Skeleton, Tooling and Deployment Spike

| Item | Value |
|---|---|
| Milestone | M0 |
| Branch | `feature/project-skeleton` → `develop` |
| Plan | [`plans/2026-12-09-m0-project-skeleton.md`](plans/2026-12-09-m0-project-skeleton.md) |
| Reviewer | Lead engineer (self-review of the whole branch; no independent reviewer was used) |
| Date | 2026-12-09 |

## What was delivered

| Area | Result |
|---|---|
| Tooling | uv project (`pyproject.toml`, `uv.lock`, exported `requirements.txt`), ruff, pytest + coverage, pre-commit, `.env.example` |
| Settings | `base/dev/test/prod` from environment variables; production fails fast without `DJANGO_SECRET_KEY`/`ALLOWED_HOSTS`; HTTPS, HSTS, secure cookies |
| Database | `build_database_config()` — Supabase transaction pooler detected (port 6543): no server-side cursors, no prepared statements, no persistent connections, SSL required |
| Accounts | Custom `accounts.User` (e-mail login, Supabase UID, preferred language, unusable local password) created before the first migration |
| Operations | `/health/` (database + Supabase Auth reachability, 503 without leaking details); RLS enabled automatically on every `public` table after each migration + `enable_rls` command |
| i18n | `/ar/` and `/en/` URLs, Arabic default, Accept-Language detection, language switcher, RTL/LTR, compiled translations tracked in git |
| UI | Design tokens (primary `#0E5E6F`, accent `#C8963E`, semantic and criticality colours), self-hosted Cairo/Inter fonts, HTMX/Alpine (CSP build)/Chart.js vendored, responsive app shell, components, styleguide, branded bilingual error pages |
| Security | Strict CSP (no inline script/style, `frame-ancestors 'none'`), `X-Frame-Options: DENY`, `Referrer-Policy: same-origin`, `nosniff` |
| CI | GitHub Actions: lint, format, system checks, migrations check, translations check, tests with coverage gate 85 %, `pip-audit` |
| Deployment | `config.wsgi:app` entrypoint, static files without `collectstatic`, deployment guide with Supabase values, environment variables and verification checklist |
| Docs | README, docs index, local setup, Git workflow, coding standards |

## Evidence

- Test suite: **50 passed**, coverage **96.8 %** (`uv run pytest --cov`).
- Lint/format clean; `manage.py check --deploy` (prod) clean except the documented,
  silenced HSTS-preload warning.
- Clean-clone verification: fresh clone → `uv sync` → `migrate` → tests pass; zero tables
  without RLS.
- Production configuration exercised locally through `config.wsgi:app`: health OK, pages
  200, static assets 200 without `collectstatic`, HTTP→HTTPS redirect, branded 404.
- Browser checks (Chrome headless + Playwright): Arabic RTL and English LTR styleguide
  render with the right fonts; mobile menu works under the CSP with no console errors.
- Supabase advisors baseline: no issues.

## Defects found and fixed during the milestone

| Defect | How found | Fix | Test |
|---|---|---|---|
| KPI ratio "9 / 12" displayed as "12 / 9" in Arabic | Screenshot review | `<bdi dir="ltr">` around KPI values | `test_kpi_value_is_isolated_from_page_direction` |
| Mobile sidebar did not open (JS-toggled class missing from compiled CSS) | Playwright under CSP | Tailwind scans `static/js` | `test_classes_used_by_javascript_are_compiled` |
| Arabic translations missing in a clean clone (`*.mo` ignored by `.gitignore`) | Clean-clone verification | Un-ignore compiled catalogs | `test_deployment_artifacts_are_not_git_ignored` |
| Production-settings test failed on machines with a local `.env` containing a secret key | Final review | Test isolates from `.env` | `test_prod_settings_require_secret_key` (with `.env` present) |

## Engineering decisions taken (rulings)

1. `AUTH_USER_MODEL` introduced together with the model (Task 3) rather than in Task 2.
2. HSTS preload warning silenced: impossible on a shared `*.wasmer.app` subdomain; enable on
   an organization-owned domain.
3. Production static files served through WhiteNoise finders (no manifest) so deployment does
   not depend on a build-time `collectstatic`; cost: 1-hour cache instead of long-term
   hashed caching — revisit after the first Wasmer deployment.
4. `WSGI_APPLICATION = "config.wsgi.app"` (Wasmer convention).
5. No `app.yaml` yet: rely on Wasmer's Django auto-detection; add one only if the spike needs it.

## Open items (carried forward)

| Item | Owner | When |
|---|---|---|
| Connect the repo to Wasmer (staging app → `develop`), set environment variables, deploy, run the verification checklist | Stakeholder + lead engineer | Right after this PR is merged |
| Confirm psycopg binary wheels work on Wasmer (fallback: pure-Python psycopg) | Lead engineer | First deployment |
| Re-enable manifest static storage if the Wasmer build runs `collectstatic` with production settings | Lead engineer | After first deployment |

## Deferred minor observations

- `/health/` calls Supabase Auth on every request; consider caching the result for ~30 s if
  the endpoint is polled frequently.
- WhiteNoise logs a warning in production because `STATIC_ROOT` does not exist (harmless with
  finders enabled).
- CI compares freshly compiled `.mo` files with the committed ones; a different gettext
  version could produce different bytes and fail the check.

## Verdict

M0 meets its plan. Ready to merge into `develop`, after which the live Wasmer deployment
completes the spike.

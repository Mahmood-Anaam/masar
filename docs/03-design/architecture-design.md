# Masar — Architecture & Design (SDLC Phase 3: Design)

| Item | Value |
|---|---|
| Status | Draft for stakeholder approval |
| Inputs | `01-planning/project-charter.md`, `02-analysis/requirements-specification.md`, `02-analysis/tdrp-rules-specification.md` |
| Last updated | 2026-12-09 |

---

## 1. Intent

Build a production, bilingual (Arabic/English) decision-support web system that applies the
TDRP rules to approved business impact assessments and shows explainable recovery priorities.
It is deployed once per organization and adapted to any organization through configuration
alone.

**Anti-goals** (would make the system a failure even if it "works"): a number with no
traceable explanation; a default value silently filling a missing assessment; a priority list
presented as a recovery schedule; organization-specific values in code; continuity data
visible to a user who is not authorized to see it.

## 2. Approaches considered (decided 2026-12-09)

### 2.1 Reuse across organizations
| Option | Trade-off | Decision |
|---|---|---|
| **A. One deployment per organization** (own Wasmer app + own Supabase project, same code) | Full isolation of sensitive continuity data; simple model. New organization = new deployment (documented runbook). | **Chosen** |
| B. Shared multi-tenant database | Onboarding inside the app, but tenant-isolation bugs could leak data; much more complexity. Suits a SaaS product. | Rejected |

### 2.2 Application architecture
| Option | Trade-off | Decision |
|---|---|---|
| **A. Django monolith, server-rendered templates + HTMX + Alpine.js + Tailwind CSS** | One deployable WSGI app (matches Wasmer starter); Django sessions/CSRF security; fewest moving parts. Less "app-like" than a heavy SPA, sufficient for dashboards and forms. | **Chosen** |
| B. Django REST API + separate Next.js SPA | Rich UI, ready for mobile; two deployments, harder auth, roughly double code. | Rejected (an API can be added later on top of A) |

## 3. Technology stack

| Concern | Choice | Reason |
|---|---|---|
| Language | Python 3.12 (3.13 compatible) | Wasmer's Python runtime is 3.13; local dev on 3.12+. Verified in deployment spike. |
| Framework | **Django 5.2 LTS** | Long-term support until April 2028 — right for a production system. |
| Database | PostgreSQL (Supabase project `masar`) | Required; Supavisor pooler in production. |
| DB driver | `psycopg[binary]` 3.x (fallback: pure-Python `psycopg` if binary wheels are unavailable on Wasmer) | Verified in spike (risk R3). |
| Auth | Supabase Auth (GoTrue REST) through a thin `httpx` adapter | No heavy SDK; tokens never reach the browser (see §8). |
| UI | Django templates, HTMX 2, Alpine.js 3, Tailwind CSS 3 (compiled at build time, committed output), Chart.js 4 | All vendored locally — no CDN (CSP, offline-safe, government networks). |
| Fonts | **Cairo** (Arabic and Latin) for UI and headings; **Inter** for English body text and tabular numbers | Self-hosted woff2. |
| i18n | Django gettext, `LocaleMiddleware`, `i18n_patterns` (`/ar/…`, `/en/…`) | Standard, testable. |
| Excel export | `openpyxl` | Pure Python (works on WASIX). |
| PDF | **`fpdf2`** (pure Python) with `arabic-reshaper` + pure-Python `python-bidi` 0.4.x, embedded Cairo/Inter TTF fonts; inline preview (`Content-Disposition: inline`) and download | HTML-to-PDF engines (WeasyPrint, wkhtmltopdf) need native libraries unavailable on Wasmer; fpdf2 stack is pure Python. Verified in the M0 spike; fallback = print stylesheet. |
| Charts | Chart.js 4 (vendored), data delivered as JSON by Django views | Interactive, RTL-aware legends, no external CDN. |
| Settings | `django-environ` | 12-factor configuration. |
| Static files | WhiteNoise | As in the Wasmer starter. |
| Security headers | `django-csp` | Content Security Policy. |
| Packaging | `uv` + `pyproject.toml` + `uv.lock` | Matches the Wasmer starter; reproducible. A generated `requirements.txt` is also kept. |
| Quality | `ruff` (lint+format), `pytest`, `pytest-django`, `factory-boy`, `coverage`, `pre-commit` | |
| CI | GitHub Actions: lint, tests with PostgreSQL service, coverage gate, migrations check, `makemessages` drift check | |

## 4. Architecture

### 4.1 Layers (clean architecture inside a Django monolith)

```
┌──────────────────────────────────────────────────────────────┐
│ Presentation   views (thin), forms, templates, HTMX partials │
├──────────────────────────────────────────────────────────────┤
│ Application    use-case services (one module per app):       │
│                validate → authorize → transaction → audit    │
├──────────────────────────────────────────────────────────────┤
│ Domain         masar/domain/tdrp — pure Python engine        │
│                (dataclasses in, dataclasses out, no Django)  │
├──────────────────────────────────────────────────────────────┤
│ Infrastructure Django ORM models/selectors, Supabase adapter,│
│                Excel exporter, audit writer                  │
└──────────────────────────────────────────────────────────────┘
```

Rules:
- Views never contain business logic; they call application services and render.
- Application services are the only place that writes data; each write is one transaction
  and writes an audit event.
- Read queries live in `selectors.py` (query optimization in one place).
- The TDRP engine imports nothing from Django; an adapter converts ORM data to engine inputs.
- External services sit behind interfaces (`AuthProvider`) with a fake implementation used
  in tests and local development.

### 4.2 Repository layout

```
masar/                         # repository root
├── manage.py
├── pyproject.toml / uv.lock / requirements.txt
├── app.yaml / wasmer.toml     # Wasmer Edge (finalized in deployment spike)
├── config/                    # Django project
│   ├── settings/{base,dev,test,prod}.py
│   ├── urls.py
│   └── wsgi.py                # exposes `application` and `app` (Wasmer entrypoint)
├── masar/
│   ├── domain/tdrp/           # pure engine: models.py, engine.py, validation.py,
│   │                          #   ranking.py, dependencies.py, explain.py, compare.py
│   ├── core/                  # base models, permissions, middleware, i18n utils, errors
│   ├── accounts/              # User, roles, Supabase auth adapter, auth views
│   ├── organization/          # profile (singleton), organizational units, setup wizard
│   ├── configuration/         # draft/published config versions + child tables
│   ├── services/              # business services catalogue
│   ├── assessments/           # assessments, cells, workflow
│   ├── dependencies/          # technical systems, service–system links
│   ├── prioritization/        # engine adapter, snapshots, results, comparison
│   ├── dashboard/
│   ├── reports/               # Excel + print views
│   └── audit/                 # append-only audit log
├── templates/  static/  locale/{ar,en}/
├── seed/                      # fictional organization dataset (JSON) + loader command
├── tests/                     # mirrors packages; tests/domain/ has golden scenarios
└── docs/
```

### 4.3 Request flow example — approving an assessment

1. `POST /ar/assessments/17/approve/` → `ApproveAssessmentView` (CSRF, login required).
2. View calls `assessments.services.approve(assessment_id, actor, comment)`.
3. Service checks permission (BCM, not the submitter), state (`SUBMITTED`), completeness.
4. In one transaction: mark approved, supersede previous, set next review date, write audit
   event, call `prioritization.services.recompute(trigger=ASSESSMENT_APPROVED)`.
5. `recompute` loads inputs via selectors → engine → stores snapshot + results.
6. View returns an HTMX partial/redirect with a success message.

## 5. Data model

All tables have `id` (bigint), `created_at`, `updated_at`; mutable business tables also have
`created_by`, `updated_by`. Bilingual configuration labels use `name_ar`, `name_en`
(fallback to the other when empty). User-entered free text is a single field.

```mermaid
erDiagram
    User ||--o{ UserRole : has
    OrganizationProfile ||--o{ OrgUnit : contains
    OrgUnit ||--o{ OrgUnit : parent
    ConfigVersion ||--o{ ImpactDimension : defines
    ConfigVersion ||--o{ ImpactLevel : defines
    ConfigVersion ||--o{ RiskMatrixCell : defines
    ConfigVersion ||--o{ AssessmentPeriod : defines
    ConfigVersion ||--o{ CriticalityClass : defines
    BusinessService }o--|| OrgUnit : in
    BusinessService }o--o| User : owner
    BusinessService ||--o{ Assessment : has
    Assessment ||--o{ AssessmentCell : contains
    BusinessService ||--o| RecoveryOverride : may_have
    TechnicalSystem ||--o{ ServiceSystemLink : supports
    BusinessService ||--o{ ServiceSystemLink : depends_on
    ResultSnapshot }o--|| ConfigVersion : uses
    ResultSnapshot ||--o{ ServiceResult : contains
    ResultSnapshot ||--o{ SystemResult : contains
    AuditEvent }o--o| User : actor
```

### 5.1 Accounts
- **User** (custom `AUTH_USER_MODEL`, defined from day one): `email` (unique, login),
  `full_name`, `supabase_uid` (UUID, unique, nullable until invite accepted),
  `preferred_language`, `org_unit` (FK, nullable), `is_active`, `last_login`.
  No password is stored in Django (`set_unusable_password`).
- **UserRole**: `user`, `role` (`ADMIN`, `BCM`, `OWNER`, `TECH`, `VIEWER`), unique together.
  Roles are code-defined constants; permission checks use a single policy module
  (`core/permissions.py`).

### 5.2 Organization
- **OrganizationProfile** (singleton row): `name_ar`, `name_en`, `logo` (static upload to
  Supabase Storage, optional), `default_language`, `time_zone`, `setup_completed`.
- **OrgUnit**: `code`, `name_ar`, `name_en`, `parent` (self FK), `is_active`.

### 5.3 Configuration (versioned)
- **ConfigVersion**: `number` (null while draft), `status` (`DRAFT`/`PUBLISHED`/`SUPERSEDED`),
  `published_at`, `published_by`, `change_note`, `global_threshold`, `review_cycle_months`.
  Exactly one `DRAFT` (at most) and one `PUBLISHED` at a time (partial unique indexes).
  Publishing: validate (TDRP-V) → set number → old published becomes `SUPERSEDED` →
  recompute. Starting a new draft deep-copies the published version.
- **ImpactDimension**: `config`, `code` (stable across versions), `name_ar/en`,
  `description_ar/en`, `order`, `threshold_override` (nullable), `is_active`.
- **ImpactLevel**: `config`, `ordinal`, `name_ar/en`, `color`.
- **RiskMatrixCell**: `config`, `dimension`, `level`, `description_ar/en`.
- **AssessmentPeriod**: `config`, `code`, `label_ar/en`, `duration_minutes`, `rto_minutes`.
- **CriticalityClass**: `config`, `code`, `order`, `name_ar/en`, `color`,
  `mtpd_upper_bound_minutes` (null for the final non-time-critical class).

Published versions are immutable (enforced in the service layer and by a DB trigger-free
`save()` guard plus tests).

### 5.4 Services and assessments
- **BusinessService**: `code` (unique), `name`, `description`, `org_unit`, `owner` (FK User),
  `beneficiaries`, `status` (`ACTIVE`/`ARCHIVED`), `current_assessment` (FK, nullable),
  `search_text` (normalized Arabic/English for search, maintained on save).
- **Assessment**: `service`, `config_version` (the one in force when created — for display),
  `status` (`DRAFT`/`SUBMITTED`/`RETURNED`/`APPROVED`/`SUPERSEDED`), `justification`,
  `submitted_by/at`, `reviewed_by/at`, `review_comment`, `next_review_date`,
  `copied_from` (FK nullable).
- **AssessmentCell**: `assessment`, `period_code`, `dimension_code`, `level_ordinal`, `note`.
  Unique (`assessment`, `period_code`, `dimension_code`). Codes, not FKs, so an approved
  assessment survives configuration versions (TDRP-02 decides completeness).
- **RecoveryOverride**: `service` (one-to-one), `rto_minutes`, `justification`,
  `approved_by`, `approved_at`.

### 5.5 Dependencies
- **TechnicalSystem**: `code`, `name`, `type`, `description`, `technical_owner` (FK User,
  nullable), `status`.
- **ServiceSystemLink**: `service`, `system`, `note`, `status` (`PENDING`/`CONFIRMED`),
  `confirmed_by/at`. Unique (`service`, `system`).

### 5.6 Prioritization
- **ResultSnapshot**: `config_version`, `trigger` (enum), `triggered_by`, `created_at`,
  `input_fingerprint` (SHA-256), `is_current` (one current, partial unique index).
- **ServiceResult**: `snapshot`, `service`, `status`, `criticality_code`, `mtpd_period_code`,
  `mtpd_minutes`, `computed_rto_minutes`, `effective_rto_minutes`, `rank`, `is_tied`,
  `warnings` (JSON list), `explanation` (JSON), `assessment` (FK).
- **SystemResult**: `snapshot`, `system`, `criticality_code`, `required_rto_minutes`,
  `determining_services` (JSON), `supported_count`, `explanation` (JSON).

Explanations are stored as language-neutral JSON (codes + values) and rendered in the
viewer's language, so a snapshot made in Arabic reads correctly in English.

If the fingerprint of a new computation equals the current snapshot's, no new snapshot is
created (avoids noise).

### 5.7 Audit
- **AuditEvent**: `actor` (nullable for system), `action` (enum), `object_type`, `object_id`,
  `object_repr`, `changes` (JSON before/after), `ip`, `user_agent`, `created_at`.
  No update/delete paths in code; admin has read-only access.

## 6. TDRP engine design (`masar/domain/tdrp`)

```python
# Inputs (frozen dataclasses)
EngineConfig(levels, dimensions, periods, classes, global_threshold)
ServiceInput(service_id, code, assessment_cells: dict[(period_code, dim_code), int] | None,
             override_rto: int | None, owner_present: bool, review_due: date | None)
LinkInput(service_id, system_id)

# Entry point (pure, deterministic)
evaluate(config, services, systems, links, today) -> EngineResult(
    service_results: list[ServiceOutcome], system_results: list[SystemOutcome])

validate_config(config) -> list[ValidationError]          # TDRP-V1..V7
compare(old: EngineResult, new: EngineResult, causes) -> Comparison   # TDRP-40
```

- Each rule is a small function named after its rule ID (`_tdrp_05_mtpd`), unit-tested with
  table-driven tests, plus golden scenario tests from the scenario catalogue.
- Property-based tests (Hypothesis) check invariants: determinism; raising a cell never
  lowers criticality; RTO < MTPD; shared system criticality ≥ each supported service.

## 7. Authorization matrix

| Capability | ADMIN | BCM | OWNER | TECH | VIEWER |
|---|---|---|---|---|---|
| Users & roles, organization profile | ✔ | | | | |
| Edit/preview/publish configuration | ✔ | view | view | view | view |
| Create/edit/archive services | | ✔ | | | |
| Create/submit assessment | | ✔ (any) | ✔ (owned) | | |
| Approve/return assessment | | ✔ (not own submission) | | | |
| Recovery override | | ✔ | | | |
| Technical systems CRUD | | ✔ | | ✔ | |
| Propose links | | ✔ | ✔ (owned) | ✔ | |
| Confirm links | | ✔ | | | |
| Dashboard, results, explanations, comparisons, reports | ✔ | ✔ | ✔ | ✔ | ✔ |
| Audit log | ✔ | ✔ | | | |

All checks pass through `core/permissions.py` (`can(user, action, obj=None)`), used by views,
templates (to hide controls) and services (to enforce). Django admin is restricted to
superusers for emergency support and is not part of normal use.

## 8. Authentication design (Supabase Auth)

Masar keeps the session server-side; Supabase tokens are used only server-to-server and are
never placed in the browser.

| Flow | Steps |
|---|---|
| Sign in | Django form → `POST {SUPABASE_URL}/auth/v1/token?grant_type=password` (anon key) → on success `GET /auth/v1/user` → match `supabase_uid` to an **active** local User → `django.contrib.auth.login()` (session cookie) → audit. Unknown or inactive user → generic error. |
| Invite | ADMIN creates user in Masar → server calls `POST /auth/v1/invite` (service-role key) with `redirect_to` → user clicks e-mail → `GET /auth/confirm?token_hash=…&type=invite` → server `POST /auth/v1/verify` → user sets password (`PUT /auth/v1/user` with the short-lived access token held only in the server session) → signed in. |
| Forgot password | Form → `POST /auth/v1/recover` (always shows the same message, no account enumeration) → e-mail → `/auth/confirm?token_hash=…&type=recovery` → verify → set new password → sign in. |
| Change password | Re-authenticate with current password → `PUT /auth/v1/user`. |
| Sign out | Django logout (+ best-effort Supabase logout). |
| Deactivation | Local `is_active=False` blocks sign-in and invalidates sessions (middleware); also bans the user in Supabase via admin API. |

Required Supabase settings (documented in the deployment guide): disable public sign-ups;
Site URL and redirect allow-list = Masar domain; e-mail templates for *Invite* and *Reset
password* use `{{ .SiteURL }}/auth/confirm?token_hash={{ .TokenHash }}&type=…`; custom
SMTP before go-live; password policy (min length 12, letters + digits).

Throttling: per e-mail and per IP counters in the database cache table (no Redis on Wasmer);
5 failures → 15-minute lock; audit events.

Local development and tests use `FakeAuthProvider` (in-memory) behind the same interface, so
the whole system runs without network access to Supabase.

## 9. User interface

### 9.1 Design system

| Token | Value | Use |
|---|---|---|
| Primary | `#0E5E6F` (deep teal) — scale 50–900 | Navigation, primary buttons, links. Teal conveys stability and trust, distinct from alert colours. |
| Accent | `#C8963E` (desert gold) | Highlights, active states, small accents only. |
| Neutral | Slate scale (`#0F172A` … `#F8FAFC`) | Text, borders, surfaces. |
| Background | `#F6F8F9` | App background; cards on `#FFFFFF`. |
| Success / Warning / Danger / Info | `#15803D` / `#B45309` / `#B42318` / `#1D4ED8` | Statuses and messages. |
| Criticality (default seed, configurable) | Critical `#B42318`, High `#E8590C`, Medium `#CA8A04`, Low `#15803D`, Non-time-critical `#64748B`, Unclassified `#94A3B8` (hatched) | Badges always include text label; never colour only. |

Typography: Cairo 400/600/700 (Arabic and headings), Inter 400/500/600 (English body),
tabular figures in tables; base size 15 px Arabic / 14 px English; line-height 1.6 Arabic.
Layout: logical CSS properties (`ms-`, `me-`, `ps-`…) so RTL/LTR comes from `dir` only.
User-entered text rendered with `dir="auto"`. Contrast ≥ 4.5:1 (WCAG AA).

### 9.2 Screens

| Area | Screens |
|---|---|
| Auth | Sign in, forgot password, set password (invite/reset), change password |
| Dashboard | KPI cards, priority table with filters, criticality chart, data-quality panel |
| Services | List, create/edit, detail (result + explanation, assessments, systems, history) |
| Assessments | Grid form (periods × dimensions, level picker showing risk-matrix text), approval queue, review page with diff to previous approved |
| Technical systems | List with inherited criticality, detail (supporting services, required RTO), link management, pending-links queue |
| Results | Snapshot history, comparison view |
| Risk matrix | Read-only matrix view for all roles |
| Settings (ADMIN) | Organization profile, units, configuration draft editor (tabs: dimensions, levels & matrix, periods & RTO, criticality classes, thresholds), validation, preview impact, publish |
| Users (ADMIN) | List, invite, edit roles, deactivate |
| Audit | Searchable log |
| Reports | View PDF inline, download PDF, export Excel, print views (fallback) |

Wireframe of the main screen (RTL):

```
┌───────────────────────────────────────────────────────────────┐
│ ‹شعار› مسار   الهيئة…               🔍     EN  | المستخدم ▾   │
├──────────┬────────────────────────────────────────────────────┤
│ لوحة     │ [خدمات مقيّمة 9/12] [حرجة 2] [عالية 3] [بانتظار  │
│ الخدمات  │  الاعتماد 2] [مراجعات متأخرة 1] [أنظمة غير مصنفة 1]│
│ التقييمات│ ┌ أولويات الاستعادة ────────── تصفية: الوحدة ▾ ┐ │
│ الأنظمة  │ │ # │ الخدمة │ الحرجية │ MTPD │ RTO │ الأنظمة   │ │
│ المصفوفة │ │ 1 │ التحقق من الهوية │ حرجة │ ٤س │ ٢س │ 3      │ │
│ النتائج  │ │ 2 │ الدفع الإلكتروني │ عالية│ ١ي │١٢س │ 4      │ │
│ التقارير │ └───────────────────────────────────────────────┘ │
│ الإعدادات│ ┌ جودة البيانات ┐ ┌ توزيع الحرجية (رسم) ┐         │
└──────────┴────────────────────────────────────────────────────┘
 ⓘ الترتيب أولوية نسبية لدعم القرار وليس جدولًا لتنفيذ الاستعادة
```

## 10. Security design

- Django security middleware; in production: `SECURE_SSL_REDIRECT`, HSTS (1 year,
  include subdomains), `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SameSite=Lax`,
  `X-Frame-Options: DENY`, CSP (`default-src 'self'`; no inline scripts — Alpine CSP build),
  `Referrer-Policy: same-origin`.
- `DEBUG=False`, `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` from environment.
- Database user with least privileges for runtime; migrations run with the owner role.
- Supabase Row Level Security enabled on all tables with no public policies, so the
  auto-generated Supabase REST API cannot read Masar data with the anon key; Django connects
  as a role that bypasses RLS.
- Object-level authorization on every query (owners see/edit only permitted objects).
- Uploaded files (logo, optional evidence) validated by type and size.
- Error pages bilingual with a reference ID; details in logs only.
- Dependency scanning (`pip-audit`) in CI.

## 11. Deployment design (Wasmer Edge + Supabase)

- **Environments:** local (Docker-free: local PostgreSQL + FakeAuthProvider), staging (Wasmer
  app + Supabase), production (Wasmer app + Supabase).
- **Continuous deployment:** the GitHub repository is connected to Wasmer Edge; pushes to `main` deploy production. A second Wasmer app connected to `develop` is recommended as staging.
- **Entrypoint:** `config.wsgi:app` (also exports `application`).
- **Build:** `collectstatic` during build; Tailwind CSS compiled in development and
  committed (no Node at deploy time); translations `.mo` compiled and committed.
- **Post-deploy job:** `python manage.py migrate --noinput` (Wasmer deployment-hook job).
- **Database:** `DATABASE_URL` → Supabase Supavisor pooler; `DISABLE_SERVER_SIDE_CURSORS=True`,
  `prepare_threshold=None` for transaction mode; `CONN_MAX_AGE=0` with pooler.
- **Secrets (Wasmer Secrets):** `DJANGO_SECRET_KEY`, `DATABASE_URL`, `SUPABASE_URL`,
  `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`.
- **Spike first:** before feature work, deploy the skeleton (settings, healthcheck page,
  one model, migrations, static files, Supabase sign-in) to staging to retire risks R1–R3.
- **New organization runbook:** create Supabase project → configure Auth → create Wasmer app
  → set secrets → deploy → `createadmin` command → setup wizard.

## 12. Testing strategy

| Level | Tooling | Scope |
|---|---|---|
| Domain unit | pytest, Hypothesis | Every TDRP rule, validation, ranking, ties, dependencies, comparison — 100 % coverage. |
| Golden scenarios | pytest + seed JSON | Scenario catalogue with independently pre-computed expected results (`docs/05-testing/scenario-catalogue.md`). |
| Application | pytest-django, factory-boy | Services: permissions, workflow transitions, transactions, audit events, recompute triggers. |
| Views | Django test client | Auth required, role matrix (allowed/forbidden per role), HTMX partials, i18n in both languages. |
| Auth integration | `respx` mocked Supabase HTTP | All auth flows incl. errors and throttling. |
| End-to-end smoke | Playwright (optional, CI nightly) | Sign in → assess → approve → dashboard, Arabic and English. |
| Deployment smoke | Checklist + script | Health, sign-in, static assets, migrations, RTL rendering on staging. |

## 13. Delivery plan (milestones, each a set of `feature/*` PRs into `develop`)

| M | Content |
|---|---|
| M0 | Project skeleton, tooling, CI, settings, i18n/RTL base layout, design system, **Wasmer + Supabase spike** (incl. psycopg and Arabic PDF generation on Wasmer) |
| M1 | TDRP domain engine + golden tests (no UI) |
| M2 | Accounts: custom user, roles, Supabase auth flows, user management, audit base |
| M3 | Organization profile, units, configuration draft/validate/publish, risk matrix |
| M4 | Services catalogue, assessments + workflow, approval queue |
| M5 | Prioritization adapter, snapshots, dashboard with charts, explanations |
| M6 | Technical systems, links, confirmation, system results |
| M7 | Overrides, snapshot comparison, configuration preview |
| M8 | Reports (PDF view/download, Excel, print), audit log UI, data-quality panel, search normalization |
| M9 | Seed dataset + scenario catalogue, hardening, performance test, security review |
| M10 | Documentation (user guide AR/EN, admin guide, deployment runbook), production deployment, `develop → main` PR |

## 14. Decisions left to the builder

- Exact HTMX interaction details per screen, component naming, and template structure.
- Internal naming of modules within the layout above.
- Choice of Hypothesis strategies and fixture organization.

## 15. Engineering calls (made by the lead engineer, open to stakeholder change)

1. Roles: five roles as listed; multi-role users.
2. Mixed-language user data as single free-text fields with automatic direction; only
   configuration labels are bilingual pairs.
3. Criticality from MTPD bands; highest-dimension rule per period; dense ranking with
   visible ties; sort by class → RTO → MTPD.
4. Snapshots on every recompute; configuration preview before publish.
5. PDF generated server-side with a pure-Python stack (fpdf2) so it runs on Wasmer; print stylesheet kept as fallback.
6. Django 5.2 LTS rather than 6.0, for long-term support.
7. Colours and fonts as in §9.1.
8. Documentation in English (technical); end-user guide in Arabic and English.

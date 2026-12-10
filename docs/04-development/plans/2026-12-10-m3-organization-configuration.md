# M3 — Organization Profile, Units, Versioned TDRP Configuration and Risk Matrix — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An administrator can set up a fresh installation for any organization without code changes: organization profile (bilingual name, logo, default language, time zone), a hierarchy of organizational units, users assigned to units, and a TDRP configuration edited as a draft, validated (TDRP-V1..V7), and published as immutable numbered versions. Every role can read the published configuration and the risk matrix.

**Architecture:** Two new Django apps. `masar.organization` holds the profile singleton and units. `masar.configuration` holds `ConfigVersion` and its child tables; an adapter turns a version into the engine's `EngineConfig` so validation reuses `masar.domain.tdrp.validate_config`, plus the app-level rules the engine does not see (V7 risk-matrix text, bilingual labels). Application services (`services.py`) own authorization, transactions and audit records; views stay thin. Configurable colours reach the page through a generated stylesheet, never inline styles (strict CSP).

**Tech Stack:** Django 5.2 model formsets, HTMX for small interactions, `tzdata` (pure-Python time-zone data, so the zone list works on WASIX).

**Spec:** `docs/02-analysis/requirements-specification.md` ORG-01..03, CFG-01..09, CFG-11, CFG-12, USR-01 (unit), AUD-01, I18N-03/04; `docs/02-analysis/tdrp-rules-specification.md` §2 (TDRP-V1..V7); `docs/03-design/architecture-design.md` §5.2, §5.3, §7, §9.2.

**Branches:** `feature/organization` (M3a) and `feature/configuration` (M3b), each a PR into `develop`; then a release PR `develop → main`.

## Global Constraints

- Nothing organization-specific in code: names, units, dimensions, levels, periods, classes and colours come only from the database. A fresh installation has an empty profile and no configuration (ORG-03).
- Bilingual labels are `*_ar` / `*_en` pairs; display uses the current language and falls back to the other when empty (I18N-03). Every configuration item needs a label in at least one language.
- Durations are stored as integer minutes. They are entered as a number plus a unit (minutes, hours, days, weeks; 1 month = 30 days is offered as a unit too) and shown per language with Western digits (I18N-04).
- Colours are `#RRGGBB` only (validated), delivered through `/theme/config.css`; no inline `style` attributes (CSP `style-src 'self'`).
- A published or superseded `ConfigVersion` and its children can never change: service-layer checks plus a model `save()`/`delete()` guard raise `PublishedConfigImmutableError`.
- At most one `DRAFT` and at most one `PUBLISHED` version (partial unique constraints).
- Publishing requires zero validation issues and a change note; it numbers the version (`max + 1`), supersedes the previous published version and records `published_by/at`, all in one transaction.
- Every state change writes one `AuditEvent` in the same transaction (AUD-01).
- Permissions through `can()`: `MANAGE_ORGANIZATION` and `MANAGE_CONFIGURATION` are ADMIN-only; `VIEW_CONFIGURATION` (configuration overview, versions, risk matrix) is every role.
- All UI strings translated (ar/en); RTL/LTR correct; user text with `dir="auto"`.

## Engineering calls (open to stakeholder change)

1. **Logo stored in the database** (≤ 512 KB, PNG/JPEG/WebP recognised by file signature; SVG refused because it can carry script), served by `/org/logo` with an ETag. Wasmer's file system does not persist uploads, and one small image per deployment does not justify a Storage integration. Replaces the design's "Supabase Storage" note (design §5.2).
2. **Setup completion is computed, not stored**: the checklist (profile named, ≥ 1 unit, a published configuration, ≥ 1 other active user) is evaluated on the home page for administrators. No `setup_completed` flag that can drift.
3. **One draft at a time**, started from the published version (deep copy), from the starter example (CFG-12), or empty. Discarding a draft deletes it (it was never in force).
4. **Configuration editor as separate pages per section** (general, dimensions, levels, periods & RTO, criticality classes, risk matrix) using model formsets, with a validation page that links each issue to its section. Simpler and more accessible than one large tabbed form.
5. **Inactive dimensions** stay in the version (so codes remain stable) but are excluded from the engine configuration and from V7.
6. **Removing a level or dimension from a draft** deletes its risk-matrix cells in the draft.
7. **Recomputation on publish** (PRI-02) and the **impact preview** (CFG-10) belong to M5 and M7; M3 leaves a `configuration_published` signal for M5 to connect.
8. **Units**: `code` unique, parent chain may not form a cycle; a unit with children or users cannot be deleted, only deactivated; inactive units are not offered for new assignments.

## Review Focus

1. Publishing a draft that became invalid since the validation page was shown (another tab edited it) → publish re-validates inside the transaction and refuses with the issues (Task B6 test `test_publish_revalidates`).
2. Two administrators publishing at once / starting two drafts → the partial unique constraints and `select_for_update` leave exactly one published version and one draft (Task B2 tests `test_only_one_draft`, Task B6 `test_publish_supersedes_previous`).
3. Editing a published version by URL tampering (POST to a section of version N) → 404/403, nothing saved (Task B4 test `test_cannot_edit_published_version`).
4. A non-admin role posting to settings URLs → 403, and the configuration overview / risk matrix still readable (Task A3, B4, B7 permission tests).
5. Logo upload that is not an image (renamed `.exe`, SVG with script, oversized) → rejected with a message (Task A2 tests).

---

## Part A — Organization (`feature/organization`)

### Task A1: Models

**Files:** `masar/organization/{__init__,apps,models,admin}.py`, migration, `tests/organization/test_models.py`; `config/settings/base.py` (INSTALLED_APPS).

**Produces:**
- `OrganizationProfile` singleton: `name_ar`, `name_en`, `logo` (BinaryField, null), `logo_content_type`, `logo_updated_at`, `default_language` (choices = `LANGUAGES`, default `ar`), `time_zone` (default `settings.TIME_ZONE`), timestamps, `updated_by`. `OrganizationProfile.get()` returns the single row, creating it empty.
- `OrgUnit`: `code` (unique, slug-like, ≤ 30), `name_ar`, `name_en`, `parent` (self FK, PROTECT, null), `is_active`, timestamps, `created_by`, `updated_by`; `ancestors()`, `depth`.
- `masar.core.labels.bilingual(obj, field)` → current-language value with fallback (used by both apps and a `{% label obj "name" %}` template tag in `masar/core/templatetags/masar_tags.py`).
- `User.org_unit` FK (SET_NULL, null) — migration in accounts.

**Tests:** singleton `get()` idempotent; `bilingual()` fallback both directions; unit `__str__` uses label; user unit nullable.

### Task A2: Services

**Files:** `masar/organization/services.py`, `tests/organization/test_services.py`; `masar/audit/models.py` (actions), `masar/core/permissions.py` (`MANAGE_ORGANIZATION`).

**Produces:** `update_profile(actor, data, logo_file=None, remove_logo=False)`; `create_unit(actor, data)`, `update_unit(actor, unit, data)`, `delete_unit(actor, unit)`; `OrganizationError(code)` with codes `cycle`, `in_use`, `logo_type`, `logo_size`, `duplicate_code`. Audit actions `ORG_PROFILE_UPDATED`, `ORG_UNIT_CREATED`, `ORG_UNIT_UPDATED`, `ORG_UNIT_DELETED` with before/after changes.

**Tests:** logo PNG/JPEG/WebP accepted by signature; SVG, text and > 512 KB rejected; cycle refused (self, grandchild); delete refused with children or users; each change audited.

### Task A3: Views, templates, navigation

**Files:** `masar/organization/{forms,views,urls}.py`, `templates/organization/*.html`, `layouts/app_shell.html`, `masar/core/context_processors.py`, `tests/organization/test_views.py`.

**Produces:** `/<lang>/settings/organization/` (profile form), `/<lang>/settings/units/` (indented tree, create/edit/delete), `/org/logo` (public within login wall, ETag, `Cache-Control: private, max-age=3600`), settings entry in the sidebar for ADMIN; header shows the organization name (fallback brand) and logo; `TimezoneMiddleware` activates the profile's time zone; new sessions without a language preference fall back to the profile's default language.

**Tests:** ADMIN can view/save; other roles 403; logo served with correct type and 404 when absent; header shows name in both languages; time zone activated.

### Task A4: Users get a unit; setup checklist

**Files:** `masar/accounts/{forms,services,user_views}.py`, `templates/accounts/users/*`, `templates/core/home.html`, `masar/organization/setup.py`, tests.

**Produces:** `org_unit` in invite and edit forms (active units only, optional) and shown in the user list with a unit filter; `setup_status() -> list[SetupStep]` (`profile`, `units`, `configuration`, `users`), shown on the home page for ADMIN until complete.

**Tests:** invite with unit stores it and audits it; inactive unit not offered; checklist steps flip as data appears; non-admins never see the checklist.

## Part B — Configuration (`feature/configuration`)

### Task B1: Models and immutability

**Files:** `masar/configuration/{__init__,apps,models,admin}.py`, migration, `tests/configuration/test_models.py`.

**Produces:** `ConfigVersion` (`number`, `status` DRAFT/PUBLISHED/SUPERSEDED, `global_threshold`, `review_cycle_months` (default 12), `change_note`, `source` (EMPTY/STARTER/COPY), `based_on` FK, `published_at`, `published_by`, `created_by`, timestamps; partial unique constraints on DRAFT and PUBLISHED; unique `number`); `ImpactDimension` (`code`, `name_ar/en`, `description_ar/en`, `order`, `threshold_override`, `is_active`); `ImpactLevel` (`ordinal`, `name_ar/en`, `color`); `RiskMatrixCell` (`dimension`, `level`, `description_ar/en`); `AssessmentPeriod` (`code`, `label_ar/en`, `duration_minutes`, `rto_minutes`); `CriticalityClass` (`code`, `order`, `name_ar/en`, `color`, `mtpd_upper_bound_minutes` null). Codes unique per version. `PublishedConfigImmutableError` on save/delete of anything belonging to a non-draft version.

**Tests:** constraints (second draft, second published, duplicate code per version); child save/delete on published raises; colour validator.

### Task B2: Draft lifecycle

**Files:** `masar/configuration/services.py`, `masar/configuration/starter.py` + `starter_config.json`, `tests/configuration/test_draft.py`.

**Produces:** `start_draft(actor, source)` (`copy` of published, `starter`, `empty`; refuses when a draft exists), `discard_draft(actor)`, `current_draft()`, `published_version()`. Starter (CFG-12): 7 dimensions, 5 levels, 5 periods (4 h, 1 d, 3 d, 1 w, 1 m) with RTOs (2 h, 12 h, 2 d, 4 d, 14 d), 5 classes (Critical ≤ 4 h, High ≤ 1 d, Medium ≤ 3 d, Low ≤ 1 m, Non-time-critical), threshold 4, review cycle 12, full bilingual risk matrix — labelled in the UI as an example to review. Audit `CONFIG_DRAFT_STARTED`, `CONFIG_DRAFT_DISCARDED`.

**Tests:** copy is deep and independent; starter passes validation with zero issues; `test_only_one_draft`; discard deletes children.

### Task B3: Engine adapter and validation (V1–V7 + labels)

**Files:** `masar/configuration/validation.py`, `tests/configuration/test_validation.py`.

**Produces:** `to_engine_config(version) -> EngineConfig` (active dimensions only; level count from levels); `validate(version) -> list[Issue]` where `Issue(rule, section, message, subject)` combines engine issues (V1–V6), V7 (active dimension × level needs text in ar or en) and `CFG-LBL` (every item has a label in at least one language), plus a V2-style check that level ordinals are contiguous `1..N`. Messages translated; each issue maps to an editor section.

**Tests:** each rule produces an issue in the right section; starter valid; inactive dimension ignored by V7.

### Task B4: Editor pages

**Files:** `masar/configuration/{forms,views,urls}.py`, `masar/core/durations.py` (parse/format), `templates/configuration/*.html`, `tests/configuration/test_editor.py`, `tests/core/test_durations.py`.

**Produces:** `/<lang>/settings/configuration/` overview (published summary, draft status and actions, version history) readable by all roles; draft sections `general`, `dimensions`, `levels`, `periods`, `classes`, `matrix` (ADMIN, draft only); `DurationInput` (number + unit); matrix as a grid of active dimensions × levels with ar/en text areas; every save audited as `CONFIG_DRAFT_UPDATED` with the section name.

**Tests:** formset add/edit/delete rows per section; duration round trip and per-language formatting; `test_cannot_edit_published_version`; non-admin 403 on sections, 200 on overview.

### Task B5: Configurable colours stylesheet

**Files:** `masar/configuration/views.py` (`theme_css`), `templates/components/swatch.html`, test.

**Produces:** `/theme/config.css` with `.cfg-level-<pk>` and `.cfg-class-<pk>` rules for the draft and published versions, cached by an ETag of the colours.

**Tests:** contains rules for each colour; invalid colours can never reach it (validator); ETag 304.

### Task B6: Validate and publish

**Files:** services/views/templates as above, `tests/configuration/test_publish.py`.

**Produces:** validation page (issues grouped by section with links); `publish(actor, change_note)` → re-validates under `select_for_update`, numbers the version, supersedes the previous published version, audit `CONFIG_PUBLISHED`, sends `configuration_published`. Version detail page `/<lang>/settings/configuration/versions/<number>/` (read-only, all roles).

**Tests:** `test_publish_revalidates`; `test_publish_supersedes_previous`; change note required; numbering 1, 2, 3; published children immutable afterwards.

### Task B7: Risk matrix view

**Files:** `masar/configuration/views.py`, `templates/configuration/risk_matrix.html`, sidebar entry, test.

**Produces:** `/<lang>/risk-matrix/` for all roles: published dimensions × levels with descriptions in the current language (fallback), level colours with text labels, empty state when nothing is published.

**Tests:** every role 200; content follows language; empty state.

## Part C — Close-out

- Arabic translations for all new strings; `.mo` compiled.
- `docs/04-development/m3-review.md` (what was built, deviations, risks); `docs/README.md` milestone status; README features.
- Whole-branch review, release PR `develop → main`, verify the deployment (`/health/`, settings pages, risk matrix).

# Masar — Project Charter (SDLC Phase 1: Planning)

| Item | Value |
|---|---|
| Document status | Approved (architecture decisions recorded in `03-design`) |
| Phase | Planning |
| Branch | `develop` |
| Source of requirements | IS595 report: *A Decision Support System for Business Continuity and Critical Service Recovery Prioritization* (approved) |
| Last updated | 2026-12-09 |

## 1. Purpose

Masar is a production web-based Decision Support System (DSS) that implements the
**Time-Dependent Recovery Prioritization (TDRP)** methodology. It converts approved,
time-dependent Business Impact Analysis (BIA) assessments of business services into:

- service **criticality**,
- **MTPD** (Maximum Tolerable Period of Disruption),
- **RTO** (Recovery Time Objective),
- a **relative recovery priority** across services, and
- the **inherited criticality of supporting technical systems** (dependencies),

with every result traceable to the assessments and configuration that produced it.

Masar supports human decisions; it does **not** simulate incidents, generate recovery
procedures, build operational recovery schedules, or make decisions.

## 2. Confirmed stakeholder decisions

| # | Decision | Implication |
|---|---|---|
| D1 | Masar is a **final production system** for a real organization. | Production-grade security, auditability, backups, error handling, documentation. |
| D2 | Deployed for **one organization initially**, but must be **reusable by any organization**. | No organization-specific value is hard-coded. All criteria, periods, thresholds, mappings, branding and labels are configuration managed in the system. |
| D3 | **Bilingual UI (Arabic / English)**, Arabic RTL and English LTR. User-entered data may be Arabic, English, or mixed. | Full Django i18n for the interface; user data stored as single Unicode free-text fields rendered with automatic text direction (`dir="auto"`); Arabic-aware fonts (Cairo) and search. |
| D4 | Development and testing use **fictional data for a fictional organization**, covering **all scenarios**. | A seed dataset and a scenario catalogue (see §6) are deliverables. |
| D5 | Authentication through **Supabase Auth**, including forgot/reset password. | Django integrates with Supabase Auth (GoTrue); roles and permissions stay in Masar. |
| D6 | Git workflow: `feature/*` branches from `develop`, merged by Pull Request; final PR `develop → main`; Conventional Commits. | See `docs/04-development/git-workflow.md` (to be written). |
| D7 | The engineering lead (Claude, acting as senior engineer) reviews every phase. | Each phase ends with a written review record in `docs/`. |
| D8 | Stack: **Django + PostgreSQL (Supabase project `masar`)**, deployed on **Wasmer Edge**. | Constraints in §5. |

## 3. Scope

### In scope
1. Organization profile and system configuration (impact dimensions, impact levels with
   descriptions, risk matrix, assessment periods, unacceptability threshold, MTPD→criticality
   bands, MTPD→RTO mapping, tie-breaking order).
2. Business services catalogue (owner, organizational unit, description).
3. Time-dependent impact assessments per service × period × dimension, with justification.
4. Approval workflow: Draft → Submitted → Approved / Returned (with comments).
5. TDRP engine: criticality, MTPD, RTO, priority, dependency criticality, explicit
   statuses for incomplete / never-reaches-threshold / overridden cases.
6. Explanation ("why") for every result, and result snapshots tied to the configuration
   version in force.
7. Technical systems (dependencies) and service↔system links; shared-system rule.
8. Operational dashboard (KPI cards, priority table, filters), technical systems view.
9. Configuration change impact ("what changed and why" between snapshots).
10. Role-based access control and a full audit log.
11. Dashboard charts and Excel export of registers (no PDF — stakeholder decision 2026-12-09).
12. Bilingual UI, Supabase Auth (sign-in, invitation, forgot/reset password).
13. Documentation: technical, user guide, deployment, development history.

### Out of scope (from IS595 §1.4, §3.6)
- Incident simulation, recovery procedure recommendation, operational scheduling,
  automatic decision making.
- Automatic data collection / integration with other systems (may be added later).
- Full BCMS functionality (plans, exercises, crisis management).
- Claiming conformity with ISO 22301 or national guidance.

## 4. Roles (engineering call — based on IS595 Tables 3.1 and 3.2)

| Role | Main permissions |
|---|---|
| System Administrator | Users and roles, organization profile, all configuration. |
| Continuity Manager | Services catalogue, approve/return assessments, confirm dependencies, view all results and reports. |
| Service Owner | Create and submit assessments for owned services, maintain their dependencies. |
| Technical Team | Maintain technical systems and their links (confirmed by Continuity Manager). |
| Decision Maker / Management | Read-only: dashboard, priorities, explanations, reports. |

A user may hold more than one role.

## 5. Technical constraints and risks

| # | Risk / constraint | Mitigation |
|---|---|---|
| R1 | Wasmer Edge runs the app as a WSGI module; no background workers or cron; ephemeral filesystem. | All TDRP computation is synchronous and fast; no Celery; static files via WhiteNoise; uploaded files (if any) in Supabase Storage. |
| R2 | Supabase direct DB host is IPv6-only; transaction pooler does not support server-side cursors / prepared statements. | Use Supavisor pooler; `DISABLE_SERVER_SIDE_CURSORS=True`; disable psycopg prepared statements; document both connection modes. |
| R3 | Compatibility of native Python packages (e.g. psycopg) with Wasmer's WASIX runtime. | Verify early with a deployment spike of the skeleton before feature work. |
| R4 | Supabase's built-in email sender is heavily rate-limited and not for production. | Configure custom SMTP in Supabase before go-live (needs an organization mail account). |
| R5 | Supabase `service_role` key and DB password are high-value secrets. | Stored only in `.env` (git-ignored) and Wasmer Secrets; never committed or pasted in chat. |
| R6 | Development workspace may not reach Supabase over the network. | Develop and test against local PostgreSQL; Supabase integration tested through mocks plus a staging deployment. |
| R7 | Continuity assessments are sensitive organizational data. | RBAC on every view, audit log, HTTPS-only, secure cookies, CSP, least-privilege DB role. |
| R8 | MTPD is estimated from discrete periods (IS595 §3.6.3). | Shown as "within period X" with the period label; documented limitation. |

## 6. Test data and scenario catalogue (deliverable)

A fictional organization ("Al-Waha Digital Services Authority" / هيئة الواحة للخدمات الرقمية)
with services and systems chosen so that every TDRP rule path is exercised:

- impact exactly at the threshold; impact that never reaches the threshold;
- incomplete assessment (missing cell) → no result, explicit status;
- equal priority (true tie remains visible);
- shared technical system → highest criticality of supported services;
- technical system with no linked service → "unclassified";
- returned (rejected) assessment and re-submission;
- configuration change → snapshot comparison;
- Arabic-only, English-only, and mixed-language service names and justifications.

## 7. SDLC approach

Each feature cycles through Planning → Analysis → Design → Development → Testing →
Deployment. Documentation for each phase lives under `docs/0N-<phase>/`.

## 8. Open decisions

- ~~Architecture approach~~ — decided 2026-12-09: Django monolith + HTMX (see `03-design`).
- ~~Tenancy model~~ — decided 2026-12-09: one deployment per organization.

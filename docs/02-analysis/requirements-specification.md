# Masar — Requirements Specification (SDLC Phase 2: Analysis)

| Item | Value |
|---|---|
| Status | Draft for review |
| Inputs | IS595 report, `docs/01-planning/project-charter.md` |
| Companion | `tdrp-rules-specification.md` (business rules of the engine) |
| Last updated | 2026-12-09 |

Requirement keywords: **MUST** (mandatory for release 1.0), **SHOULD** (planned for 1.0,
may slip with stakeholder agreement), **MAY** (later release).

---

## 1. Actors

| Actor | Description |
|---|---|
| System Administrator (ADMIN) | Manages users, roles, organization profile and TDRP configuration. |
| Continuity Manager (BCM) | Owns the continuity programme: services catalogue, approvals, overrides, reports. |
| Service Owner (OWNER) | Accountable for one or more business services; prepares their assessments. |
| Technical Team (TECH) | Maintains technical systems and their links to services. |
| Decision Maker (VIEWER) | Read-only consumer of priorities, explanations and reports. |
| Supabase Auth (external) | Identity provider: credentials, invitations, password recovery e-mails. |

A user MAY hold several roles; permissions are the union of the roles.

## 2. Functional requirements

### 2.1 Authentication and accounts (AUTH)

| ID | Requirement | Priority |
|---|---|---|
| AUTH-01 | Users sign in with e-mail and password verified by Supabase Auth. | MUST |
| AUTH-02 | "Forgot password" sends a recovery e-mail through Supabase; the link opens a Masar page where the user sets a new password. | MUST |
| AUTH-03 | Users are created only by invitation from an ADMIN (no public sign-up). The invitation e-mail lets the user set a password and activate the account. | MUST |
| AUTH-04 | Signed-in users can change their password and their preferred interface language. | MUST |
| AUTH-05 | ADMIN can deactivate a user; a deactivated user cannot sign in or use an existing session. | MUST |
| AUTH-06 | Repeated failed sign-ins from the same e-mail/IP are throttled. | MUST |
| AUTH-07 | Sessions expire after a configurable idle period (default 30 minutes). | MUST |
| AUTH-08 | Multi-factor authentication through Supabase. | MAY |

### 2.2 Users and roles (USR)

| ID | Requirement | Priority |
|---|---|---|
| USR-01 | ADMIN invites users, assigns one or more roles, and assigns organizational unit. | MUST |
| USR-02 | ADMIN lists, filters, edits roles of, deactivates and re-activates users. | MUST |
| USR-03 | The system prevents removing the last active ADMIN. | MUST |

### 2.3 Organization profile (ORG)

| ID | Requirement | Priority |
|---|---|---|
| ORG-01 | ADMIN maintains the organization name (Arabic and English), logo, default language, time zone. | MUST |
| ORG-02 | ADMIN maintains organizational units (hierarchical: a unit MAY have a parent). | MUST |
| ORG-03 | No organization-specific value is hard-coded; a fresh installation starts with an empty profile and a guided setup. | MUST |

### 2.4 TDRP configuration (CFG)

| ID | Requirement | Priority |
|---|---|---|
| CFG-01 | ADMIN defines impact dimensions (e.g. service delivery, financial, legal/regulatory, reputation, health & safety, beneficiaries, contractual), each with bilingual name/description, display order and active flag. | MUST |
| CFG-02 | ADMIN defines an ordered impact level scale (default 5 levels: very low → very high) with bilingual names and display colours. | MUST |
| CFG-03 | ADMIN writes, for every dimension × level, the description that defines that level (the **risk matrix**). | MUST |
| CFG-04 | ADMIN defines ordered assessment periods, each with a duration (e.g. 4 h, 1 d, 3 d, 1 w, 1 m) and bilingual label. | MUST |
| CFG-05 | ADMIN defines the unacceptability threshold: a level at or above which impact is unacceptable; a dimension MAY override the global threshold. | MUST |
| CFG-06 | ADMIN defines criticality classes, ordered, each with bilingual name, colour and an MTPD upper bound; plus the class used when the threshold is never reached. | MUST |
| CFG-07 | ADMIN defines the MTPD→RTO mapping: one RTO duration per assessment period. | MUST |
| CFG-08 | ADMIN defines the review cycle (default 12 months) after which an approved assessment is due for review. | MUST |
| CFG-09 | Configuration is edited as a **draft** and becomes effective only when **published**; each publication creates an immutable, numbered configuration version with publisher, timestamp and change note. | MUST |
| CFG-10 | Before publishing, ADMIN can **preview** the effect of the draft on current results (priority changes, criticality changes, newly incomplete assessments) without changing anything. | MUST |
| CFG-11 | The system validates the draft before publication (see TDRP-V rules). | MUST |
| CFG-12 | A fresh installation offers an optional starter configuration modelled on the illustrative examples in national guidance, clearly labelled as an example to be reviewed. | SHOULD |

### 2.5 Business services (SVC)

| ID | Requirement | Priority |
|---|---|---|
| SVC-01 | BCM creates, edits and archives business services: code, name, description, organizational unit, owner (a user with OWNER role), beneficiaries, status. | MUST |
| SVC-02 | Archived services are excluded from prioritization but kept for history. | MUST |
| SVC-03 | Service list supports search (Arabic and English, mixed), filters (unit, owner, criticality, assessment status) and sorting. | MUST |
| SVC-04 | Service detail shows current result, explanation, assessment history, linked technical systems and audit trail. | MUST |

### 2.6 Impact assessments (ASM)

| ID | Requirement | Priority |
|---|---|---|
| ASM-01 | The OWNER of a service (or BCM) creates an assessment as a grid **periods × active dimensions**, choosing an impact level per cell; each cell shows the risk-matrix description of the chosen level. | MUST |
| ASM-02 | Each assessment records an overall justification/evidence note; each cell MAY carry a note. | MUST |
| ASM-03 | Drafts can be saved incomplete; **submission requires every cell to be filled**. | MUST |
| ASM-04 | Workflow: Draft → Submitted → Approved, or Submitted → Returned (with mandatory comment) → Draft → Submitted. | MUST |
| ASM-05 | Only BCM approves or returns. A user cannot approve an assessment they submitted (segregation of duties). | MUST |
| ASM-06 | Approving an assessment makes it the service's **current** assessment and supersedes the previous approved one (kept in history). | MUST |
| ASM-07 | Approved, superseded and submitted assessments are read-only. A change requires a new assessment (which MAY be started as a copy of the current one). | MUST |
| ASM-08 | Each approved assessment has a next-review date (approval date + review cycle); overdue assessments are flagged on the dashboard. | MUST |
| ASM-09 | An approval queue lists submitted assessments for BCM. | MUST |
| ASM-10 | Optional evidence file attachments (stored in Supabase Storage). | MAY |

### 2.7 Recovery requirement override (OVR)

| ID | Requirement | Priority |
|---|---|---|
| OVR-01 | BCM MAY record an **approved recovery requirement** for a service (an RTO set by the organization), with mandatory justification. | MUST |
| OVR-02 | When an override exists the result shows both the computed and the overriding RTO and is marked "overridden". | MUST |
| OVR-03 | An override whose RTO is not shorter than the computed MTPD is rejected. | MUST |

### 2.8 Technical systems and dependencies (DEP)

| ID | Requirement | Priority |
|---|---|---|
| DEP-01 | TECH/BCM maintain technical systems: code, name, type (application, infrastructure, data, facility, supplier, people, other), description, technical owner, status. | MUST |
| DEP-02 | OWNER/TECH link services to technical systems (with optional note). New links are **pending** until confirmed by BCM; only confirmed links are used by the engine. | MUST |
| DEP-03 | Each technical system shows its inherited criticality, the required (shortest) RTO among the services it supports, and which services determined them. | MUST |
| DEP-04 | Technical systems with no confirmed link to an assessed service are shown as **unclassified** and flagged as a data-quality issue. | MUST |

### 2.9 Prioritization and results (PRI)

| ID | Requirement | Priority |
|---|---|---|
| PRI-01 | The system computes results with the TDRP engine (`tdrp-rules-specification.md`) using approved assessments, confirmed links, overrides, and the published configuration. | MUST |
| PRI-02 | A recomputation runs automatically when an assessment is approved, an override changes, a link is confirmed/removed, a service is archived, or a configuration is published. | MUST |
| PRI-03 | Each recomputation is stored as an immutable **result snapshot** recording its trigger, the configuration version, and per-service and per-system results with explanations. | MUST |
| PRI-04 | Every result has a human-readable explanation: determining period and dimension(s), level reached, threshold applied, criticality band, RTO mapping, override, tie information. | MUST |
| PRI-05 | Users can compare any two snapshots: rank changes, criticality/MTPD/RTO changes, and the cause (configuration vs. assessment vs. links). | MUST |
| PRI-06 | Same inputs and configuration always produce identical results (determinism). | MUST |

### 2.10 Dashboard (DSH)

| ID | Requirement | Priority |
|---|---|---|
| DSH-01 | KPI cards: services assessed / total, count per criticality class, assessments awaiting approval, overdue reviews, unclassified systems. | MUST |
| DSH-02 | Priority table in rank order: rank, service, unit, criticality, MTPD, RTO, number of supporting systems, status; filters by unit and criticality. | MUST |
| DSH-03 | Interactive charts on the dashboard: services per criticality class, MTPD distribution by period, assessment workflow status, most-shared technical systems by inherited criticality, and change of criticality counts across snapshots. Charts follow the user's language and direction, and every chart has an accessible table alternative. | MUST |
| DSH-04 | A "data quality" panel: incomplete, overdue, no owner, unclassified systems, pending links, non-monotonic assessments. | MUST |

### 2.11 Reports (RPT)

| ID | Requirement | Priority |
|---|---|---|
| RPT-01 | Export the priority register (current or any snapshot) to Excel (.xlsx), in the user's language. | MUST |
| RPT-02 | Download outputs as PDF files generated by the server (priority register, service result sheet with explanation, technical systems register, snapshot comparison), with correct Arabic shaping, RTL/LTR layout, organization branding, configuration version and generation timestamp. | MUST |
| RPT-03 | View outputs as PDF inside the system (inline preview in the browser before download). | MUST |
| RPT-04 | Print-optimized HTML views of the same reports (fallback). | SHOULD |

### 2.12 Audit (AUD)

| ID | Requirement | Priority |
|---|---|---|
| AUD-01 | Every create/update/delete/state change of configuration, services, assessments, overrides, systems, links, users and roles is recorded: actor, time, action, object, before/after values, IP. | MUST |
| AUD-02 | Sign-in, sign-out, failed sign-in and password-reset requests are recorded. | MUST |
| AUD-03 | Audit records are append-only; ADMIN and BCM can search and filter them. | MUST |

### 2.13 Internationalization (I18N)

| ID | Requirement | Priority |
|---|---|---|
| I18N-01 | Complete Arabic and English interface; Arabic default; RTL/LTR layout switches with language. | MUST |
| I18N-02 | User-entered text accepts Arabic, English or mixed content and is displayed with automatic direction. | MUST |
| I18N-03 | Configuration labels (dimensions, levels, periods, classes, organization name) have Arabic and English values; if one is empty the other is shown. | MUST |
| I18N-04 | Durations, dates and numbers are formatted per language (Gregorian calendar; Western digits). | MUST |
| I18N-05 | Search ignores Arabic diacritics and normalizes alef/yaa/taa-marbuta variants. | SHOULD |

## 3. Non-functional requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-01 | Security | OWASP Top 10 controls: CSRF, XSS auto-escaping, parameterized queries, secure cookies, HSTS, CSP, clickjacking protection. |
| NFR-02 | Security | Role-based and object-level authorization on every view and action; deny by default. |
| NFR-03 | Security | Secrets only in environment variables / Wasmer Secrets; never in the repository. |
| NFR-04 | Privacy | Only data needed for continuity work is stored; no personal data beyond user name, e-mail, roles. |
| NFR-05 | Performance | Dashboard and recomputation complete in < 2 s for 500 services × 10 periods × 10 dimensions and 1 000 systems. |
| NFR-06 | Reliability | All writes in database transactions; recomputation is atomic (a snapshot is either complete or absent). |
| NFR-07 | Maintainability | Layered architecture; TDRP engine is pure Python with no Django dependency; ≥ 85 % test coverage overall, 100 % for the engine. |
| NFR-08 | Portability / reuse | Deployable for any organization by configuration only (one deployment per organization). |
| NFR-09 | Usability | Responsive layout (desktop first, usable on tablet); WCAG 2.1 AA contrast; colour is never the only carrier of meaning. |
| NFR-10 | Observability | Structured logs; errors shown to users as friendly bilingual messages with a reference ID; full detail only in logs. |
| NFR-11 | Deployability | Runs on Wasmer Edge (WSGI, no background workers) with PostgreSQL on Supabase. |
| NFR-12 | Data protection | Daily backups through Supabase; documented restore procedure. |

## 4. Use cases (summary)

| UC | Actor | Main flow |
|---|---|---|
| UC-01 Set up organization | ADMIN | Fill profile → define units → load or write configuration → preview → publish v1 → invite users. |
| UC-02 Register service | BCM | Create service → assign unit and owner. |
| UC-03 Assess service | OWNER | Open service → new assessment (or copy current) → fill grid with notes → save draft → submit. |
| UC-04 Review assessment | BCM | Open queue → review grid and justification → approve (results recomputed) or return with comment. |
| UC-05 Map dependencies | TECH/OWNER, BCM | Create technical system → link to services → BCM confirms links. |
| UC-06 Consult priorities | VIEWER, all | Dashboard → filter → open service result and its explanation → open affected technical systems. |
| UC-07 Change configuration | ADMIN | Edit draft → validate → preview impact → publish with note → snapshot comparison available. |
| UC-08 Override recovery requirement | BCM | Service → set approved RTO with justification → recompute. |
| UC-09 During a disruption | VIEWER/BCM | Open technical system (e.g. shared network) → see dependent services, their priority and RTO. |
| UC-10 Report | BCM, VIEWER | Export register to Excel or print a report page to PDF. |
| UC-11 Audit | ADMIN/BCM | Search audit log by user, object, date. |
| UC-12 Recover password | Any user | Forgot password → e-mail → set new password → sign in. |

## 5. Acceptance

Release 1.0 is accepted when all MUST requirements pass their tests, every scenario in the
scenario catalogue (`docs/05-testing/scenario-catalogue.md`, to be written) produces the
expected, independently pre-computed results, and the deployment on Wasmer Edge passes the
smoke test checklist.

<div align="center">

<img src="static/img/logo-masar.svg" alt="Masar logo" width="88">

# Masar · مسار

**A decision support system for business continuity and critical service recovery prioritization.**

[![CI](https://github.com/Mahmood-Anaam/masar/actions/workflows/ci.yml/badge.svg?branch=develop)](https://github.com/Mahmood-Anaam/masar/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12%20%7C%203.13-0E5E6F)
![Django](https://img.shields.io/badge/django-5.2%20LTS-0E5E6F)
![Status](https://img.shields.io/badge/status-in%20development-C8963E)

</div>

---

## Overview

Masar turns **time-dependent business impact assessments** into **explainable recovery
requirements and priorities**. It implements the **Time-Dependent Recovery Prioritization
(TDRP)** methodology:

1. Service owners rate how the impact of a disruption to each business service grows over
   configurable time periods, across configurable impact dimensions, against the
   organization's approved risk matrix.
2. A continuity manager approves the assessments.
3. Masar derives each service's **MTPD** (the first period in which impact becomes
   unacceptable), **criticality**, **RTO** and **relative recovery priority**.
4. Supporting **technical systems** inherit the highest criticality of the services that
   depend on them.
5. Every result is traceable to the assessments and the configuration version that produced
   it, and results are shown on an operational dashboard with charts and exported to Excel.

Masar supports human decisions. It does not simulate incidents, generate recovery
procedures or produce an executable recovery schedule.

> The methodology and system were proposed in the IS595 master's project report
> *A Decision Support System for Business Continuity and Critical Service Recovery
> Prioritization*.

## Key features (release 1.0 scope)

| Area | Capabilities |
|---|---|
| Configuration | Impact dimensions, level scale and risk matrix, assessment periods, thresholds, criticality bands, MTPD→RTO mapping — versioned, validated, with impact preview before publishing |
| Assessments | Period × dimension grid, justification, draft → submitted → approved/returned workflow, segregation of duties, review cycle |
| Prioritization | Deterministic TDRP engine, visible ties, approved RTO overrides, data-quality warnings, result snapshots and comparisons |
| Dependencies | Technical systems, confirmed service–system links, inherited criticality and required RTO |
| Dashboard | KPIs, priority register, interactive charts, data-quality panel |
| Reporting | Excel exports of registers and comparisons |
| Platform | Arabic (RTL) and English (LTR), Supabase Auth (invitations, password reset), role-based access, full audit log |

See the [requirements specification](docs/02-analysis/requirements-specification.md) for the
complete list.

## Architecture

```
Browser ──HTTPS──▶ Django 5.2 (Wasmer Edge, WSGI)
                    ├─ Presentation   templates · HTMX · Alpine.js · Tailwind · Chart.js
                    ├─ Application    use-case services (validation, authorization, audit)
                    ├─ Domain         masar/domain/tdrp — pure-Python TDRP engine
                    └─ Infrastructure Django ORM ─▶ Supabase PostgreSQL
                                      Auth adapter ─▶ Supabase Auth
```

- **One deployment per organization** — full data isolation; reuse by configuration only.
- **Server-rendered monolith** — one deployable unit, Django's built-in security.
- **Pure domain engine** — the TDRP rules have no framework dependency and are tested
  exhaustively.

Details: [architecture & design](docs/03-design/architecture-design.md) ·
[TDRP rules](docs/02-analysis/tdrp-rules-specification.md).

## Tech stack

| Layer | Technology |
|---|---|
| Language / framework | Python 3.13, Django 5.2 LTS |
| Database | PostgreSQL (Supabase, Supavisor pooler) |
| Authentication | Supabase Auth |
| UI | Django templates, HTMX 2, Alpine.js 3 (CSP build), Tailwind CSS 3, Chart.js 4, Cairo & Inter fonts (all self-hosted) |
| Hosting | Wasmer Edge (deployed from GitHub) |
| Tooling | uv, ruff, pytest, Hypothesis, GitHub Actions |

## Quick start (local development)

Prerequisites: Python 3.12+, [uv](https://docs.astral.sh/uv/), PostgreSQL 14+, GNU gettext.
Node.js is only needed to rebuild CSS.

```bash
git clone https://github.com/Mahmood-Anaam/masar.git
cd masar
uv sync                                   # create .venv and install dependencies
cp .env.example .env                      # adjust DATABASE_URL if needed

# create the local database (once)
createuser -P masar                       # password: masar
createdb -O masar masar

uv run python manage.py migrate
uv run python manage.py runserver         # http://127.0.0.1:8000/  → /ar/
```

Run the checks:

```bash
uv run pytest --cov                       # tests + coverage
uv run ruff check . && uv run ruff format --check .
```

Full guide: [docs/04-development/local-setup.md](docs/04-development/local-setup.md).

## Project structure

```
config/                 Django project: settings (base/dev/test/prod), urls, wsgi
masar/
  core/                 health endpoint, i18n context, RLS enforcement, shared utilities
  accounts/             custom user model (Supabase-backed authentication from M2)
  domain/tdrp/          pure TDRP engine (M1)
templates/              base layout, app shell, components, error pages
static/                 compiled CSS, vendored JS, fonts, images (committed)
locale/                 Arabic and English translations
tests/                  pytest suite mirroring the packages
docs/                   SDLC documentation (planning → deployment)
```

## Documentation

All documentation lives in [`docs/`](docs/README.md), organized by SDLC phase:

| Phase | Documents |
|---|---|
| 1. Planning | [Project charter](docs/01-planning/project-charter.md) |
| 2. Analysis | [Requirements](docs/02-analysis/requirements-specification.md) · [TDRP rules](docs/02-analysis/tdrp-rules-specification.md) |
| 3. Design | [Architecture & design](docs/03-design/architecture-design.md) |
| 4. Development | [Local setup](docs/04-development/local-setup.md) · [Git workflow](docs/04-development/git-workflow.md) · [Coding standards](docs/04-development/coding-standards.md) · [Plans](docs/04-development/plans/) |
| 6. Deployment | [Wasmer Edge + Supabase](docs/06-deployment/wasmer-supabase.md) |

## Contributing

Work happens on `feature/*` branches from `develop`, merged through pull requests with green
CI; `develop` is merged into `main` for releases. Commit messages follow
[Conventional Commits](https://www.conventionalcommits.org/). See the
[Git workflow](docs/04-development/git-workflow.md).

## License

See [LICENSE](LICENSE).

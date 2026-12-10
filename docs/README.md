# Masar Documentation

Documentation is organized by the phases of the Software Development Life Cycle (SDLC).
Each feature cycles through planning → analysis → design → development → testing →
deployment; each phase's documents live in the matching folder.

| Folder | Contents |
|---|---|
| [`01-planning/`](01-planning/) | [Project charter](01-planning/project-charter.md): purpose, stakeholder decisions, scope, roles, risks |
| [`02-analysis/`](02-analysis/) | [Requirements specification](02-analysis/requirements-specification.md) · [TDRP rules specification](02-analysis/tdrp-rules-specification.md) |
| [`03-design/`](03-design/) | [TDRP engine reference](03-design/tdrp-engine.md) · [Architecture & design](03-design/architecture-design.md): stack, layers, data model, authorization, auth flows, UI design system, security, deployment, testing, milestones |
| [`04-development/`](04-development/) | [Local setup](04-development/local-setup.md) · [Git workflow](04-development/git-workflow.md) · [Coding standards](04-development/coding-standards.md) · [Implementation plans](04-development/plans/) · milestone reviews |
| [`05-testing/`](05-testing/) | [TDRP scenario catalogue](05-testing/scenario-catalogue.md) (golden test data) |
| [`06-deployment/`](06-deployment/) | [Wasmer Edge + Supabase deployment guide](06-deployment/wasmer-supabase.md) · [Supabase Auth setup](06-deployment/supabase-auth.md) |
| `07-user-guide/` | End-user guides in Arabic and English (M10) |

## Milestones

| Milestone | Scope | Status |
|---|---|---|
| M0 | Skeleton, tooling, CI, i18n/RTL, design system, deployment spike | Released v0.1.0 — live at <https://masar.wasmer.app> — [plan](04-development/plans/2026-12-09-m0-project-skeleton.md), [review](04-development/m0-review.md) |
| M1 | TDRP domain engine + golden tests | Merged — [plan](04-development/plans/2026-12-10-m1-tdrp-engine.md), [review](04-development/m1-review.md), [engine reference](03-design/tdrp-engine.md) |
| M2 | Accounts, roles, Supabase Auth, user management, audit base | In review — [plan](04-development/plans/2026-12-10-m2-accounts-auth.md), [review](04-development/m2-review.md), [Supabase Auth setup](06-deployment/supabase-auth.md) |
| M3 | Organization profile, units, configuration versions, risk matrix | Planned |
| M4 | Services catalogue, assessments and approval workflow | Planned |
| M5 | Prioritization, snapshots, dashboard with charts, explanations | Planned |
| M6 | Technical systems and dependencies | Planned |
| M7 | Overrides, snapshot comparison, configuration preview | Planned |
| M8 | Excel reports, audit log UI, data-quality panel, search | Planned |
| M9 | Seed dataset, scenario catalogue, hardening, performance, security review | Planned |
| M10 | User/admin guides, production deployment, release | Planned |

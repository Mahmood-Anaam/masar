# Git Workflow

## Branches

| Branch | Purpose | Deploys to |
|---|---|---|
| `main` | Released, production-ready code. Changes only through PR from `develop` (or `hotfix/*`). | Production (Wasmer app connected to `main`) |
| `develop` | Integration branch; always green. | Staging (Wasmer app connected to `develop`) |
| `feature/<short-name>` | One milestone part or feature, from `develop`. | — |
| `fix/<short-name>` | Bug fix, from `develop`. | — |
| `hotfix/<short-name>` | Urgent production fix, from `main`, merged back into `main` and `develop`. | — |
| `docs/<short-name>` | Documentation-only changes. | — |

Names are lowercase kebab-case, e.g. `feature/tdrp-engine`, `fix/assessment-grid-rtl`.

## Commits — Conventional Commits

```
<type>(<scope>): <summary in imperative mood, ≤ 72 chars>

<optional body: what and why, wrapped at 72>
```

| Type | Use |
|---|---|
| `feat` | New user-visible capability |
| `fix` | Bug fix |
| `docs` | Documentation only |
| `test` | Tests only |
| `refactor` | Code change without behaviour change |
| `chore` | Tooling, dependencies, housekeeping |
| `ci` | CI configuration |
| `perf` | Performance |
| `security` | Security hardening |

Scopes follow the packages: `core`, `accounts`, `tdrp`, `configuration`, `services`,
`assessments`, `dependencies`, `prioritization`, `dashboard`, `reports`, `audit`, `ui`,
`i18n`, `deploy`, `plan`, `analysis`, `design`.

Each commit should build and pass the tests on its own.

## Pull requests

1. Branch from an up-to-date `develop`.
2. Keep PRs focused (one milestone part); include tests and docs in the same PR.
3. PR description: summary, linked requirement IDs (e.g. `ASM-04`, `TDRP-05`), test evidence,
   screenshots for UI changes (Arabic and English), migration notes.
4. CI must be green: lint, format, system checks, migrations, translations, tests with
   coverage ≥ 85 %, dependency audit.
5. Review by the lead engineer against the design document; squash or merge commits as
   appropriate (keep meaningful history).
6. Delete the branch after merging.

## Releases

- `develop` → `main` through a release PR at the end of a milestone set.
- Tag releases with semantic versions: `v0.1.0`, `v1.0.0`.
- The release notes summarize features, fixes, migrations and configuration changes.

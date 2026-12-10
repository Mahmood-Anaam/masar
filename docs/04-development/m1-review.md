# M1 Review — TDRP Domain Engine

| Item | Value |
|---|---|
| Milestone | M1 |
| Branch | `feature/tdrp-engine` → `develop` |
| Plan | [`plans/2026-12-10-m1-tdrp-engine.md`](plans/2026-12-10-m1-tdrp-engine.md) |
| Reviewer | Lead engineer (self-review of the whole branch; no independent reviewer was used) |
| Date | 2026-12-10 |

## What was delivered

| Area | Result |
|---|---|
| Models | Immutable configuration, input and output types; statuses, warnings, errors |
| Validation | TDRP-V1..V6 with rule IDs and subjects (V7 belongs to M3) |
| Service rules | Completeness, highest-dimension period impact, per-dimension thresholds, MTPD, criticality, RTO with overrides, data-quality warnings (TDRP-01..08) |
| Ranking | Class → effective RTO → MTPD, dense ranking, visible ties (TDRP-10..12) |
| Dependencies | Shared-system rule, required RTO, unclassified systems, unknown-link reporting (TDRP-20..23) |
| Engine | `evaluate()` orchestration, input-contract checks, order-independent SHA-256 fingerprint |
| Storage/compare | JSON-safe serialization (TDRP-30); field-level comparison of results (TDRP-40, causes in M7) |
| Docs | [Engine technical reference](../03-design/tdrp-engine.md), [scenario catalogue](../05-testing/scenario-catalogue.md) |

## Evidence

- **Golden tests:** every hand-computed value in the scenario catalogue (12 services, 5
  systems, 7 validation cases) reproduced by the engine on the first implementation run.
- **Property-based tests:** 7 invariants over hundreds of generated configurations and
  portfolios — all hold.
- **Coverage:** domain package 100 % line and branch (CI-enforced); whole suite 146 tests green.
- **Architecture:** test proves the package imports neither Django nor other Masar apps.
- Documentation example executed and returns the documented values.

## Defects found and fixed

| Defect | Found by | Test |
|---|---|---|
| A service linked only to an unknown system did not get `NO_DEPENDENCIES` | Final review | `test_link_to_unknown_system_does_not_count_as_a_dependency` |

## Engineering decisions (rulings)

1. TDRP-V7 (risk-matrix text) enforced by the configuration app in M3, not the engine.
2. Ruff rule S311 allowed in tests (deterministic shuffles only).
3. `evaluate()` rejects technical systems given without links rather than silently skipping
   system evaluation.
4. Comparison returns field-level changes; cause categories are assigned in M7 where
   assessment and configuration records are available.

## Deferred minor observations

- `ServiceInput.cells` accepts any mapping; a caller could mutate it after creating the input.
  The adapter in M5 will pass a fresh read-only mapping.
- Boolean values pass the level type check (`True` == 1); inputs come from validated integer
  fields, so this cannot occur in practice.

## Verdict

M1 meets its plan and the TDRP specification. Ready to merge into `develop`.

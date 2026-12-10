# TDRP Engine — Technical Reference

| Item | Value |
|---|---|
| Package | `masar/domain/tdrp` (pure Python, no Django) |
| Rules | [`02-analysis/tdrp-rules-specification.md`](../02-analysis/tdrp-rules-specification.md) |
| Verified by | [`05-testing/scenario-catalogue.md`](../05-testing/scenario-catalogue.md) (golden tests) and property-based tests |
| Since | M1 (2026-12-10) |

## 1. What it does (plain language)

The engine is the "calculator" at the heart of Masar. Given:

- the organization's **configuration** (impact dimensions, level scale, thresholds, assessment
  periods with their recovery-time mapping, criticality classes),
- each service's **approved assessment** (an impact level for every period × dimension),
- any **approved recovery requirement** (RTO override),
- and the **confirmed links** between services and technical systems,

it returns, for every service, *how long it can be down* (MTPD), *how critical it is*, *how fast
it must be recovered* (RTO), its *relative priority* (rank, with visible ties) and any
*data-quality warnings*; and, for every technical system, the criticality and recovery time it
inherits from the services that depend on it.

It is deterministic (same inputs → same outputs), never fills in missing data, and explains every
result through structured fields that the user interface turns into sentences.

## 2. Module map

| Module | Responsibility | Rules |
|---|---|---|
| `models.py` | Immutable configuration, input and output dataclasses; statuses, warnings, errors | — |
| `validation.py` | `validate_config()` — can this configuration be published? | TDRP-V1..V6 |
| `service_rules.py` | `evaluate_service()` — one service | TDRP-01..08 |
| `ranking.py` | `rank_services()` — dense ranking, visible ties | TDRP-10..12 |
| `dependencies.py` | `evaluate_systems()` — shared-system rule | TDRP-20..23 |
| `engine.py` | `evaluate()` — orchestration; `fingerprint()` of inputs | all |
| `serialization.py` | `result_to_dict()` — JSON for snapshots | TDRP-30 |
| `compare.py` | `compare()` — field-level differences between two results | TDRP-40 |

TDRP-V7 (risk-matrix descriptions) is enforced by the configuration app (M3), because the
engine does not receive descriptive text.

## 3. Usage

```python
from datetime import date
from masar.domain.tdrp import (
    CriticalityClass,
    Dimension,
    EngineConfig,
    LinkInput,
    Period,
    ServiceInput,
    SystemInput,
    evaluate,
)

config = EngineConfig(
    level_count=5,
    global_threshold=4,
    version=3,
    dimensions=(Dimension("SVC"), Dimension("LEG", threshold_override=3)),
    periods=(Period("H4", 240, 120), Period("D1", 1440, 720)),
    classes=(
        CriticalityClass("CRIT", 1, 240),
        CriticalityClass("HIGH", 2, 1440),
        CriticalityClass("NTC", 3, None),
    ),
)
services = [
    ServiceInput(1, "S01", {("H4", "SVC"): 2, ("H4", "LEG"): 3, ("D1", "SVC"): 4, ("D1", "LEG"): 3})
]
result = evaluate(
    config, services, today=date.today(), systems=[SystemInput(1, "T01")], links=[LinkInput(1, 1)]
)

s01 = result.service("S01")
s01.criticality_code  # "CRIT" — LEG reached its threshold (3) within 4 hours
s01.effective_rto_minutes  # 120
result.system("T01").criticality_code  # "CRIT"
```

## 4. Inputs

| Type | Fields | Notes |
|---|---|---|
| `EngineConfig` | `level_count`, `global_threshold`, `dimensions`, `periods`, `classes`, `version` | Must pass `validate_config()`; `evaluate()` raises `InvalidConfigError` otherwise. |
| `Dimension` | `code`, `threshold_override` | Only active dimensions are passed. |
| `Period` | `code`, `duration_minutes`, `rto_minutes` | RTO strictly shorter than the duration; non-decreasing. |
| `CriticalityClass` | `code`, `order`, `mtpd_upper_bound_minutes` | Last class has no bound (non-time-critical). |
| `ServiceInput` | `service_id`, `code`, `cells`, `override_rto_minutes`, `has_owner`, `review_due` | `cells=None` = no approved assessment; keys `(period_code, dimension_code)`. |
| `SystemInput` | `system_id`, `code` | |
| `LinkInput` | `service_id`, `system_id` | Confirmed links only. `links=None` = dependency data unavailable. |

## 5. Outputs

**`ServiceOutcome`**: `status`, `criticality_code`, `mtpd_period_code`, `mtpd_minutes`,
`computed_rto_minutes`, `effective_rto_minutes`, `override_rto_minutes`, `warnings`,
`missing_cells`, `period_impacts` (per period: highest level, determining dimensions,
unacceptable flag, triggering dimensions), `rank`, `tied_with`.

| Status | Meaning | Ranked |
|---|---|---|
| `COMPUTED` | Results derived from the assessment | yes |
| `OVERRIDDEN` | An approved RTO replaces the computed one | yes |
| `THRESHOLD_NOT_REACHED` | Impact never becomes unacceptable within the assessed periods | yes (last class) |
| `INCOMPLETE` | At least one cell missing — no values produced, missing cells listed | no |
| `NOT_ASSESSED` | No approved assessment | no |

| Warning | Meaning |
|---|---|
| `NON_MONOTONIC` | A dimension's impact decreases over time — review the assessment |
| `REVIEW_OVERDUE` | The assessment's review date has passed |
| `NO_OWNER` | The service has no active owner |
| `NO_DEPENDENCIES` | A ranked service has no confirmed technical system |
| `OVERRIDE_INVALID` | The approved RTO is not positive or not shorter than the MTPD; it was not applied |

**`SystemOutcome`**: `criticality_code` (`None` = unclassified), `required_rto_minutes`,
`determining_services`, `rto_determining_services`, `supported_services`.

**`EngineResult`**: `config_version`, `evaluated_on`, `services` (rank order, then unranked),
`systems` (TDRP-23 order), `unknown_links`, `fingerprint` (SHA-256 of all inputs; used to skip
identical snapshots).

## 6. Errors

| Error | When |
|---|---|
| `InvalidConfigError(issues)` | Configuration fails TDRP-V1..V6 |
| `InvalidInputError` | Level outside the scale; duplicate service/system codes or IDs; systems given without links |

## 7. Quality evidence

- Golden tests reproduce every hand-computed value of the scenario catalogue.
- Property-based tests (Hypothesis): raising an impact never lowers criticality or lengthens
  MTPD; effective RTO is always shorter than MTPD; a system is at least as critical as every
  service it supports; evaluation is deterministic and independent of input order; ranks are
  dense from 1; ties are symmetric.
- 100 % line and branch coverage, enforced in CI.
- An architecture test fails if the package imports Django or another Masar app.

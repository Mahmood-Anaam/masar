# TDRP Rules Specification (SDLC Phase 2: Analysis)

Time-Dependent Recovery Prioritization (TDRP) — the exact, testable rules implemented by the
Masar engine. Rule IDs (`TDRP-xx`) are referenced by code comments and tests.

| Item | Value |
|---|---|
| Status | Draft for review |
| Source | IS595 §1.4, §2.2.2, §2.2.4, §2.3.1, §3.1, §3.6.2 |
| Last updated | 2026-12-09 |

---

## 1. Inputs

### 1.1 Configuration (one published version `C`)

| Element | Definition |
|---|---|
| Dimensions `D` | Active impact dimensions, each with a stable `code`. |
| Levels `L` | Ordered scale `1..N` (1 = lowest). |
| Periods `P` | Ordered by duration ascending: `p1 < p2 < … < pk`; each has a duration in minutes and a stable `code`. |
| Threshold `T(d)` | Level at/above which dimension `d` is unacceptable. `T(d) = T_global` unless `d` overrides it. |
| Criticality classes `K` | Ordered from most to least critical `k1 … km`; each `ki` (i < m) has an MTPD upper bound `U(ki)` (minutes), strictly increasing. `km` is the **non-time-critical** class used when the threshold is never reached. |
| RTO map `R(p)` | RTO duration (minutes) for every period `p`. |
| Review cycle | Months until an approved assessment is due for review. |

### 1.2 Per-service data

- Current **approved** assessment `A(s)`: level `A[p][d]` for each `(p, d)` cell, keyed by
  stable codes.
- Optional **override** `O(s)`: approved RTO in minutes, with justification.
- Service status (active/archived).

### 1.3 Dependencies

- Confirmed links `(s, t)` between active services `s` and technical systems `t`.

## 2. Validation rules for a configuration draft (TDRP-V)

A draft cannot be published unless all hold:

| Rule | Check |
|---|---|
| TDRP-V1 | At least 1 active dimension, at least 2 levels, at least 1 period, at least 2 criticality classes. |
| TDRP-V2 | Level ordinals are contiguous `1..N`; period durations are positive and strictly increasing; codes are unique. |
| TDRP-V3 | `1 ≤ T(d) ≤ N` for every dimension. |
| TDRP-V4 | Every period has an RTO, and `0 < R(p) < duration(p)` (RTO strictly shorter than the period it maps from — IS595 §2.1.2, NIST SP 800-34). |
| TDRP-V5 | `R(p)` is non-decreasing over periods (a later MTPD never gets a tighter RTO). |
| TDRP-V6 | Criticality bounds `U(k1) < U(k2) < … < U(k(m-1))`; every period duration falls into exactly one class (`duration(pk) ≤ U(k(m-1))` — otherwise the longest periods would have no class). |
| TDRP-V7 | Every dimension × level has a non-empty risk-matrix description in at least one language. |

## 3. Per-service computation

### TDRP-01 Eligibility
Only **active** services are evaluated. A service with no approved assessment gets status
`NOT_ASSESSED` and no values.

### TDRP-02 Completeness
The assessment is complete for `C` when it has a level for every `(p, d)` with `p ∈ P`,
`d ∈ D` (active). Extra cells for retired dimensions/periods are ignored.
If any cell is missing → status `INCOMPLETE`; **no** criticality, MTPD, RTO or rank is
produced, and the missing cells are listed. No default value is ever substituted
(IS595 §3.2). *(This happens when a new configuration adds a dimension or period after the
assessment was approved.)*

### TDRP-03 Period impact
For each period `p`: `level(p) = max_d A[p][d]`. The dimension(s) achieving the maximum are
recorded as the **determining dimensions** of that period (highest-dimension rule, IS595
§2.2.2 — a severe legal or safety impact is not diluted by lower ratings).

### TDRP-04 Unacceptability
Period `p` is **unacceptable** when `∃ d: A[p][d] ≥ T(d)`. The dimensions satisfying it are
the **triggering dimensions**.
*(With per-dimension thresholds, the triggering dimension may differ from the determining
dimension of TDRP-03; both are shown.)*

### TDRP-05 MTPD
`MTPD(s)` = the first (shortest) unacceptable period. Displayed as “within ‹period›” because
impact is assessed at discrete points (IS595 §3.6.3). Value used for ordering:
`duration(MTPD)`.
If no period is unacceptable → status `THRESHOLD_NOT_REACHED`: MTPD is shown as
“beyond ‹last period›”; no RTO is derived.

### TDRP-06 Criticality
- If MTPD exists: criticality = the first class `ki` (i < m) with `duration(MTPD) ≤ U(ki)`.
- If `THRESHOLD_NOT_REACHED`: criticality = `km` (non-time-critical).

### TDRP-07 RTO
- Computed RTO = `R(MTPD)`.
- If an override `O(s)` exists and is valid (`O(s) < duration(MTPD)`): effective RTO = `O(s)`,
  status `OVERRIDDEN`, computed RTO still displayed.
- An override on a `THRESHOLD_NOT_REACHED` service is allowed (organization decision) and
  becomes its effective RTO; status `OVERRIDDEN`.
- An override that violates `O(s) < duration(MTPD)` after a configuration change is **not
  applied**; the computed RTO is used and a data-quality warning `OVERRIDE_INVALID` raised.

### TDRP-08 Data-quality warnings (do not block computation)
| Code | Condition |
|---|---|
| `NON_MONOTONIC` | Some dimension's level decreases from one period to a later period (impact normally accumulates over time — prompts a review, IS595 §2.2.3). |
| `REVIEW_OVERDUE` | Today > next review date. |
| `NO_OWNER` | Service has no active owner. |
| `NO_DEPENDENCIES` | Assessed service with no confirmed technical system. |
| `OVERRIDE_INVALID` | See TDRP-07. |

Final per-service statuses: `NOT_ASSESSED`, `INCOMPLETE`, `COMPUTED`, `OVERRIDDEN`,
`THRESHOLD_NOT_REACHED`.

## 4. Relative priority

### TDRP-10 Ranked set
Services with status `COMPUTED`, `OVERRIDDEN` or `THRESHOLD_NOT_REACHED` are ranked.
`NOT_ASSESSED` and `INCOMPLETE` are listed after the ranking, unranked.

### TDRP-11 Sort key (ascending)
1. criticality class order (`k1` first),
2. effective RTO (no RTO sorts last),
3. MTPD duration (no MTPD sorts last).

### TDRP-12 Ties
Ranking is **dense**: services with identical sort keys share the same rank and are flagged
`TIED` with the list of tied services. Display order inside a tie is by service code, which is
stated as *presentation only* (IS595 §2.3.1: if the evidence does not support a finer
separation, the tie stays visible).

### TDRP-13 Not a schedule
The rank is a relative priority for decision support, not an executable recovery sequence
(IS595 §2.3.1). The UI states this on the dashboard and in reports.

## 5. Technical systems (dependencies)

### TDRP-20 Supported services
`S(t)` = active services with a confirmed link to `t` **and** a ranked status (TDRP-10).

### TDRP-21 Inherited criticality (shared-system rule)
If `S(t)` is empty → `UNCLASSIFIED` (data-quality warning).
Otherwise criticality(`t`) = the **most critical** class among `S(t)` (highest-criticality
rule, IS595 §3.6.2 — a shared system cannot be recovered after the most critical service that
needs it). The service(s) giving that class are recorded as **determining services**.

### TDRP-22 Required RTO
`RTO(t) = min` effective RTO over `S(t)` (ignoring services without RTO); shown with the
determining service. This tells technical teams how fast the system is needed.

### TDRP-23 System ordering
Systems are listed by criticality, then required RTO, then number of supported services
(descending), then code.

## 6. Explanation (TDRP-30)

Every service result stores a structured explanation, rendered in the user's language:

> **Identity Verification** is **Critical**.
> Impact first becomes unacceptable **within 4 hours**: *Legal & Regulatory* reached
> **High (4)**, threshold **4**. Critical class covers MTPD ≤ 4 hours.
> RTO **2 hours** (mapping for the 4-hour period). Rank **1** of 12.
> Based on assessment #17 approved by ‹name› on ‹date›, configuration v3.

Fields: status, determining/triggering period and dimensions with levels and thresholds,
class and its bound, RTO mapping, override (value, justification, approver), rank and ties,
assessment ID/approver/date, configuration version, warnings.
Each technical system explanation lists determining services and required RTO.

## 7. Snapshots and comparison (TDRP-40)

- A snapshot stores the configuration version, trigger, input fingerprint (hash of all
  inputs), and every service/system result with its explanation.
- Comparison between snapshots A→B reports, per service: rank Δ, criticality/MTPD/RTO
  changes, status change; and the cause category: `CONFIG` (configuration version differs),
  `ASSESSMENT` (approved assessment differs), `OVERRIDE`, `LINKS`, `SERVICE` (added/archived).
- Configuration **preview** (CFG-10) runs the same engine with the draft and compares it to the
  current snapshot without storing anything.

## 8. Worked example (becomes test case TC-01)

Configuration: levels 1–5; threshold 4 for all dimensions; periods 4h, 1d, 3d, 1w, 1m;
classes Critical ≤ 4h, High ≤ 1d, Medium ≤ 3d, Low ≤ 1m, Non-time-critical;
RTO map 4h→2h, 1d→12h, 3d→2d, 1w→4d, 1m→2w.

| Service | Earliest cell with level ≥ 4 | MTPD | Class | RTO |
|---|---|---|---|---|
| Identity verification | 4h, Legal = 4 | 4h | Critical | 2h |
| E-payment | 1d, Financial = 5 | 1d | High | 12h |
| Document management | 1w, Service delivery = 4 | 1w | Low | 4d |
| Internal newsletter | never | beyond 1m | Non-time-critical | — |

Ranks: 1 Identity, 2 E-payment, 3 Document management, 4 Newsletter.
Shared “Core network” linked to all four → Critical, required RTO 2h, determined by Identity
verification.

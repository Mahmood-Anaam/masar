# TDRP Scenario Catalogue (Golden Test Data)

| Item | Value |
|---|---|
| Phase | Testing (SDLC 5) |
| Rules | [`02-analysis/tdrp-rules-specification.md`](../02-analysis/tdrp-rules-specification.md) |
| Encoded in | `tests/domain/tdrp/golden.py`, asserted by `tests/domain/tdrp/test_golden.py` |
| Last updated | 2026-12-10 |

The expected results below were **computed by hand from the rules** before the engine was
written. The golden test feeds the inputs to the engine and must reproduce every value.
The data describes a fictional organization, *Al-Waha Digital Services Authority*
(هيئة الواحة للخدمات الرقمية), and is reused as the M9 seed dataset.

## 1. Configuration (GC-1)

| Element | Value |
|---|---|
| Levels | 1–5 (1 very low … 5 very high) |
| Global threshold | 4 |
| Dimensions | `SVC` service delivery · `FIN` financial · `LEG` legal & regulatory (**threshold override 3**) · `REP` reputation · `HS` health & safety |
| Periods (duration → RTO) | `H4` 4 h (240 min) → 2 h (120) · `D1` 1 d (1440) → 12 h (720) · `D3` 3 d (4320) → 2 d (2880) · `W1` 1 w (10080) → 4 d (5760) · `M1` 30 d (43200) → 14 d (20160) |
| Criticality classes (order: MTPD ≤ bound) | `CRIT` ≤ 240 · `HIGH` ≤ 1440 · `MED` ≤ 4320 · `LOW` ≤ 43200 · `NTC` non-time-critical (no bound) |
| Evaluation date | 2026-12-10 |

## 2. Services and assessments

Levels per dimension across `H4, D1, D3, W1, M1`.

| Code | Name | SVC | FIN | LEG | REP | HS | Other inputs |
|---|---|---|---|---|---|---|---|
| S01 | التحقق من الهوية | 3,4,5,5,5 | 2,3,4,4,5 | 3,3,4,4,4 | 2,3,4,5,5 | 1,1,1,1,1 | |
| S02 | الدفع الإلكتروني | 2,3,4,4,5 | 3,5,5,5,5 | 1,2,2,2,2 | 2,3,3,4,4 | 1,1,1,1,1 | |
| S03 | Document Management | 1,2,3,4,4 | 1,1,2,2,3 | 1,1,2,2,2 | 1,1,2,3,3 | 1,1,1,1,1 | |
| S04 | Internal Newsletter | 1,1,2,2,2 | 1,1,1,1,1 | 1,1,1,1,1 | 1,1,2,2,2 | 1,1,1,1,1 | no linked system |
| S05 | مركز الاتصال Contact Center | 2,4,4,5,5 | 1,2,2,3,3 | 1,1,2,2,2 | 2,3,3,3,4 | 1,1,1,1,1 | |
| S06 | بوابة التراخيص | 2,3,4,4,4 | 1,2,3,3,3 | 1,2,2,3,3 | 1,2,2,2,3 | 1,1,1,1,1 | override RTO 1440 |
| S07 | Payroll الرواتب | 1,2,2,3,3 | 3,4,4,5,5 | 1,1,1,2,2 | 1,1,2,2,2 | 1,1,1,1,1 | override RTO 2000 (invalid) |
| S08 | خط الطوارئ الصحية | 2,3,3,3,3 | 1,1,1,1,1 | 1,1,1,1,1 | 2,2,2,2,2 | 4,3,3,3,3 | |
| S09 | Legacy Fax Service | complete except `M1/REP` missing | | | | | |
| S10 | خدمة جديدة | no approved assessment | | | | | |
| S12 | Visitor Management | 1,2,3,3,4 | 1,1,1,1,2 | 1,1,1,1,1 | 1,1,1,2,2 | 1,1,1,1,1 | review due 2026-01-01, no owner |
| S13 | الأرشيف | 1,1,1,2,2 | 1,1,1,1,1 | 1,1,1,1,2 | 1,1,1,1,1 | 1,1,1,1,1 | override RTO 10080 |

## 3. Expected service results

| Code | Status | MTPD | Triggering dimension (at MTPD) | Class | Computed RTO | Effective RTO | Rank | Tied with | Warnings |
|---|---|---|---|---|---|---|---|---|---|
| S01 | COMPUTED | H4 (240) | LEG = 3 ≥ 3 | CRIT | 120 | 120 | 1 | S08 | — |
| S08 | COMPUTED | H4 (240) | HS = 4 ≥ 4 | CRIT | 120 | 120 | 1 | S01 | NON_MONOTONIC |
| S02 | COMPUTED | D1 (1440) | FIN = 5 | HIGH | 720 | 720 | 2 | S05, S07 | — |
| S05 | COMPUTED | D1 (1440) | SVC = 4 | HIGH | 720 | 720 | 2 | S02, S07 | — |
| S07 | COMPUTED | D1 (1440) | FIN = 4 | HIGH | 720 | 720 | 2 | S02, S05 | OVERRIDE_INVALID |
| S06 | OVERRIDDEN | D3 (4320) | SVC = 4 | MED | 2880 | 1440 | 3 | — | — |
| S03 | COMPUTED | W1 (10080) | SVC = 4 | LOW | 5760 | 5760 | 4 | — | — |
| S12 | COMPUTED | M1 (43200) | SVC = 4 | LOW | 20160 | 20160 | 5 | — | REVIEW_OVERDUE, NO_OWNER |
| S13 | OVERRIDDEN | — (beyond M1) | — | NTC | — | 10080 | 6 | — | — |
| S04 | THRESHOLD_NOT_REACHED | — (beyond M1) | — | NTC | — | — | 7 | — | NO_DEPENDENCIES |
| S09 | INCOMPLETE | — | — | — | — | — | — | — | missing `M1/REP` |
| S10 | NOT_ASSESSED | — | — | — | — | — | — | — | — |

Notes on the hand computation:
- **S01**: at H4 the highest level is 3 (SVC and LEG, the *determining* dimensions); LEG's
  override threshold is 3, so H4 is already unacceptable — LEG is the *triggering* dimension.
- **S07**: the override (2000 min) is not shorter than its MTPD (1440), so it is not applied
  (TDRP-07); the service ties with S02 and S05 on (HIGH, 720, 1440).
- **S08**: HS falls from 4 to 3 after H4 → `NON_MONOTONIC`, but the result is still computed.
- **S06**: MED class even though its effective RTO (1440) is shorter than S03's — class
  comes first in the sort key (TDRP-11).
- **S13 before S04**: both NTC; S13 has an RTO (override), S04 has none (sorts last).

## 4. Technical systems and links

| System | Confirmed links | Expected class | Determining services | Required RTO | RTO determined by | Order |
|---|---|---|---|---|---|---|
| T01 Core Network | S01, S02, S03, S05, S06, S07, S08, S12, S13 | CRIT | S01, S08 | 120 | S01, S08 | 1 |
| T02 Payment Gateway | S02, S07 | HIGH | S02, S07 | 720 | S02, S07 | 2 |
| T03 DMS Server | S03, S06 | MED | S06 | 1440 | S06 | 3 |
| T04 Legacy Fax Server | S09, S10 | UNCLASSIFIED | — | — | — | 4 |
| T05 Backup Tapes | — | UNCLASSIFIED | — | — | — | 5 |

T04 supports only an incomplete and a not-assessed service, which are not ranked, so it
inherits nothing (TDRP-20, TDRP-21).

## 5. Configuration validation scenarios (GC-V)

| ID | Change to GC-1 | Expected issue |
|---|---|---|
| V-1 | No dimensions | `TDRP-V1` |
| V-2 | Two periods share code `D1` | `TDRP-V2` |
| V-3 | `LEG` threshold override 6 | `TDRP-V3` |
| V-4 | `H4` RTO 240 (equal to its duration) | `TDRP-V4` |
| V-5 | `D3` RTO 600 (shorter than `D1`'s 720) | `TDRP-V5` |
| V-6 | `LOW` bound 10080 (the 30-day period falls in no bounded class) | `TDRP-V6` |
| V-7 | GC-1 unchanged | no issues |

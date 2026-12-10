# M1 — TDRP Domain Engine — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A pure-Python, deterministic TDRP engine that turns a configuration, approved assessments, overrides and confirmed links into service results (status, MTPD, criticality, RTO, rank, ties, warnings) and technical-system results, verified against the hand-computed scenario catalogue.

**Architecture:** Package `masar/domain/tdrp/` with frozen dataclasses in, frozen dataclasses out, one small function per rule (named after its rule ID), no Django imports. Later milestones adapt ORM data to these inputs (M5) and render the outputs (M5–M7).

**Tech Stack:** Python 3.12+ standard library (`dataclasses`, `enum`, `hashlib`, `json`), pytest, Hypothesis.

**Spec:** `docs/02-analysis/tdrp-rules-specification.md` (rules TDRP-V1..V7, 01..13, 20..23, 30, 40); `docs/03-design/architecture-design.md` §6; expected values in `docs/05-testing/scenario-catalogue.md`.

**Branch:** `feature/tdrp-engine` → PR into `develop`.

## Global Constraints

- `masar/domain/tdrp` imports nothing from Django or `masar.*` outside the package (enforced by a test).
- All public dataclasses are `frozen=True`, `slots=True`; collections are tuples; mappings are read-only (`types.MappingProxyType`) or tuples of pairs.
- Durations are integer **minutes**; levels are integer ordinals `1..level_count`.
- Determinism: same inputs → identical outputs and identical fingerprint (TDRP / PRI-06).
- No default value ever substitutes a missing assessment cell (TDRP-02).
- Domain package coverage **100 %** (line + branch); CI gate added.
- Identifiers and messages in English; user-facing wording is produced later from codes.

## Review Focus

1. A cell level outside `1..level_count` (e.g. 0 or 6) → `InvalidInputError` naming service, period and dimension — never a silent clamp (Task 2 test `test_out_of_range_level_raises`).
2. Two services with identical codes in one evaluation → `InvalidInputError` (Task 5 test `test_duplicate_service_codes_raise`).
3. Override of 0 or negative minutes → treated as invalid (`OVERRIDE_INVALID`), computed RTO kept (Task 2 test `test_non_positive_override_is_invalid`).
4. Evaluating with an invalid configuration → `InvalidConfigError` carrying the issues, never partial results (Task 5 test `test_evaluate_rejects_invalid_config`).
5. Links that reference unknown service or system IDs → ignored for results and reported in `EngineResult.unknown_links` (Task 4 test `test_links_to_unknown_ids_are_reported`).

---

## File structure

```
masar/domain/__init__.py
masar/domain/tdrp/__init__.py        public API re-exports
masar/domain/tdrp/models.py          config + input + output dataclasses, enums, errors
masar/domain/tdrp/validation.py      validate_config (TDRP-V1..V6)
masar/domain/tdrp/service_rules.py   evaluate_service (TDRP-01..08)
masar/domain/tdrp/ranking.py         rank_services (TDRP-10..12)
masar/domain/tdrp/dependencies.py    evaluate_systems (TDRP-20..23)
masar/domain/tdrp/engine.py          evaluate (orchestration), fingerprint
masar/domain/tdrp/serialization.py   outcome/result → JSON-safe dict (TDRP-30)
masar/domain/tdrp/compare.py         compare two EngineResults (TDRP-40 field diffs)
tests/domain/__init__.py, tests/domain/tdrp/__init__.py
tests/domain/tdrp/golden.py          scenario catalogue as Python data
tests/domain/tdrp/test_*.py
```

---

### Task 1: Models and configuration validation

**Files:** Create `models.py`, `validation.py`, `__init__.py` files; Test `tests/domain/tdrp/test_validation.py`, `tests/domain/tdrp/test_purity.py`, `tests/domain/tdrp/golden.py` (GC-1 only in this task).

**Interfaces (Produces):**
```python
class ServiceStatus(StrEnum): NOT_ASSESSED, INCOMPLETE, COMPUTED, OVERRIDDEN, THRESHOLD_NOT_REACHED
class WarningCode(StrEnum): NON_MONOTONIC, REVIEW_OVERDUE, NO_OWNER, NO_DEPENDENCIES, OVERRIDE_INVALID
class TdrpError(Exception); class InvalidInputError(TdrpError)
class InvalidConfigError(TdrpError):  issues: tuple[ConfigIssue, ...]

@dataclass(frozen=True, slots=True) Dimension(code: str, threshold_override: int | None = None)
Period(code: str, duration_minutes: int, rto_minutes: int)
CriticalityClass(code: str, order: int, mtpd_upper_bound_minutes: int | None)
EngineConfig(level_count: int, global_threshold: int, dimensions: tuple[Dimension, ...],
             periods: tuple[Period, ...], classes: tuple[CriticalityClass, ...], version: int | None = None)
    .threshold_for(dimension_code: str) -> int
    .ordered_periods -> tuple[Period, ...]          # by duration
    .ordered_classes -> tuple[CriticalityClass, ...] # by order
ConfigIssue(rule: str, message: str, subject: str = "")   # rule e.g. "TDRP-V4"

validate_config(config: EngineConfig) -> tuple[ConfigIssue, ...]
```

- [ ] **Step 1: Failing tests** — one test per catalogue row V-1..V-7, built by `dataclasses.replace` on `golden.GC1`:
```python
def test_gc1_is_valid(): assert validate_config(GC1) == ()
def test_v1_no_dimensions(): assert rules(replace(GC1, dimensions=())) == {"TDRP-V1"}
def test_v2_duplicate_period_codes(): ...            == {"TDRP-V2"}
def test_v3_threshold_override_out_of_range(): ...   # LEG override 6 → {"TDRP-V3"}
def test_v4_rto_not_shorter_than_period(): ...       # H4 rto 240 → {"TDRP-V4"}
def test_v5_rto_decreases(): ...                     # D3 rto 600 → {"TDRP-V5"}
def test_v6_longest_period_without_class(): ...      # LOW bound 10080 → {"TDRP-V6"}
def test_v6_requires_exactly_one_unbounded_last_class(): ...
def test_v1_needs_two_levels_and_two_classes(): ...
def test_v2_period_durations_must_be_distinct_and_positive(): ...
def test_v3_global_threshold_out_of_range(): ...
def test_domain_package_imports_nothing_from_django():
    # walk masar/domain/**/*.py with ast; no import of 'django' or 'masar.' outside 'masar.domain'
```
`rules(cfg)` helper = `{i.rule for i in validate_config(cfg)}`.
- [ ] **Step 2:** `uv run pytest tests/domain -q` → FAIL (ImportError).
- [ ] **Step 3:** Implement models and `validate_config`. V7 (risk-matrix descriptions) is not representable in `EngineConfig`; it belongs to the configuration app (M3) — document in the module docstring.
- [ ] **Step 4:** PASS. **Step 5:** Commit `feat(tdrp): add engine models and configuration validation`.

### Task 2: Per-service rules (TDRP-01..08)

**Files:** Create `service_rules.py`; extend `models.py`; Test `tests/domain/tdrp/test_service_rules.py`.

**Interfaces:**
- Consumes Task 1 models.
- Produces:
```python
ServiceInput(service_id: int, code: str, cells: Mapping[tuple[str, str], int] | None,
             override_rto_minutes: int | None = None, has_owner: bool = True,
             review_due: date | None = None)          # cells keyed (period_code, dimension_code)
PeriodImpact(period_code: str, level: int, determining_dimensions: tuple[str, ...],
             unacceptable: bool, triggering_dimensions: tuple[str, ...])
ServiceOutcome(service_id: int, code: str, status: ServiceStatus,
               criticality_code: str | None, mtpd_period_code: str | None, mtpd_minutes: int | None,
               computed_rto_minutes: int | None, effective_rto_minutes: int | None,
               override_rto_minutes: int | None, warnings: tuple[WarningCode, ...],
               missing_cells: tuple[tuple[str, str], ...], period_impacts: tuple[PeriodImpact, ...],
               rank: int | None = None, tied_with: tuple[str, ...] = ())
evaluate_service(config: EngineConfig, service: ServiceInput, today: date) -> ServiceOutcome
```
Warnings are emitted in `WarningCode` declaration order; `NO_DEPENDENCIES` is not set here (Task 4/5).

- [ ] **Step 1: Failing tests** (inputs from `golden.SERVICES` by code, expected values from catalogue §3):
```python
@pytest.mark.parametrize("code,status,mtpd,cls,computed,effective", [
  ("S01","COMPUTED","H4","CRIT",120,120), ("S08","COMPUTED","H4","CRIT",120,120),
  ("S02","COMPUTED","D1","HIGH",720,720), ("S05","COMPUTED","D1","HIGH",720,720),
  ("S07","COMPUTED","D1","HIGH",720,720), ("S06","OVERRIDDEN","D3","MED",2880,1440),
  ("S03","COMPUTED","W1","LOW",5760,5760), ("S12","COMPUTED","M1","LOW",20160,20160),
  ("S13","OVERRIDDEN",None,"NTC",None,10080), ("S04","THRESHOLD_NOT_REACHED",None,"NTC",None,None)])
def test_catalogue_service_results(...)
def test_s01_triggering_differs_from_determining():   # H4: determining ("LEG","SVC"), triggering ("LEG",)
def test_incomplete_lists_missing_cells_and_has_no_values():  # S09 → INCOMPLETE, missing (("M1","REP"),), all values None
def test_not_assessed():                              # S10
def test_extra_cells_for_retired_codes_are_ignored()
def test_non_monotonic_warning():                     # S08
def test_review_overdue_and_no_owner():               # S12 → (REVIEW_OVERDUE, NO_OWNER)
def test_review_due_today_is_not_overdue()
def test_invalid_override_keeps_computed_rto():       # S07 → OVERRIDE_INVALID, effective 720
def test_non_positive_override_is_invalid()           # Review Focus 3
def test_override_ignored_when_incomplete()
def test_out_of_range_level_raises()                  # Review Focus 1
def test_determining_dimensions_are_sorted_codes()
```
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement with one private function per rule: `_tdrp_02_missing_cells`, `_tdrp_03_04_period_impacts`, `_tdrp_05_mtpd`, `_tdrp_06_criticality`, `_tdrp_07_rto`, `_tdrp_08_warnings`. **Step 4:** PASS. **Step 5:** Commit `feat(tdrp): evaluate per-service MTPD, criticality, RTO and warnings`.

### Task 3: Relative priority (TDRP-10..12)

**Files:** Create `ranking.py`; Test `tests/domain/tdrp/test_ranking.py`.

**Interfaces:** `rank_services(config: EngineConfig, outcomes: Sequence[ServiceOutcome]) -> tuple[ServiceOutcome, ...]` — returns all outcomes, ranked ones first in rank order (inside a tie: by code), then unranked (`NOT_ASSESSED`, `INCOMPLETE`) by code; ranked outcomes get `rank` and `tied_with` (codes of the other services in the tie, sorted) via `dataclasses.replace`.

Sort key (ascending): class order (from `config.ordered_classes`), effective RTO (None last), MTPD minutes (None last). Dense ranking.

- [ ] **Step 1: Failing tests**
```python
def test_catalogue_ranks():   # {S01:1,S08:1,S02:2,S05:2,S07:2,S06:3,S03:4,S12:5,S13:6,S04:7}, S09/S10 rank None
def test_ties_list_other_members():  # S02.tied_with == ("S05","S07"); S06.tied_with == ()
def test_class_precedes_rto():       # S06 (MED, 1440) after S07 (HIGH, 720) and before S03 (LOW)
def test_rto_none_sorts_last_within_class():  # S13 before S04
def test_order_is_stable_and_deterministic(): # shuffled input → identical output
def test_empty_input_returns_empty_tuple()
```
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS. **Step 5:** Commit `feat(tdrp): rank services with dense ranking and visible ties`.

### Task 4: Technical systems (TDRP-20..23)

**Files:** Create `dependencies.py`; Test `tests/domain/tdrp/test_dependencies.py`.

**Interfaces:**
```python
SystemInput(system_id: int, code: str)
LinkInput(service_id: int, system_id: int)
SystemOutcome(system_id: int, code: str, criticality_code: str | None,   # None = UNCLASSIFIED
              required_rto_minutes: int | None, determining_services: tuple[str, ...],
              rto_determining_services: tuple[str, ...], supported_services: tuple[str, ...])
    .is_unclassified -> bool
evaluate_systems(config, systems: Sequence[SystemInput], links: Sequence[LinkInput],
                 outcomes: Sequence[ServiceOutcome]) -> tuple[tuple[SystemOutcome, ...], tuple[LinkInput, ...]]
    # second element: links referencing unknown service/system ids
```
`supported_services` = codes of ranked services linked to the system (sorted). Ordering TDRP-23: class order (unclassified last), required RTO (None last), number of supported services desc, code.

- [ ] **Step 1: Failing tests** — catalogue §4 table (classes, determining services, required RTO, RTO determiners, order T01..T05); plus:
```python
def test_unranked_services_do_not_classify_systems()   # T04
def test_system_without_links_is_unclassified()        # T05
def test_links_to_unknown_ids_are_reported()           # Review Focus 5
def test_duplicate_links_count_once()
```
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS. **Step 5:** Commit `feat(tdrp): derive technical system criticality and required RTO`.

### Task 5: Orchestration, fingerprint, serialization, comparison

**Files:** Create `engine.py`, `serialization.py`, `compare.py`; finalize `__init__.py` exports; Test `tests/domain/tdrp/test_engine.py`, `test_serialization.py`, `test_compare.py`.

**Interfaces:**
```python
EngineResult(config_version: int | None, evaluated_on: date, services: tuple[ServiceOutcome, ...],
             systems: tuple[SystemOutcome, ...], unknown_links: tuple[LinkInput, ...], fingerprint: str)
    .service(code) -> ServiceOutcome ; .system(code) -> SystemOutcome
evaluate(config, services, *, today: date, systems=(), links: Sequence[LinkInput] | None = None) -> EngineResult
    # validate config (InvalidConfigError), reject duplicate service/system codes or ids (InvalidInputError),
    # evaluate each service, add NO_DEPENDENCIES to ranked services without a confirmed link when links is not None,
    # rank, evaluate systems (only when links is not None), compute fingerprint.
fingerprint(config, services, systems, links, today) -> str   # sha256 hex of canonical JSON of all inputs
result_to_dict(result: EngineResult) -> dict ; outcome_to_dict(o) -> dict ; system_to_dict(s) -> dict  # JSON-safe
ServiceChange(code: str, kind: Literal["added","removed","changed"], changed_fields: tuple[str, ...],
              before: ServiceOutcome | None, after: ServiceOutcome | None)
SystemChange(...) same shape for systems
Comparison(services: tuple[ServiceChange, ...], systems: tuple[SystemChange, ...])
compare(old: EngineResult, new: EngineResult) -> Comparison
    # compared fields: status, criticality_code, mtpd_period_code, effective_rto_minutes, rank, warnings
```
Cause categories of TDRP-40 (config / assessment / override / links) need data the domain does not hold (assessment IDs); they are assigned by the prioritization app in M7 using `changed_fields` plus its own records.

- [ ] **Step 1: Failing tests**
```python
def test_evaluate_catalogue_end_to_end()           # golden: every row of §3 and §4
def test_no_dependencies_only_when_links_given()   # links=None → S04 has no NO_DEPENDENCIES and systems == ()
def test_evaluate_rejects_invalid_config()         # Review Focus 4
def test_duplicate_service_codes_raise()           # Review Focus 2
def test_fingerprint_is_stable_and_input_sensitive()  # same → equal; change one cell → different
def test_fingerprint_ignores_input_order()
def test_result_to_dict_is_json_serializable()     # json.dumps works; enums become strings
def test_compare_detects_rank_and_class_changes()
    # GC-1 vs GC-1 with LEG threshold_override=None (global 4): S01 becomes HIGH, MTPD D1, RTO 720, rank 2
    # → S01.changed_fields == ("criticality_code","mtpd_period_code","effective_rto_minutes","rank");
    #   S08 unchanged (still rank 1); no other service changes
def test_compare_reports_added_and_removed_services()
def test_compare_identical_results_is_empty()
```
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS. **Step 5:** Commit `feat(tdrp): add evaluate orchestration, fingerprint, serialization and comparison`.

### Task 6: Property-based invariants

**Files:** Test `tests/domain/tdrp/test_properties.py` (Hypothesis strategies generating valid configs and complete assessments).

- [ ] **Step 1: Tests**
```python
def test_raising_any_cell_never_lowers_criticality()
def test_raising_any_cell_never_lengthens_mtpd()
def test_effective_rto_is_shorter_than_mtpd_unless_threshold_not_reached()
def test_system_class_is_at_least_as_critical_as_each_supported_service()
def test_evaluation_is_deterministic()               # evaluate twice → equal results and fingerprints
def test_ranks_are_dense_and_start_at_one()
```
- [ ] **Step 2:** Run; any failure is a real defect → systematic debugging, fix, rerun. **Step 3:** Commit `test(tdrp): add property-based invariants`.

### Task 7: CI gate, documentation, review, PR

**Files:** Modify `.github/workflows/ci.yml` (add `uv run pytest tests/domain --cov=masar/domain --cov-branch --cov-fail-under=100`); create `docs/03-design/tdrp-engine.md` (API reference: inputs, outputs, statuses, warnings, examples); `docs/04-development/m1-review.md`; update `docs/README.md` milestone table.

- [ ] **Step 1:** Domain coverage 100 % line+branch locally; full suite green; lint clean.
- [ ] **Step 2:** Docs written. **Step 3:** Final whole-branch review; fix Critical/Important with RED→GREEN tests. **Step 4:** Commit, push, open PR → `develop`.

"""Per-service rules TDRP-01..08 — catalogue §3."""

from dataclasses import replace
from datetime import date

import pytest

from masar.domain.tdrp import InvalidInputError, ServiceInput, ServiceStatus, WarningCode
from masar.domain.tdrp.service_rules import evaluate_service

from .golden import GC1, SERVICES, TODAY, grid


def run(code: str, **changes):
    return evaluate_service(GC1, replace(SERVICES[code], **changes), TODAY)


@pytest.mark.parametrize(
    ("code", "status", "mtpd", "cls", "computed", "effective"),
    [
        ("S01", "COMPUTED", "H4", "CRIT", 120, 120),
        ("S08", "COMPUTED", "H4", "CRIT", 120, 120),
        ("S02", "COMPUTED", "D1", "HIGH", 720, 720),
        ("S05", "COMPUTED", "D1", "HIGH", 720, 720),
        ("S07", "COMPUTED", "D1", "HIGH", 720, 720),
        ("S06", "OVERRIDDEN", "D3", "MED", 2880, 1440),
        ("S03", "COMPUTED", "W1", "LOW", 5760, 5760),
        ("S12", "COMPUTED", "M1", "LOW", 20160, 20160),
        ("S13", "OVERRIDDEN", None, "NTC", None, 10080),
        ("S04", "THRESHOLD_NOT_REACHED", None, "NTC", None, None),
    ],
)
def test_catalogue_service_results(code, status, mtpd, cls, computed, effective):
    outcome = run(code)
    assert outcome.status == ServiceStatus(status)
    assert outcome.mtpd_period_code == mtpd
    assert outcome.criticality_code == cls
    assert outcome.computed_rto_minutes == computed
    assert outcome.effective_rto_minutes == effective
    assert outcome.rank is None  # ranking is a separate step


def test_mtpd_minutes_match_period_duration():
    assert run("S03").mtpd_minutes == 10080
    assert run("S04").mtpd_minutes is None


def test_s01_triggering_differs_from_determining():
    h4 = run("S01").period_impacts[0]
    assert h4.period_code == "H4"
    assert h4.level == 3
    assert h4.determining_dimensions == ("LEG", "SVC")
    assert h4.unacceptable is True
    assert h4.triggering_dimensions == ("LEG",)


def test_period_impacts_cover_all_periods_in_duration_order():
    impacts = run("S02").period_impacts
    assert [i.period_code for i in impacts] == ["H4", "D1", "D3", "W1", "M1"]
    assert [i.unacceptable for i in impacts] == [False, True, True, True, True]
    assert impacts[1].triggering_dimensions == ("FIN",)


def test_incomplete_lists_missing_cells_and_has_no_values():
    outcome = run("S09")
    assert outcome.status is ServiceStatus.INCOMPLETE
    assert outcome.missing_cells == (("M1", "REP"),)
    assert outcome.criticality_code is None
    assert outcome.mtpd_period_code is None
    assert outcome.effective_rto_minutes is None
    assert outcome.period_impacts == ()


def test_not_assessed():
    outcome = run("S10")
    assert outcome.status is ServiceStatus.NOT_ASSESSED
    assert outcome.criticality_code is None
    assert outcome.missing_cells == ()


def test_extra_cells_for_retired_codes_are_ignored():
    cells = {**SERVICES["S03"].cells, ("Y1", "SVC"): 5, ("H4", "OLD"): 5}
    outcome = run("S03", cells=cells)
    assert outcome.status is ServiceStatus.COMPUTED
    assert outcome.mtpd_period_code == "W1"


def test_non_monotonic_warning():
    assert run("S08").warnings == (WarningCode.NON_MONOTONIC,)
    assert run("S01").warnings == ()


def test_review_overdue_and_no_owner():
    assert run("S12").warnings == (WarningCode.REVIEW_OVERDUE, WarningCode.NO_OWNER)


def test_review_due_today_is_not_overdue():
    assert run("S12", review_due=TODAY, has_owner=True).warnings == ()


def test_no_owner_reported_even_without_assessment():
    assert run("S10", has_owner=False).warnings == (WarningCode.NO_OWNER,)


def test_invalid_override_keeps_computed_rto():
    outcome = run("S07")
    assert outcome.status is ServiceStatus.COMPUTED
    assert outcome.effective_rto_minutes == 720
    assert outcome.override_rto_minutes == 2000
    assert outcome.warnings == (WarningCode.OVERRIDE_INVALID,)


def test_valid_override_is_recorded():
    outcome = run("S06")
    assert outcome.override_rto_minutes == 1440
    assert outcome.warnings == ()


@pytest.mark.parametrize("value", [0, -5])
def test_non_positive_override_is_invalid(value):
    outcome = run("S06", override_rto_minutes=value)
    assert outcome.status is ServiceStatus.COMPUTED
    assert outcome.effective_rto_minutes == 2880
    assert WarningCode.OVERRIDE_INVALID in outcome.warnings


def test_non_positive_override_on_threshold_not_reached_is_invalid():
    outcome = run("S13", override_rto_minutes=0)
    assert outcome.status is ServiceStatus.THRESHOLD_NOT_REACHED
    assert outcome.effective_rto_minutes is None
    assert outcome.warnings == (WarningCode.OVERRIDE_INVALID,)


def test_override_ignored_when_incomplete_or_not_assessed():
    assert run("S09", override_rto_minutes=60).effective_rto_minutes is None
    assert run("S10", override_rto_minutes=60).status is ServiceStatus.NOT_ASSESSED


@pytest.mark.parametrize("level", [0, 6])
def test_out_of_range_level_raises(level):
    cells = {**SERVICES["S03"].cells, ("D1", "FIN"): level}
    with pytest.raises(InvalidInputError, match=r"S03.*D1.*FIN"):
        run("S03", cells=cells)


def test_determining_dimensions_are_sorted_codes():
    cells = grid(SVC=(4, 4, 4, 4, 4), FIN=(4, 4, 4, 4, 4), LEG=(1,) * 5, REP=(1,) * 5, HS=(1,) * 5)
    outcome = evaluate_service(GC1, ServiceInput(99, "X", cells), TODAY)
    assert outcome.period_impacts[0].determining_dimensions == ("FIN", "SVC")
    assert outcome.period_impacts[0].triggering_dimensions == ("FIN", "SVC")


def test_evaluation_date_is_respected():
    assert run("S12").warnings[0] is WarningCode.REVIEW_OVERDUE
    early = evaluate_service(GC1, SERVICES["S12"], date(2025, 12, 31))
    assert WarningCode.REVIEW_OVERDUE not in early.warnings


def test_mtpd_outside_every_bounded_class_raises():
    """evaluate_service trusts a validated config; if called with one that breaks TDRP-V6 it
    refuses to guess a class."""
    classes = tuple(
        replace(c, mtpd_upper_bound_minutes=10080) if c.code == "LOW" else c for c in GC1.classes
    )
    with pytest.raises(InvalidInputError, match="M1"):
        evaluate_service(replace(GC1, classes=classes), SERVICES["S12"], TODAY)

"""Configuration validation (TDRP-V1..V6) — catalogue §5."""

from dataclasses import replace

from masar.domain.tdrp import CriticalityClass, Dimension, Period, validate_config

from .golden import GC1


def rules(config) -> set[str]:
    return {issue.rule for issue in validate_config(config)}


def _replace_period(target, **changes):
    return tuple(replace(p, **changes) if p.code == target else p for p in GC1.periods)


def _replace_class(target, **changes):
    return tuple(replace(c, **changes) if c.code == target else c for c in GC1.classes)


def test_gc1_is_valid():  # V-7
    assert validate_config(GC1) == ()


def test_v1_no_dimensions():  # V-1
    assert rules(replace(GC1, dimensions=())) == {"TDRP-V1"}


def test_v1_needs_two_levels_and_two_classes():
    assert "TDRP-V1" in rules(replace(GC1, level_count=1, global_threshold=1))
    assert "TDRP-V1" in rules(replace(GC1, classes=(CriticalityClass("NTC", 1, None),)))
    assert "TDRP-V1" in rules(replace(GC1, periods=()))


def test_v2_duplicate_period_codes():  # V-2
    periods = (*GC1.periods[:1], Period("D1", 1440, 720), Period("D1", 4320, 2880))
    assert rules(replace(GC1, periods=periods, classes=GC1.classes)) == {"TDRP-V2"}


def test_v2_duplicate_dimension_and_class_codes():
    dims = (*GC1.dimensions, Dimension("SVC"))
    assert rules(replace(GC1, dimensions=dims)) == {"TDRP-V2"}
    classes = _replace_class("HIGH", code="CRIT")
    assert "TDRP-V2" in rules(replace(GC1, classes=classes))


def test_v2_period_durations_must_be_distinct_and_positive():
    assert "TDRP-V2" in rules(replace(GC1, periods=_replace_period("D1", duration_minutes=240)))
    assert "TDRP-V2" in rules(
        replace(GC1, periods=_replace_period("H4", duration_minutes=0, rto_minutes=0))
    )


def test_v3_threshold_override_out_of_range():  # V-3
    dims = tuple(replace(d, threshold_override=6) if d.code == "LEG" else d for d in GC1.dimensions)
    assert rules(replace(GC1, dimensions=dims)) == {"TDRP-V3"}


def test_v3_global_threshold_out_of_range():
    assert rules(replace(GC1, global_threshold=0)) == {"TDRP-V3"}
    assert rules(replace(GC1, global_threshold=6)) == {"TDRP-V3"}


def test_v4_rto_not_shorter_than_period():  # V-4
    assert rules(replace(GC1, periods=_replace_period("H4", rto_minutes=240))) == {"TDRP-V4"}


def test_v4_rto_must_be_positive():
    assert "TDRP-V4" in rules(replace(GC1, periods=_replace_period("H4", rto_minutes=0)))


def test_v5_rto_decreases():  # V-5
    assert rules(replace(GC1, periods=_replace_period("D3", rto_minutes=600))) == {"TDRP-V5"}


def test_v6_longest_period_without_class():  # V-6
    classes = _replace_class("LOW", mtpd_upper_bound_minutes=10080)
    assert rules(replace(GC1, classes=classes)) == {"TDRP-V6"}


def test_v6_requires_exactly_one_unbounded_last_class():
    no_unbounded = _replace_class("NTC", mtpd_upper_bound_minutes=86400)
    assert "TDRP-V6" in rules(replace(GC1, classes=no_unbounded))
    unbounded_first = _replace_class("CRIT", mtpd_upper_bound_minutes=None)
    assert "TDRP-V6" in rules(replace(GC1, classes=unbounded_first))


def test_v6_bounds_must_increase_with_order():
    classes = _replace_class("HIGH", mtpd_upper_bound_minutes=200)
    assert "TDRP-V6" in rules(replace(GC1, classes=classes))


def test_v2_class_orders_must_be_unique():
    assert "TDRP-V2" in rules(replace(GC1, classes=_replace_class("HIGH", order=1)))


def test_issue_names_its_subject():
    issue = validate_config(replace(GC1, periods=_replace_period("H4", rto_minutes=240)))[0]
    assert issue.subject == "H4"
    assert issue.message


def test_threshold_for_uses_override_or_global():
    assert GC1.threshold_for("LEG") == 3
    assert GC1.threshold_for("SVC") == 4

"""Configuration validation (TDRP-V1..V6).

TDRP-V7 (every dimension × level has a risk-matrix description) concerns descriptive text that
the engine does not receive; it is enforced by the configuration application (milestone M3).
"""

from __future__ import annotations

from collections import Counter

from .models import ConfigIssue, EngineConfig


def validate_config(config: EngineConfig) -> tuple[ConfigIssue, ...]:
    """Return every issue that prevents ``config`` from being published (empty if valid)."""
    issues: list[ConfigIssue] = []
    issues += _v1_minimum_elements(config)
    issues += _v2_codes_and_durations(config)
    issues += _v3_thresholds(config)
    issues += _v4_rto_shorter_than_period(config)
    issues += _v5_rto_non_decreasing(config)
    issues += _v6_criticality_bounds(config)
    return tuple(issues)


def _v1_minimum_elements(config: EngineConfig) -> list[ConfigIssue]:
    issues = []
    if not config.dimensions:
        issues.append(ConfigIssue("TDRP-V1", "At least one active dimension is required."))
    if config.level_count < 2:
        issues.append(ConfigIssue("TDRP-V1", "At least two impact levels are required."))
    if not config.periods:
        issues.append(ConfigIssue("TDRP-V1", "At least one assessment period is required."))
    if len(config.classes) < 2:
        issues.append(ConfigIssue("TDRP-V1", "At least two criticality classes are required."))
    return issues


def _duplicates(values) -> list:
    return sorted(value for value, count in Counter(values).items() if count > 1)


def _v2_codes_and_durations(config: EngineConfig) -> list[ConfigIssue]:
    issues = []
    for kind, codes in (
        ("dimension", [d.code for d in config.dimensions]),
        ("period", [p.code for p in config.periods]),
        ("criticality class", [c.code for c in config.classes]),
    ):
        for code in _duplicates(codes):
            issues.append(ConfigIssue("TDRP-V2", f"Duplicate {kind} code.", code))
    for order in _duplicates([c.order for c in config.classes]):
        issues.append(ConfigIssue("TDRP-V2", "Duplicate criticality class order.", str(order)))
    for period in config.periods:
        if period.duration_minutes <= 0:
            issues.append(ConfigIssue("TDRP-V2", "Period duration must be positive.", period.code))
    for duration in _duplicates([p.duration_minutes for p in config.periods]):
        issues.append(
            ConfigIssue("TDRP-V2", "Period durations must be distinct.", f"{duration} min")
        )
    return issues


def _v3_thresholds(config: EngineConfig) -> list[ConfigIssue]:
    issues = []
    valid = range(1, config.level_count + 1)
    if config.global_threshold not in valid:
        issues.append(
            ConfigIssue("TDRP-V3", "Global threshold must be within the level scale.", "global")
        )
    for dimension in config.dimensions:
        if dimension.threshold_override is not None and dimension.threshold_override not in valid:
            issues.append(
                ConfigIssue(
                    "TDRP-V3", "Threshold override must be within the level scale.", dimension.code
                )
            )
    return issues


def _v4_rto_shorter_than_period(config: EngineConfig) -> list[ConfigIssue]:
    return [
        ConfigIssue("TDRP-V4", "RTO must be positive and shorter than the period.", p.code)
        for p in config.periods
        if p.duration_minutes > 0 and not 0 < p.rto_minutes < p.duration_minutes
    ]


def _v5_rto_non_decreasing(config: EngineConfig) -> list[ConfigIssue]:
    ordered = config.ordered_periods
    return [
        ConfigIssue("TDRP-V5", "RTO must not decrease for a longer period.", later.code)
        for earlier, later in zip(ordered, ordered[1:], strict=False)
        if later.rto_minutes < earlier.rto_minutes
    ]


def _v6_criticality_bounds(config: EngineConfig) -> list[ConfigIssue]:
    classes = config.ordered_classes
    if len(classes) < 2:
        return []  # reported by V1
    issues = []
    unbounded = [c for c in classes if c.mtpd_upper_bound_minutes is None]
    if len(unbounded) != 1 or classes[-1].mtpd_upper_bound_minutes is not None:
        issues.append(
            ConfigIssue(
                "TDRP-V6",
                "Exactly one criticality class, the last, must have no MTPD bound.",
                classes[-1].code,
            )
        )
        return issues
    bounded = classes[:-1]
    for earlier, later in zip(bounded, bounded[1:], strict=False):
        if later.mtpd_upper_bound_minutes <= earlier.mtpd_upper_bound_minutes:
            issues.append(
                ConfigIssue("TDRP-V6", "MTPD bounds must increase with class order.", later.code)
            )
    if config.periods:
        longest = max(p.duration_minutes for p in config.periods)
        if longest > bounded[-1].mtpd_upper_bound_minutes:
            issues.append(
                ConfigIssue(
                    "TDRP-V6",
                    "Every period must fall within a bounded criticality class.",
                    bounded[-1].code,
                )
            )
    return issues

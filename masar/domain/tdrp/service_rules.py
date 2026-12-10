"""Per-service rules TDRP-01..08.

Each rule is a small function named after its rule ID so code, tests and the specification
(docs/02-analysis/tdrp-rules-specification.md) can be read side by side.
"""

from __future__ import annotations

from datetime import date

from .models import (
    EngineConfig,
    InvalidInputError,
    Period,
    PeriodImpact,
    ServiceInput,
    ServiceOutcome,
    ServiceStatus,
    WarningCode,
)


def evaluate_service(config: EngineConfig, service: ServiceInput, today: date) -> ServiceOutcome:
    """Evaluate one service against a validated configuration. Ranking and dependency warnings
    are applied later by ``rank_services`` and ``evaluate``."""
    warnings: set[WarningCode] = set()
    if not service.has_owner:
        warnings.add(WarningCode.NO_OWNER)

    # TDRP-01: no approved assessment.
    if service.cells is None:
        return _outcome(service, ServiceStatus.NOT_ASSESSED, warnings)

    _check_levels(config, service)

    # TDRP-02: completeness — never substitute a default for a missing cell.
    missing = _tdrp_02_missing_cells(config, service)
    if missing:
        return _outcome(service, ServiceStatus.INCOMPLETE, warnings, missing_cells=missing)

    impacts = _tdrp_03_04_period_impacts(config, service)
    mtpd = _tdrp_05_mtpd(config, impacts)
    criticality = _tdrp_06_criticality(config, mtpd)
    status, computed_rto, effective_rto, override_invalid = _tdrp_07_rto(service, mtpd)
    warnings |= _tdrp_08_warnings(config, service, today, override_invalid)

    return _outcome(
        service,
        status,
        warnings,
        criticality_code=criticality,
        mtpd_period_code=mtpd.code if mtpd else None,
        mtpd_minutes=mtpd.duration_minutes if mtpd else None,
        computed_rto_minutes=computed_rto,
        effective_rto_minutes=effective_rto,
        period_impacts=impacts,
    )


def _outcome(service: ServiceInput, status: ServiceStatus, warnings: set[WarningCode], **values):
    ordered = tuple(code for code in WarningCode if code in warnings)
    return ServiceOutcome(
        service_id=service.service_id,
        code=service.code,
        status=status,
        override_rto_minutes=service.override_rto_minutes,
        warnings=ordered,
        **values,
    )


def _check_levels(config: EngineConfig, service: ServiceInput) -> None:
    """Levels outside the scale are a data-integrity error, never silently clamped."""
    periods = {p.code for p in config.periods}
    dimensions = set(config.dimension_codes)
    for (period_code, dimension_code), level in service.cells.items():
        if period_code in periods and dimension_code in dimensions:
            if not isinstance(level, int) or not 1 <= level <= config.level_count:
                raise InvalidInputError(
                    f"Service {service.code}: level {level!r} for period {period_code}, "
                    f"dimension {dimension_code} is outside 1..{config.level_count}."
                )


def _tdrp_02_missing_cells(config: EngineConfig, service: ServiceInput):
    return tuple(
        (period.code, dimension_code)
        for period in config.ordered_periods
        for dimension_code in config.dimension_codes
        if (period.code, dimension_code) not in service.cells
    )


def _tdrp_03_04_period_impacts(config: EngineConfig, service: ServiceInput):
    impacts = []
    for period in config.ordered_periods:
        levels = {d: service.cells[(period.code, d)] for d in config.dimension_codes}
        highest = max(levels.values())  # TDRP-03: highest-dimension rule
        determining = tuple(sorted(d for d, level in levels.items() if level == highest))
        triggering = tuple(  # TDRP-04: per-dimension thresholds
            sorted(d for d, level in levels.items() if level >= config.threshold_for(d))
        )
        impacts.append(
            PeriodImpact(
                period_code=period.code,
                level=highest,
                determining_dimensions=determining,
                unacceptable=bool(triggering),
                triggering_dimensions=triggering,
            )
        )
    return tuple(impacts)


def _tdrp_05_mtpd(config: EngineConfig, impacts) -> Period | None:
    periods = {p.code: p for p in config.periods}
    for impact in impacts:
        if impact.unacceptable:
            return periods[impact.period_code]
    return None


def _tdrp_06_criticality(config: EngineConfig, mtpd: Period | None) -> str:
    classes = config.ordered_classes
    if mtpd is None:
        return classes[-1].code  # non-time-critical class
    for cls in classes[:-1]:
        if mtpd.duration_minutes <= cls.mtpd_upper_bound_minutes:
            return cls.code
    # Unreachable for a configuration that passed TDRP-V6.
    raise InvalidInputError(f"No criticality class covers MTPD {mtpd.code}.")


def _tdrp_07_rto(service: ServiceInput, mtpd: Period | None):
    """Return (status, computed RTO, effective RTO, override_invalid)."""
    override = service.override_rto_minutes
    computed = mtpd.rto_minutes if mtpd else None
    base_status = ServiceStatus.COMPUTED if mtpd else ServiceStatus.THRESHOLD_NOT_REACHED
    if override is None:
        return base_status, computed, computed, False
    limit_ok = mtpd is None or override < mtpd.duration_minutes
    if override > 0 and limit_ok:
        return ServiceStatus.OVERRIDDEN, computed, override, False
    return base_status, computed, computed, True


def _tdrp_08_warnings(
    config: EngineConfig, service: ServiceInput, today: date, override_invalid: bool
) -> set[WarningCode]:
    warnings = set()
    periods = config.ordered_periods
    for dimension_code in config.dimension_codes:
        levels = [service.cells[(p.code, dimension_code)] for p in periods]
        if any(later < earlier for earlier, later in zip(levels, levels[1:], strict=False)):
            warnings.add(WarningCode.NON_MONOTONIC)
            break
    if service.review_due is not None and today > service.review_due:
        warnings.add(WarningCode.REVIEW_OVERDUE)
    if override_invalid:
        warnings.add(WarningCode.OVERRIDE_INVALID)
    return warnings

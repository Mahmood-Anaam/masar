"""Technical systems TDRP-20..23 (shared-system rule)."""

from __future__ import annotations

from collections.abc import Sequence

from .models import EngineConfig, LinkInput, ServiceOutcome, SystemInput, SystemOutcome

_LAST = float("inf")


def evaluate_systems(
    config: EngineConfig,
    systems: Sequence[SystemInput],
    links: Sequence[LinkInput],
    outcomes: Sequence[ServiceOutcome],
) -> tuple[tuple[SystemOutcome, ...], tuple[LinkInput, ...]]:
    """Return (system outcomes in TDRP-23 order, links that reference unknown IDs)."""
    services_by_id = {o.service_id: o for o in outcomes}
    system_ids = {s.system_id for s in systems}
    class_order = {c.code: index for index, c in enumerate(config.ordered_classes)}

    supported: dict[int, dict[str, ServiceOutcome]] = {s.system_id: {} for s in systems}
    unknown: list[LinkInput] = []
    for link in links:
        if link.service_id not in services_by_id or link.system_id not in system_ids:
            unknown.append(link)
            continue
        outcome = services_by_id[link.service_id]
        if outcome.is_ranked:  # TDRP-20: only ranked services classify systems
            supported[link.system_id][outcome.code] = outcome

    results = [
        _evaluate_one(system, supported[system.system_id], class_order) for system in systems
    ]
    results.sort(key=lambda s: _order_key(s, class_order))
    return tuple(results), tuple(unknown)


def _evaluate_one(
    system: SystemInput, services: dict[str, ServiceOutcome], class_order: dict[str, int]
) -> SystemOutcome:
    if not services:
        return SystemOutcome(system.system_id, system.code, None, None)  # UNCLASSIFIED

    # TDRP-21: the most critical class among supported services.
    best = min(class_order[o.criticality_code] for o in services.values())
    determining = tuple(
        sorted(c for c, o in services.items() if class_order[o.criticality_code] == best)
    )
    criticality = services[determining[0]].criticality_code

    # TDRP-22: shortest effective RTO among supported services.
    rtos = {
        c: o.effective_rto_minutes
        for c, o in services.items()
        if o.effective_rto_minutes is not None
    }
    required = min(rtos.values()) if rtos else None
    rto_by = tuple(sorted(c for c, rto in rtos.items() if rto == required)) if rtos else ()

    return SystemOutcome(
        system_id=system.system_id,
        code=system.code,
        criticality_code=criticality,
        required_rto_minutes=required,
        determining_services=determining,
        rto_determining_services=rto_by,
        supported_services=tuple(sorted(services)),
    )


def _order_key(system: SystemOutcome, class_order: dict[str, int]) -> tuple:
    """TDRP-23: class (unclassified last), required RTO, supported count desc, code."""
    return (
        class_order[system.criticality_code] if system.criticality_code else _LAST,
        system.required_rto_minutes if system.required_rto_minutes is not None else _LAST,
        -len(system.supported_services),
        system.code,
    )

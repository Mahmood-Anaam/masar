"""Engine entry point: validate, evaluate services, rank, evaluate systems, fingerprint."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict, replace
from datetime import date

from .dependencies import evaluate_systems
from .models import (
    EngineConfig,
    EngineResult,
    InvalidConfigError,
    InvalidInputError,
    LinkInput,
    ServiceInput,
    ServiceOutcome,
    SystemInput,
    WarningCode,
)
from .ranking import rank_services
from .service_rules import evaluate_service
from .validation import validate_config


def evaluate(
    config: EngineConfig,
    services: Sequence[ServiceInput],
    *,
    today: date,
    systems: Sequence[SystemInput] = (),
    links: Sequence[LinkInput] | None = None,
) -> EngineResult:
    """Run the complete TDRP evaluation.

    ``links=None`` means dependency information is not available: technical systems are not
    evaluated and ``NO_DEPENDENCIES`` is not reported. Raises ``InvalidConfigError`` for an
    invalid configuration and ``InvalidInputError`` for inconsistent inputs; never returns a
    partial result.
    """
    issues = validate_config(config)
    if issues:
        raise InvalidConfigError(issues)
    _check_unique(services, systems)
    if systems and links is None:
        raise InvalidInputError("Technical systems were given without their links.")

    outcomes = [evaluate_service(config, service, today) for service in services]
    if links is not None:
        known_systems = {s.system_id for s in systems}
        confirmed = [link for link in links if link.system_id in known_systems]
        outcomes = _add_no_dependencies(outcomes, confirmed)
    ranked = rank_services(config, outcomes)

    system_results: tuple = ()
    unknown: tuple = ()
    if links is not None:
        system_results, unknown = evaluate_systems(config, systems, links, ranked)

    return EngineResult(
        config_version=config.version,
        evaluated_on=today,
        services=ranked,
        systems=system_results,
        unknown_links=unknown,
        fingerprint=fingerprint(config, services, systems, links, today),
    )


def _check_unique(services: Sequence[ServiceInput], systems: Sequence[SystemInput]) -> None:
    for kind, values in (
        ("service code", [s.code for s in services]),
        ("service id", [s.service_id for s in services]),
        ("system code", [s.code for s in systems]),
        ("system id", [s.system_id for s in systems]),
    ):
        duplicates = sorted(str(v) for v, n in Counter(values).items() if n > 1)
        if duplicates:
            raise InvalidInputError(f"Duplicate {kind}: {', '.join(duplicates)}.")


def _add_no_dependencies(
    outcomes: list[ServiceOutcome], links: Sequence[LinkInput]
) -> list[ServiceOutcome]:
    linked = {link.service_id for link in links}
    result = []
    for outcome in outcomes:
        if outcome.is_ranked and outcome.service_id not in linked:
            warnings = set(outcome.warnings) | {WarningCode.NO_DEPENDENCIES}
            outcome = replace(outcome, warnings=tuple(w for w in WarningCode if w in warnings))
        result.append(outcome)
    return result


def fingerprint(
    config: EngineConfig,
    services: Sequence[ServiceInput],
    systems: Sequence[SystemInput],
    links: Sequence[LinkInput] | None,
    today: date,
) -> str:
    """SHA-256 of a canonical JSON form of every input; independent of input order."""
    payload = {
        "config": {
            "version": config.version,
            "level_count": config.level_count,
            "global_threshold": config.global_threshold,
            "dimensions": sorted((asdict(d) for d in config.dimensions), key=lambda d: d["code"]),
            "periods": sorted((asdict(p) for p in config.periods), key=lambda p: p["code"]),
            "classes": sorted((asdict(c) for c in config.classes), key=lambda c: c["code"]),
        },
        "services": sorted(
            (
                {
                    "id": s.service_id,
                    "code": s.code,
                    "cells": None
                    if s.cells is None
                    else sorted([p, d, level] for (p, d), level in s.cells.items()),
                    "override": s.override_rto_minutes,
                    "has_owner": s.has_owner,
                    "review_due": s.review_due.isoformat() if s.review_due else None,
                }
                for s in services
            ),
            key=lambda s: s["code"],
        ),
        "systems": sorted([s.system_id, s.code] for s in systems),
        "links": None if links is None else sorted({(ln.service_id, ln.system_id) for ln in links}),
        "today": today.isoformat(),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

"""JSON-safe, language-neutral representation of results (stored with snapshots, TDRP-30).

Values are codes and numbers; user-facing wording is rendered later in the viewer's language.
"""

from __future__ import annotations

from dataclasses import asdict

from .models import EngineResult, ServiceOutcome, SystemOutcome


def _jsonable(value):
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    return value  # StrEnum values are str subclasses and serialize as plain strings


def outcome_to_dict(outcome: ServiceOutcome) -> dict:
    data = _jsonable(asdict(outcome))
    data["status"] = str(outcome.status)
    data["warnings"] = [str(w) for w in outcome.warnings]
    return data


def system_to_dict(system: SystemOutcome) -> dict:
    return _jsonable(asdict(system))


def result_to_dict(result: EngineResult) -> dict:
    return {
        "config_version": result.config_version,
        "evaluated_on": result.evaluated_on.isoformat(),
        "fingerprint": result.fingerprint,
        "services": [outcome_to_dict(o) for o in result.services],
        "systems": [system_to_dict(s) for s in result.systems],
        "unknown_links": [_jsonable(asdict(link)) for link in result.unknown_links],
    }

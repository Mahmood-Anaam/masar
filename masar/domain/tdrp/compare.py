"""Field-level comparison of two results (TDRP-40).

Cause categories (configuration, assessment, override, links, service) need records the
domain does not hold; the prioritization application assigns them (milestone M7).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .models import EngineResult, ServiceOutcome, SystemOutcome

SERVICE_FIELDS = (
    "status",
    "criticality_code",
    "mtpd_period_code",
    "effective_rto_minutes",
    "rank",
    "warnings",
)
SYSTEM_FIELDS = ("criticality_code", "required_rto_minutes")

ChangeKind = Literal["added", "removed", "changed"]


@dataclass(frozen=True, slots=True)
class ServiceChange:
    code: str
    kind: ChangeKind
    changed_fields: tuple[str, ...]
    before: ServiceOutcome | None
    after: ServiceOutcome | None


@dataclass(frozen=True, slots=True)
class SystemChange:
    code: str
    kind: ChangeKind
    changed_fields: tuple[str, ...]
    before: SystemOutcome | None
    after: SystemOutcome | None


@dataclass(frozen=True, slots=True)
class Comparison:
    services: tuple[ServiceChange, ...]
    systems: tuple[SystemChange, ...]

    @property
    def is_empty(self) -> bool:
        return not self.services and not self.systems


def compare(old: EngineResult, new: EngineResult) -> Comparison:
    return Comparison(
        services=_diff(old.services, new.services, SERVICE_FIELDS, ServiceChange),
        systems=_diff(old.systems, new.systems, SYSTEM_FIELDS, SystemChange),
    )


def _diff(before_items, after_items, fields, change_type):
    before = {item.code: item for item in before_items}
    after = {item.code: item for item in after_items}
    changes = []
    for code in sorted(before.keys() | after.keys()):
        old, new = before.get(code), after.get(code)
        if old is None:
            changes.append(change_type(code, "added", (), None, new))
        elif new is None:
            changes.append(change_type(code, "removed", (), old, None))
        else:
            changed = tuple(f for f in fields if getattr(old, f) != getattr(new, f))
            if changed:
                changes.append(change_type(code, "changed", changed, old, new))
    return tuple(changes)

"""Data model of the TDRP engine.

Everything here is immutable. Durations are integer minutes; impact levels are ordinals
``1..level_count``. Codes (dimension, period, class, service, system) are the stable keys
used across configuration versions.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class ServiceStatus(StrEnum):
    """Outcome status of a service (TDRP-08)."""

    NOT_ASSESSED = "NOT_ASSESSED"
    INCOMPLETE = "INCOMPLETE"
    COMPUTED = "COMPUTED"
    OVERRIDDEN = "OVERRIDDEN"
    THRESHOLD_NOT_REACHED = "THRESHOLD_NOT_REACHED"


RANKED_STATUSES = frozenset(
    {ServiceStatus.COMPUTED, ServiceStatus.OVERRIDDEN, ServiceStatus.THRESHOLD_NOT_REACHED}
)


class WarningCode(StrEnum):
    """Data-quality warnings; they never block computation (TDRP-08). Declaration order is the
    order in which warnings are reported."""

    NON_MONOTONIC = "NON_MONOTONIC"
    REVIEW_OVERDUE = "REVIEW_OVERDUE"
    NO_OWNER = "NO_OWNER"
    NO_DEPENDENCIES = "NO_DEPENDENCIES"
    OVERRIDE_INVALID = "OVERRIDE_INVALID"


# --- Errors -------------------------------------------------------------------------------


class TdrpError(Exception):
    """Base class for engine errors."""


class InvalidInputError(TdrpError):
    """Inputs violate the engine's contract (e.g. a level outside the scale)."""


class InvalidConfigError(TdrpError):
    """The configuration fails validation; carries every issue found."""

    def __init__(self, issues: tuple[ConfigIssue, ...]):
        self.issues = issues
        super().__init__("; ".join(f"{i.rule} {i.subject}: {i.message}" for i in issues))


# --- Configuration ------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Dimension:
    code: str
    threshold_override: int | None = None


@dataclass(frozen=True, slots=True)
class Period:
    code: str
    duration_minutes: int
    rto_minutes: int


@dataclass(frozen=True, slots=True)
class CriticalityClass:
    code: str
    order: int
    mtpd_upper_bound_minutes: int | None  # None: the final non-time-critical class


@dataclass(frozen=True, slots=True)
class ConfigIssue:
    rule: str  # e.g. "TDRP-V4"
    message: str
    subject: str = ""


@dataclass(frozen=True, slots=True)
class EngineConfig:
    level_count: int
    global_threshold: int
    dimensions: tuple[Dimension, ...]
    periods: tuple[Period, ...]
    classes: tuple[CriticalityClass, ...]
    version: int | None = None

    def threshold_for(self, dimension_code: str) -> int:
        for dimension in self.dimensions:
            if dimension.code == dimension_code and dimension.threshold_override is not None:
                return dimension.threshold_override
        return self.global_threshold

    @property
    def ordered_periods(self) -> tuple[Period, ...]:
        return tuple(sorted(self.periods, key=lambda p: (p.duration_minutes, p.code)))

    @property
    def ordered_classes(self) -> tuple[CriticalityClass, ...]:
        return tuple(sorted(self.classes, key=lambda c: (c.order, c.code)))

    @property
    def dimension_codes(self) -> tuple[str, ...]:
        return tuple(d.code for d in self.dimensions)


# --- Inputs -------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ServiceInput:
    service_id: int
    code: str
    cells: Mapping[tuple[str, str], int] | None  # (period_code, dimension_code) -> level
    override_rto_minutes: int | None = None
    has_owner: bool = True
    review_due: date | None = None


@dataclass(frozen=True, slots=True)
class SystemInput:
    system_id: int
    code: str


@dataclass(frozen=True, slots=True)
class LinkInput:
    service_id: int
    system_id: int


# --- Outputs ------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class PeriodImpact:
    period_code: str
    level: int
    determining_dimensions: tuple[str, ...]  # dimensions holding the highest level (TDRP-03)
    unacceptable: bool
    triggering_dimensions: tuple[str, ...]  # dimensions at/above their threshold (TDRP-04)


@dataclass(frozen=True, slots=True)
class ServiceOutcome:
    service_id: int
    code: str
    status: ServiceStatus
    criticality_code: str | None = None
    mtpd_period_code: str | None = None
    mtpd_minutes: int | None = None
    computed_rto_minutes: int | None = None
    effective_rto_minutes: int | None = None
    override_rto_minutes: int | None = None
    warnings: tuple[WarningCode, ...] = ()
    missing_cells: tuple[tuple[str, str], ...] = ()
    period_impacts: tuple[PeriodImpact, ...] = ()
    rank: int | None = None
    tied_with: tuple[str, ...] = ()

    @property
    def is_ranked(self) -> bool:
        return self.status in RANKED_STATUSES


@dataclass(frozen=True, slots=True)
class SystemOutcome:
    system_id: int
    code: str
    criticality_code: str | None  # None: UNCLASSIFIED
    required_rto_minutes: int | None
    determining_services: tuple[str, ...] = ()
    rto_determining_services: tuple[str, ...] = ()
    supported_services: tuple[str, ...] = ()

    @property
    def is_unclassified(self) -> bool:
        return self.criticality_code is None


@dataclass(frozen=True, slots=True)
class EngineResult:
    config_version: int | None
    evaluated_on: date
    services: tuple[ServiceOutcome, ...]
    systems: tuple[SystemOutcome, ...]
    unknown_links: tuple[LinkInput, ...]
    fingerprint: str

    def service(self, code: str) -> ServiceOutcome:
        for outcome in self.services:
            if outcome.code == code:
                return outcome
        raise KeyError(code)

    def system(self, code: str) -> SystemOutcome:
        for system in self.systems:
            if system.code == code:
                return system
        raise KeyError(code)

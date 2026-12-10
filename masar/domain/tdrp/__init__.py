"""Time-Dependent Recovery Prioritization (TDRP) engine — pure Python, no Django.

Rules: docs/02-analysis/tdrp-rules-specification.md
"""

from .models import (
    ConfigIssue,
    CriticalityClass,
    Dimension,
    EngineConfig,
    EngineResult,
    InvalidConfigError,
    InvalidInputError,
    LinkInput,
    Period,
    PeriodImpact,
    ServiceInput,
    ServiceOutcome,
    ServiceStatus,
    SystemInput,
    SystemOutcome,
    TdrpError,
    WarningCode,
)
from .validation import validate_config

__all__ = [
    "ConfigIssue",
    "CriticalityClass",
    "Dimension",
    "EngineConfig",
    "EngineResult",
    "InvalidConfigError",
    "InvalidInputError",
    "LinkInput",
    "Period",
    "PeriodImpact",
    "ServiceInput",
    "ServiceOutcome",
    "ServiceStatus",
    "SystemInput",
    "SystemOutcome",
    "TdrpError",
    "WarningCode",
    "validate_config",
]

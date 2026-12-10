"""Time-Dependent Recovery Prioritization (TDRP) engine — pure Python, no Django.

Rules: docs/02-analysis/tdrp-rules-specification.md
"""

from .compare import Comparison, ServiceChange, SystemChange, compare
from .engine import evaluate, fingerprint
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
from .serialization import outcome_to_dict, result_to_dict, system_to_dict
from .validation import validate_config

__all__ = [
    "Comparison",
    "ServiceChange",
    "SystemChange",
    "compare",
    "evaluate",
    "fingerprint",
    "outcome_to_dict",
    "result_to_dict",
    "system_to_dict",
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

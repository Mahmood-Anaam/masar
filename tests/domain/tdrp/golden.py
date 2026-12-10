"""Scenario catalogue (docs/05-testing/scenario-catalogue.md) as Python data.

Expected values live in the tests, copied from the catalogue's hand-computed tables.
"""

from datetime import date

from masar.domain.tdrp import CriticalityClass, Dimension, EngineConfig, Period

TODAY = date(2026, 12, 10)

GC1 = EngineConfig(
    level_count=5,
    global_threshold=4,
    dimensions=(
        Dimension("SVC"),
        Dimension("FIN"),
        Dimension("LEG", threshold_override=3),
        Dimension("REP"),
        Dimension("HS"),
    ),
    periods=(
        Period("H4", 240, 120),
        Period("D1", 1440, 720),
        Period("D3", 4320, 2880),
        Period("W1", 10080, 5760),
        Period("M1", 43200, 20160),
    ),
    classes=(
        CriticalityClass("CRIT", 1, 240),
        CriticalityClass("HIGH", 2, 1440),
        CriticalityClass("MED", 3, 4320),
        CriticalityClass("LOW", 4, 43200),
        CriticalityClass("NTC", 5, None),
    ),
    version=1,
)

PERIOD_CODES = ("H4", "D1", "D3", "W1", "M1")


def grid(**levels_by_dimension: tuple[int, ...]) -> dict[tuple[str, str], int]:
    """Build assessment cells from per-dimension level sequences across PERIOD_CODES."""
    cells = {}
    for dimension, levels in levels_by_dimension.items():
        assert len(levels) == len(PERIOD_CODES)
        for period, level in zip(PERIOD_CODES, levels, strict=True):
            cells[(period, dimension)] = level
    return cells

"""Scenario catalogue (docs/05-testing/scenario-catalogue.md) as Python data.

Expected values live in the tests, copied from the catalogue's hand-computed tables.
"""

from datetime import date

from masar.domain.tdrp import (
    CriticalityClass,
    Dimension,
    EngineConfig,
    LinkInput,
    Period,
    ServiceInput,
    SystemInput,
)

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


ONES = (1, 1, 1, 1, 1)

# Catalogue §2. Service IDs are the numeric part of the code.
_S09_CELLS = grid(SVC=(1, 2, 2, 3, 3), FIN=(1, 1, 2, 2, 2), LEG=ONES, REP=(1, 1, 2, 2, 2), HS=ONES)
del _S09_CELLS[("M1", "REP")]

SERVICES = {
    s.code: s
    for s in (
        ServiceInput(
            1,
            "S01",
            grid(
                SVC=(3, 4, 5, 5, 5),
                FIN=(2, 3, 4, 4, 5),
                LEG=(3, 3, 4, 4, 4),
                REP=(2, 3, 4, 5, 5),
                HS=ONES,
            ),
        ),
        ServiceInput(
            2,
            "S02",
            grid(
                SVC=(2, 3, 4, 4, 5),
                FIN=(3, 5, 5, 5, 5),
                LEG=(1, 2, 2, 2, 2),
                REP=(2, 3, 3, 4, 4),
                HS=ONES,
            ),
        ),
        ServiceInput(
            3,
            "S03",
            grid(
                SVC=(1, 2, 3, 4, 4),
                FIN=(1, 1, 2, 2, 3),
                LEG=(1, 1, 2, 2, 2),
                REP=(1, 1, 2, 3, 3),
                HS=ONES,
            ),
        ),
        ServiceInput(
            4, "S04", grid(SVC=(1, 1, 2, 2, 2), FIN=ONES, LEG=ONES, REP=(1, 1, 2, 2, 2), HS=ONES)
        ),
        ServiceInput(
            5,
            "S05",
            grid(
                SVC=(2, 4, 4, 5, 5),
                FIN=(1, 2, 2, 3, 3),
                LEG=(1, 1, 2, 2, 2),
                REP=(2, 3, 3, 3, 4),
                HS=ONES,
            ),
        ),
        ServiceInput(
            6,
            "S06",
            grid(
                SVC=(2, 3, 4, 4, 4),
                FIN=(1, 2, 3, 3, 3),
                LEG=(1, 2, 2, 3, 3),
                REP=(1, 2, 2, 2, 3),
                HS=ONES,
            ),
            override_rto_minutes=1440,
        ),
        ServiceInput(
            7,
            "S07",
            grid(
                SVC=(1, 2, 2, 3, 3),
                FIN=(3, 4, 4, 5, 5),
                LEG=(1, 1, 1, 2, 2),
                REP=(1, 1, 2, 2, 2),
                HS=ONES,
            ),
            override_rto_minutes=2000,
        ),
        ServiceInput(
            8,
            "S08",
            grid(SVC=(2, 3, 3, 3, 3), FIN=ONES, LEG=ONES, REP=(2, 2, 2, 2, 2), HS=(4, 3, 3, 3, 3)),
        ),
        ServiceInput(9, "S09", _S09_CELLS),
        ServiceInput(10, "S10", None),
        ServiceInput(
            12,
            "S12",
            grid(SVC=(1, 2, 3, 3, 4), FIN=(1, 1, 1, 1, 2), LEG=ONES, REP=(1, 1, 1, 2, 2), HS=ONES),
            has_owner=False,
            review_due=date(2026, 1, 1),
        ),
        ServiceInput(
            13,
            "S13",
            grid(SVC=(1, 1, 1, 2, 2), FIN=ONES, LEG=(1, 1, 1, 1, 2), REP=ONES, HS=ONES),
            override_rto_minutes=10080,
        ),
    )
}


# Catalogue §4. System IDs are the numeric part of the code.
SYSTEMS = tuple(SystemInput(i, f"T0{i}") for i in range(1, 6))

_LINKED = {
    1: ("S01", "S02", "S03", "S05", "S06", "S07", "S08", "S12", "S13"),
    2: ("S02", "S07"),
    3: ("S03", "S06"),
    4: ("S09", "S10"),
    5: (),
}
LINKS = tuple(
    LinkInput(SERVICES[code].service_id, system_id)
    for system_id, codes in _LINKED.items()
    for code in codes
)

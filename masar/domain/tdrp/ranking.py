"""Relative priority TDRP-10..12.

The rank is relative decision support, not an executable recovery schedule (TDRP-13).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from itertools import groupby

from .models import EngineConfig, ServiceOutcome

_LAST = float("inf")


def _sort_key(class_order: dict[str, int], outcome: ServiceOutcome) -> tuple:
    """TDRP-11: class order, effective RTO, MTPD — missing values sort last."""
    return (
        class_order[outcome.criticality_code],
        outcome.effective_rto_minutes if outcome.effective_rto_minutes is not None else _LAST,
        outcome.mtpd_minutes if outcome.mtpd_minutes is not None else _LAST,
    )


def rank_services(
    config: EngineConfig, outcomes: Sequence[ServiceOutcome]
) -> tuple[ServiceOutcome, ...]:
    """Return all outcomes: ranked ones in rank order (by code inside a tie), then unranked
    ones by code. Ranking is dense and ties stay visible (TDRP-12)."""
    class_order = {c.code: index for index, c in enumerate(config.ordered_classes)}
    rankable = [o for o in outcomes if o.is_ranked]  # TDRP-10
    unranked = sorted((o for o in outcomes if not o.is_ranked), key=lambda o: o.code)

    def key(o):
        return _sort_key(class_order, o)

    result: list[ServiceOutcome] = []
    for rank, (_, group) in enumerate(groupby(sorted(rankable, key=key), key=key), start=1):
        members = sorted(group, key=lambda o: o.code)
        codes = [m.code for m in members]
        for member in members:
            tied = tuple(c for c in codes if c != member.code)
            result.append(replace(member, rank=rank, tied_with=tied))
    return (*result, *unranked)

"""Relative priority TDRP-10..12 — catalogue §3 rank column."""

import random
from dataclasses import replace

from masar.domain.tdrp.ranking import rank_services
from masar.domain.tdrp.service_rules import evaluate_service

from .golden import GC1, SERVICES, TODAY

EXPECTED_RANKS = {
    "S01": 1, "S08": 1, "S02": 2, "S05": 2, "S07": 2,
    "S06": 3, "S03": 4, "S12": 5, "S13": 6, "S04": 7,
}  # fmt: skip


def ranked(services=None):
    services = services if services is not None else list(SERVICES.values())
    return rank_services(GC1, [evaluate_service(GC1, s, TODAY) for s in services])


def test_catalogue_ranks():
    result = {o.code: o.rank for o in ranked()}
    assert result == {**EXPECTED_RANKS, "S09": None, "S10": None}


def test_output_order_ranked_then_unranked_by_code():
    codes = [o.code for o in ranked()]
    assert codes == [
        "S01", "S08", "S02", "S05", "S07", "S06", "S03", "S12", "S13", "S04", "S09", "S10",
    ]  # fmt: skip


def test_ties_list_other_members():
    by_code = {o.code: o for o in ranked()}
    assert by_code["S02"].tied_with == ("S05", "S07")
    assert by_code["S07"].tied_with == ("S02", "S05")
    assert by_code["S01"].tied_with == ("S08",)
    assert by_code["S06"].tied_with == ()
    assert by_code["S09"].tied_with == ()


def test_class_precedes_rto():
    by_code = {o.code: o for o in ranked()}
    assert by_code["S07"].rank < by_code["S06"].rank < by_code["S03"].rank
    assert by_code["S06"].effective_rto_minutes < by_code["S03"].effective_rto_minutes


def test_rto_none_sorts_last_within_class():
    by_code = {o.code: o for o in ranked()}
    assert by_code["S13"].rank < by_code["S04"].rank


def test_mtpd_breaks_ties_when_class_and_rto_are_equal():
    # S03 (MTPD W1) and S12 (MTPD M1) are both LOW; equal overrides leave MTPD to decide.
    s03 = replace(SERVICES["S03"], override_rto_minutes=5000)
    s12 = replace(SERVICES["S12"], override_rto_minutes=5000)
    outcomes = ranked([s12, s03])
    assert [(o.code, o.rank) for o in outcomes] == [("S03", 1), ("S12", 2)]
    assert outcomes[0].tied_with == ()


def test_order_is_deterministic():
    services = list(SERVICES.values())
    random.Random(7).shuffle(services)
    assert ranked(services) == ranked()


def test_empty_input_returns_empty_tuple():
    assert rank_services(GC1, []) == ()

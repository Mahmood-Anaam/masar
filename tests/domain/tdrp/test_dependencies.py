"""Technical systems TDRP-20..23 — catalogue §4."""

import pytest

from masar.domain.tdrp import LinkInput, SystemInput
from masar.domain.tdrp.dependencies import evaluate_systems
from masar.domain.tdrp.ranking import rank_services
from masar.domain.tdrp.service_rules import evaluate_service

from .golden import GC1, LINKS, SERVICES, SYSTEMS, TODAY

OUTCOMES = rank_services(GC1, [evaluate_service(GC1, s, TODAY) for s in SERVICES.values()])


def run(systems=SYSTEMS, links=LINKS):
    return evaluate_systems(GC1, systems, links, OUTCOMES)


@pytest.mark.parametrize(
    ("code", "cls", "determining", "rto", "rto_by"),
    [
        ("T01", "CRIT", ("S01", "S08"), 120, ("S01", "S08")),
        ("T02", "HIGH", ("S02", "S07"), 720, ("S02", "S07")),
        ("T03", "MED", ("S06",), 1440, ("S06",)),
        ("T04", None, (), None, ()),
        ("T05", None, (), None, ()),
    ],
)
def test_catalogue_systems(code, cls, determining, rto, rto_by):
    system = {s.code: s for s in run()[0]}[code]
    assert system.criticality_code == cls
    assert system.determining_services == determining
    assert system.required_rto_minutes == rto
    assert system.rto_determining_services == rto_by
    assert system.is_unclassified is (cls is None)


def test_systems_are_ordered_tdrp_23():
    assert [s.code for s in run()[0]] == ["T01", "T02", "T03", "T04", "T05"]


def test_supported_services_are_ranked_linked_services():
    by_code = {s.code: s for s in run()[0]}
    assert by_code["T03"].supported_services == ("S03", "S06")
    assert by_code["T01"].supported_services == (
        "S01", "S02", "S03", "S05", "S06", "S07", "S08", "S12", "S13",
    )  # fmt: skip


def test_unranked_services_do_not_classify_systems():
    t04 = {s.code: s for s in run()[0]}["T04"]
    assert t04.supported_services == ()
    assert t04.is_unclassified


def test_system_without_links_is_unclassified():
    assert {s.code: s for s in run()[0]}["T05"].is_unclassified


def test_links_to_unknown_ids_are_reported():
    bad = (LinkInput(999, 1), LinkInput(1, 999))
    systems, unknown = run(links=(*LINKS, *bad))
    assert unknown == bad
    assert {s.code: s for s in systems}["T01"].criticality_code == "CRIT"


def test_duplicate_links_count_once():
    systems, unknown = run(links=(*LINKS, LinkInput(2, 2), LinkInput(2, 2)))
    assert {s.code: s for s in systems}["T02"].supported_services == ("S02", "S07")
    assert unknown == ()


def test_ordering_tie_breaks_on_supported_count_then_code():
    systems = (SystemInput(21, "B"), SystemInput(22, "A"), SystemInput(23, "C"))
    links = (
        LinkInput(2, 21), LinkInput(7, 21),  # B: HIGH, 720, two services
        LinkInput(2, 22),                    # A: HIGH, 720, one service
        LinkInput(5, 23),                    # C: HIGH, 720, one service
    )  # fmt: skip
    assert [s.code for s in run(systems, links)[0]] == ["B", "A", "C"]


def test_no_systems_returns_empty():
    assert run(systems=(), links=()) == ((), ())

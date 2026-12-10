"""Field-level comparison of two results (TDRP-40)."""

from dataclasses import replace

from masar.domain.tdrp import compare, evaluate

from .golden import GC1, LINKS, SERVICES, SYSTEMS, TODAY


def run(config=GC1, services=None, systems=SYSTEMS, links=LINKS):
    services = services if services is not None else tuple(SERVICES.values())
    return evaluate(config, services, today=TODAY, systems=systems, links=links)


def test_compare_identical_results_is_empty():
    comparison = compare(run(), run())
    assert comparison.services == ()
    assert comparison.systems == ()
    assert comparison.is_empty


def test_compare_detects_rank_and_class_changes():
    dims = tuple(
        replace(d, threshold_override=None) if d.code == "LEG" else d for d in GC1.dimensions
    )
    comparison = compare(run(), run(config=replace(GC1, dimensions=dims, version=2)))
    changes = {c.code: c for c in comparison.services}
    assert set(changes) == {"S01"}
    s01 = changes["S01"]
    assert s01.kind == "changed"
    assert s01.changed_fields == (
        "criticality_code", "mtpd_period_code", "effective_rto_minutes", "rank",
    )  # fmt: skip
    assert s01.before.criticality_code == "CRIT"
    assert s01.after.criticality_code == "HIGH"
    assert s01.after.rank == 2
    # T01 is still CRIT through S08; its determining services change but not its class/RTO.
    assert {c.code for c in comparison.systems} == set()


def test_compare_reports_added_and_removed_services():
    without_s03 = tuple(s for s in SERVICES.values() if s.code != "S03")
    comparison = compare(run(services=without_s03), run())
    s03 = next(c for c in comparison.services if c.code == "S03")
    assert s03.kind == "added"
    assert s03.before is None and s03.after.code == "S03"
    reverse = next(c for c in compare(run(), run(services=without_s03)).services if c.code == "S03")
    assert reverse.kind == "removed"


def test_compare_reports_system_changes():
    links = tuple(link for link in LINKS if not (link.system_id == 3 and link.service_id == 6))
    comparison = compare(run(), run(links=links))
    t03 = next(c for c in comparison.systems if c.code == "T03")
    assert t03.kind == "changed"
    assert t03.changed_fields == ("criticality_code", "required_rto_minutes")

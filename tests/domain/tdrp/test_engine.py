"""evaluate(): end-to-end over the scenario catalogue (§3, §4) and input contract."""

import random
from dataclasses import replace

import pytest

from masar.domain.tdrp import (
    InvalidConfigError,
    InvalidInputError,
    ServiceStatus,
    SystemInput,
    WarningCode,
    evaluate,
    fingerprint,
)

from .golden import GC1, LINKS, SERVICES, SYSTEMS, TODAY

# Catalogue §3: code -> (status, mtpd, class, computed, effective, rank, tied_with, warnings)
EXPECTED_SERVICES = {
    "S01": ("COMPUTED", "H4", "CRIT", 120, 120, 1, ("S08",), ()),
    "S08": ("COMPUTED", "H4", "CRIT", 120, 120, 1, ("S01",), ("NON_MONOTONIC",)),
    "S02": ("COMPUTED", "D1", "HIGH", 720, 720, 2, ("S05", "S07"), ()),
    "S05": ("COMPUTED", "D1", "HIGH", 720, 720, 2, ("S02", "S07"), ()),
    "S07": ("COMPUTED", "D1", "HIGH", 720, 720, 2, ("S02", "S05"), ("OVERRIDE_INVALID",)),
    "S06": ("OVERRIDDEN", "D3", "MED", 2880, 1440, 3, (), ()),
    "S03": ("COMPUTED", "W1", "LOW", 5760, 5760, 4, (), ()),
    "S12": ("COMPUTED", "M1", "LOW", 20160, 20160, 5, (), ("REVIEW_OVERDUE", "NO_OWNER")),
    "S13": ("OVERRIDDEN", None, "NTC", None, 10080, 6, (), ()),
    "S04": ("THRESHOLD_NOT_REACHED", None, "NTC", None, None, 7, (), ("NO_DEPENDENCIES",)),
    "S09": ("INCOMPLETE", None, None, None, None, None, (), ()),
    "S10": ("NOT_ASSESSED", None, None, None, None, None, (), ()),
}

# Catalogue §4: code -> (class, determining, required RTO, RTO determined by)
EXPECTED_SYSTEMS = {
    "T01": ("CRIT", ("S01", "S08"), 120, ("S01", "S08")),
    "T02": ("HIGH", ("S02", "S07"), 720, ("S02", "S07")),
    "T03": ("MED", ("S06",), 1440, ("S06",)),
    "T04": (None, (), None, ()),
    "T05": (None, (), None, ()),
}


def run(**overrides):
    kwargs = {"today": TODAY, "systems": SYSTEMS, "links": LINKS, **overrides}
    services = kwargs.pop("services", tuple(SERVICES.values()))
    config = kwargs.pop("config", GC1)
    return evaluate(config, services, **kwargs)


def test_evaluate_catalogue_end_to_end():
    result = run()
    actual = {
        o.code: (
            str(o.status), o.mtpd_period_code, o.criticality_code, o.computed_rto_minutes,
            o.effective_rto_minutes, o.rank, o.tied_with, tuple(str(w) for w in o.warnings),
        )
        for o in result.services
    }  # fmt: skip
    assert actual == EXPECTED_SERVICES
    systems = {
        s.code: (
            s.criticality_code, s.determining_services, s.required_rto_minutes,
            s.rto_determining_services,
        )
        for s in result.systems
    }  # fmt: skip
    assert systems == EXPECTED_SYSTEMS
    assert [s.code for s in result.systems] == ["T01", "T02", "T03", "T04", "T05"]
    assert result.config_version == 1
    assert result.evaluated_on == TODAY
    assert result.unknown_links == ()


def test_s09_missing_cells_end_to_end():
    assert run().service("S09").missing_cells == (("M1", "REP"),)


def test_result_lookup_helpers():
    result = run()
    assert result.service("S06").status is ServiceStatus.OVERRIDDEN
    assert result.system("T03").criticality_code == "MED"
    with pytest.raises(KeyError):
        result.service("NOPE")


def test_no_dependencies_only_when_links_given():
    result = run(links=None, systems=())
    assert WarningCode.NO_DEPENDENCIES not in result.service("S04").warnings
    assert result.systems == ()


def test_no_dependencies_not_reported_for_unranked_services():
    result = run()
    assert result.service("S10").warnings == ()


def test_systems_without_links_argument_is_rejected():
    with pytest.raises(InvalidInputError):
        run(links=None)


def test_evaluate_rejects_invalid_config():  # Review Focus 4
    bad = replace(GC1, global_threshold=9)
    with pytest.raises(InvalidConfigError) as excinfo:
        run(config=bad)
    assert {i.rule for i in excinfo.value.issues} == {"TDRP-V3"}


def test_duplicate_service_codes_raise():  # Review Focus 2
    duplicate = replace(SERVICES["S02"], service_id=200, code="S01")
    with pytest.raises(InvalidInputError, match="S01"):
        run(services=(*SERVICES.values(), duplicate))


def test_duplicate_service_ids_raise():
    duplicate = replace(SERVICES["S02"], code="S99")
    with pytest.raises(InvalidInputError):
        run(services=(*SERVICES.values(), duplicate))


def test_duplicate_system_codes_raise():
    with pytest.raises(InvalidInputError):
        run(systems=(*SYSTEMS, SystemInput(77, "T01")))


def test_fingerprint_is_stable_and_input_sensitive():
    assert run().fingerprint == run().fingerprint
    changed = replace(SERVICES["S03"], cells={**SERVICES["S03"].cells, ("H4", "SVC"): 2})
    services = tuple(changed if s.code == "S03" else s for s in SERVICES.values())
    assert run(services=services).fingerprint != run().fingerprint
    assert len(run().fingerprint) == 64


def test_fingerprint_ignores_input_order():
    services = list(SERVICES.values())
    links = list(LINKS)
    random.Random(3).shuffle(services)
    random.Random(4).shuffle(links)
    assert run(services=tuple(services), links=tuple(links)).fingerprint == run().fingerprint


def test_fingerprint_depends_on_config_and_date():
    base = fingerprint(GC1, tuple(SERVICES.values()), SYSTEMS, LINKS, TODAY)
    other_cfg = replace(GC1, global_threshold=3)
    assert fingerprint(other_cfg, tuple(SERVICES.values()), SYSTEMS, LINKS, TODAY) != base
    assert fingerprint(GC1, tuple(SERVICES.values()), SYSTEMS, None, TODAY) != base


def test_system_lookup_raises_for_unknown_code():
    with pytest.raises(KeyError):
        run().system("NOPE")


def test_link_to_unknown_system_does_not_count_as_a_dependency():
    from masar.domain.tdrp import LinkInput

    links = (*LINKS, LinkInput(SERVICES["S04"].service_id, 999))
    result = run(links=links)
    assert WarningCode.NO_DEPENDENCIES in result.service("S04").warnings
    assert result.unknown_links == (LinkInput(4, 999),)

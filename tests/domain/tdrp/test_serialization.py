"""JSON-safe representation of results (TDRP-30 storage)."""

import json

from masar.domain.tdrp import evaluate, result_to_dict

from .golden import GC1, LINKS, SERVICES, SYSTEMS, TODAY


def test_result_to_dict_is_json_serializable():
    result = evaluate(GC1, tuple(SERVICES.values()), today=TODAY, systems=SYSTEMS, links=LINKS)
    data = result_to_dict(result)
    text = json.dumps(data, ensure_ascii=False)
    assert json.loads(text) == data
    s01 = next(s for s in data["services"] if s["code"] == "S01")
    assert s01["status"] == "COMPUTED"
    assert s01["period_impacts"][0]["triggering_dimensions"] == ["LEG"]
    assert data["evaluated_on"] == "2026-12-10"
    s09 = next(s for s in data["services"] if s["code"] == "S09")
    assert s09["missing_cells"] == [["M1", "REP"]]
    assert data["systems"][0]["code"] == "T01"
    assert data["fingerprint"] == result.fingerprint

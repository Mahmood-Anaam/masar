"""Property-based invariants of the TDRP engine (Hypothesis)."""

from datetime import date

from hypothesis import given, settings
from hypothesis import strategies as st

from masar.domain.tdrp import (
    CriticalityClass,
    Dimension,
    EngineConfig,
    LinkInput,
    Period,
    ServiceInput,
    ServiceStatus,
    SystemInput,
    evaluate,
    validate_config,
)
from masar.domain.tdrp.service_rules import evaluate_service

TODAY = date(2026, 12, 10)


@st.composite
def configs(draw) -> EngineConfig:
    level_count = draw(st.integers(2, 6))
    dim_count = draw(st.integers(1, 4))
    dimensions = tuple(
        Dimension(
            f"D{i}",
            draw(st.one_of(st.none(), st.integers(1, level_count))),
        )
        for i in range(dim_count)
    )
    durations = sorted(draw(st.sets(st.integers(10, 50_000), min_size=1, max_size=5)))
    periods, previous_rto = [], 1
    for index, duration in enumerate(durations):
        rto = draw(st.integers(min(previous_rto, duration - 1), duration - 1))
        periods.append(Period(f"P{index}", duration, rto))
        previous_rto = rto
    bound_count = draw(st.integers(1, 4))
    bounds = sorted(
        draw(
            st.sets(
                st.integers(1, durations[-1]), min_size=bound_count - 1, max_size=bound_count - 1
            )
        )
    )
    bounds.append(durations[-1] + draw(st.integers(0, 1000)))
    bounds = sorted(set(bounds))
    classes = [CriticalityClass(f"K{i}", i + 1, b) for i, b in enumerate(bounds)]
    classes.append(CriticalityClass("NTC", len(classes) + 1, None))
    config = EngineConfig(
        level_count=level_count,
        global_threshold=draw(st.integers(1, level_count)),
        dimensions=dimensions,
        periods=tuple(periods),
        classes=tuple(classes),
    )
    assert validate_config(config) == ()
    return config


@st.composite
def config_and_cells(draw):
    config = draw(configs())
    cells = {
        (p.code, d.code): draw(st.integers(1, config.level_count))
        for p in config.periods
        for d in config.dimensions
    }
    return config, cells


def class_index(config, code):
    return [c.code for c in config.ordered_classes].index(code)


@given(config_and_cells(), st.data())
@settings(max_examples=200, deadline=None)
def test_raising_a_cell_never_lowers_criticality_or_lengthens_mtpd(case, data):
    config, cells = case
    key = data.draw(st.sampled_from(sorted(cells)))
    raised = {**cells, key: data.draw(st.integers(cells[key], config.level_count))}
    before = evaluate_service(config, ServiceInput(1, "A", cells), TODAY)
    after = evaluate_service(config, ServiceInput(1, "A", raised), TODAY)
    assert class_index(config, after.criticality_code) <= class_index(
        config, before.criticality_code
    )
    if before.mtpd_minutes is not None:
        assert after.mtpd_minutes is not None
        assert after.mtpd_minutes <= before.mtpd_minutes


@given(config_and_cells(), st.one_of(st.none(), st.integers(-10, 60_000)))
@settings(max_examples=200, deadline=None)
def test_effective_rto_is_shorter_than_mtpd(case, override):
    config, cells = case
    outcome = evaluate_service(config, ServiceInput(1, "A", cells, override), TODAY)
    if outcome.status is ServiceStatus.THRESHOLD_NOT_REACHED:
        assert outcome.effective_rto_minutes is None
    elif outcome.mtpd_minutes is not None:
        assert 0 < outcome.effective_rto_minutes < outcome.mtpd_minutes


@st.composite
def portfolios(draw):
    config = draw(configs())
    count = draw(st.integers(1, 8))
    services = tuple(
        ServiceInput(
            i,
            f"S{i}",
            {
                (p.code, d.code): draw(st.integers(1, config.level_count))
                for p in config.periods
                for d in config.dimensions
            },
        )
        for i in range(count)
    )
    systems = tuple(SystemInput(i, f"T{i}") for i in range(draw(st.integers(0, 3))))
    links = tuple(
        LinkInput(s.service_id, t.system_id)
        for s in services
        for t in systems
        if draw(st.booleans())
    )
    return config, services, systems, links


@given(portfolios())
@settings(max_examples=150, deadline=None)
def test_system_is_at_least_as_critical_as_each_supported_service(case):
    config, services, systems, links = case
    result = evaluate(config, services, today=TODAY, systems=systems, links=links)
    for system in result.systems:
        for code in system.supported_services:
            service = result.service(code)
            assert class_index(config, system.criticality_code) <= class_index(
                config, service.criticality_code
            )


@given(portfolios())
@settings(max_examples=150, deadline=None)
def test_evaluation_is_deterministic(case):
    config, services, systems, links = case
    first = evaluate(config, services, today=TODAY, systems=systems, links=links)
    second = evaluate(config, tuple(reversed(services)), today=TODAY, systems=systems, links=links)
    assert first == second


@given(portfolios())
@settings(max_examples=150, deadline=None)
def test_ranks_are_dense_and_start_at_one(case):
    config, services, systems, links = case
    result = evaluate(config, services, today=TODAY, systems=systems, links=links)
    ranks = sorted({o.rank for o in result.services if o.rank is not None})
    assert ranks == list(range(1, len(ranks) + 1))


@given(portfolios())
@settings(max_examples=100, deadline=None)
def test_ties_are_symmetric(case):
    config, services, systems, links = case
    result = evaluate(config, services, today=TODAY, systems=systems, links=links)
    for outcome in result.services:
        for other in outcome.tied_with:
            assert outcome.code in result.service(other).tied_with
            assert result.service(other).rank == outcome.rank

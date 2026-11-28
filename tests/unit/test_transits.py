from __future__ import annotations

from datetime import datetime, timezone
from dataclasses import replace

import pytest

import moira.transits as transits_module
from moira.constants import Body, SIGNS
from moira.stars import star_at
from moira.julian import jd_from_datetime, ut_to_tt
from moira.nodes import true_node
from moira.planets import planet_at
from moira.transits import (
    IngressComputationTruth,
    IngressComputationClassification,
    IngressEvent,
    LongitudeResolutionTruth,
    LongitudeResolutionClassification,
    CrossingSearchTruth,
    CrossingSearchClassification,
    TransitComputationTruth,
    TransitComputationClassification,
    SyzygySearchWithTruth,
    TransitSearchKind,
    TransitTargetKind,
    TransitWrapperKind,
    TransitSearchPolicy,
    ReturnSearchPolicy,
    SyzygySearchPolicy,
    TransitComputationPolicy,
    TransitRelation,
    TransitRelationBasis,
    TransitRelationKind,
    TransitConditionProfile,
    TransitConditionState,
    TransitChartConditionProfile,
    TransitConditionNetworkNode,
    TransitConditionNetworkNodeKind,
    TransitConditionNetworkEdge,
    TransitConditionNetworkProfile,
    TransitEvent,
    LunarPhaseEvent,
    find_lunar_phases,
    find_ingresses,
    find_transits,
    ingress_condition_profiles,
    ingress_relations,
    last_full_moon,
    last_full_moon_with_truth,
    last_new_moon,
    last_new_moon_with_truth,
    lunar_return,
    next_transit,
    next_ingress,
    next_ingress_into,
    planet_return,
    prenatal_syzygy,
    solar_return,
    solar_return_at_ordinal,
    solar_return_chart,
    varshaphal,
    varshaphal_chart,
    transit_chart_condition_profile,
    transit_condition_network_profile,
    transit_condition_profiles,
    transit_relations,
)


def _angle_diff(a: float, b: float) -> float:
    return abs((a - b + 180.0) % 360.0 - 180.0)


def test_solar_return_civil_year_owns_earliest_crossing(monkeypatch: pytest.MonkeyPatch) -> None:
    start = transits_module.julian_day(2024, 1, 1)
    end = transits_module.julian_day(2025, 1, 1)
    period = 365.25

    def longitude(body, jd, reader):
        if body != Body.SUN:
            return body % 360.0
        return ((jd - start) * 360.0 / period) % 360.0

    monkeypatch.setattr(transits_module, "_lon", longitude)
    reader = object()
    # This leap year contains two roots for these targets.
    assert solar_return(0.0, 2024, reader) == start
    assert solar_return(longitude(Body.SUN, start + 0.25, reader), 2024, reader) == pytest.approx(
        start + 0.25, abs=1e-6, rel=0,
    )
    # The next New Year is in the next year. A short year can contain no root.
    boundary_target = longitude(Body.SUN, end, reader)
    assert solar_return(boundary_target, 2025, reader) == end
    with pytest.raises(ValueError, match="No solar return"):
        solar_return(longitude(Body.SUN, end + 0.1, reader), 2025, reader,
                     TransitComputationPolicy(returns=ReturnSearchPolicy(default_max_days=0.05)))
    with pytest.raises(ValueError, match="No solar return"):
        solar_return(longitude(Body.SUN, end - 0.1, reader), 2025, reader)
    exact_next_year = longitude(Body.SUN, transits_module.julian_day(2026, 1, 1), reader)
    with pytest.raises(ValueError, match="No solar return"):
        solar_return(exact_next_year, 2025, reader)
    assert solar_return(exact_next_year, 2026, reader) == transits_module.julian_day(2026, 1, 1)


def test_january_solar_return_agrees_with_a_local_longitude_bracket(planetary_reader) -> None:
    from moira.cycles import bounded_return_series
    from moira.locational_forecasting import relocated_solar_return

    jd = transits_module.julian_day
    target = planet_at(Body.SUN, jd(1990, 1, 10), reader=planetary_reader).longitude
    oracle = bounded_return_series(
        Body.SUN, target, jd(2024, 1, 1), jd(2024, 1, 20), reader=planetary_reader,
    )
    crossing = solar_return(target, 2024, reader=planetary_reader)
    assert jd(2024, 1, 10) <= crossing < jd(2024, 1, 11)
    assert len(oracle.events) == 1
    assert crossing == pytest.approx(oracle.events[0].jd_ut1, abs=2e-6, rel=0)
    assert _angle_diff(planet_at(Body.SUN, crossing, reader=planetary_reader).longitude, target) < 1e-5
    chart = solar_return_chart(target, 2024, 40, -75, bodies=[Body.SUN], reader=planetary_reader)
    relocated = relocated_solar_return(
        target, 2024, 40, -75, 51.5, -0.1, bodies=[Body.SUN], reader=planetary_reader,
    )
    assert chart.jd_ut == relocated.source_chart.jd_ut == relocated.relocated_chart.jd_ut == crossing
    assert chart.houses.asc != relocated.relocated_chart.houses.asc
    assert chart.planets[Body.SUN] == relocated.relocated_chart.planets[Body.SUN]


def test_solar_return_ordinal_is_owned_by_birth_cycle(planetary_reader) -> None:
    from moira.cycles import bounded_return_series

    jd = transits_module.julian_day
    birth = jd(2016, 12, 31, 23.75)
    target = planet_at(Body.SUN, birth, reader=planetary_reader).longitude
    # An independent scan of consecutive roots ignores the anniversary seeds.
    series = bounded_return_series(Body.SUN, target, birth, jd(2029, 1, 3), reader=planetary_reader)
    assert len(series.events) == 12
    assert solar_return_at_ordinal(birth, 0) == birth
    for ordinal in (1, 2, 12):
        epoch = solar_return_at_ordinal(birth, ordinal, reader=planetary_reader)
        assert epoch == pytest.approx(series.events[ordinal - 1].jd_ut1, abs=2e-6, rel=0)
    assert solar_return_at_ordinal(birth, 1, reader=planetary_reader) >= jd(2018, 1, 1)
    with pytest.raises(ValueError, match="ordinal"):
        solar_return_at_ordinal(birth, 121, reader=planetary_reader)


def test_solar_return_chart_delegates_to_return_search_and_chart_assembly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    def _fake_solar_return(
        natal_sun_lon: float,
        year: int,
        reader: object | None = None,
        policy: object | None = None,
    ) -> float:
        captured["return_args"] = (natal_sun_lon, year)
        captured["return_reader"] = reader
        captured["return_policy"] = policy
        return 2460123.25

    def _fake_create_chart(
        jd_ut: float,
        latitude: float,
        longitude: float,
        house_system: str,
        bodies: list[str] | None = None,
        reader: object | None = None,
        policy: object | None = None,
    ) -> object:
        captured["chart_args"] = (jd_ut, latitude, longitude)
        captured["house_system"] = house_system
        captured["bodies"] = bodies
        captured["chart_reader"] = reader
        captured["house_policy"] = policy
        return {"jd_ut": jd_ut, "latitude": latitude, "longitude": longitude}

    monkeypatch.setattr(transits_module, "solar_return", _fake_solar_return)
    monkeypatch.setattr(transits_module, "create_chart", _fake_create_chart)

    fake_reader = object()
    return_policy = object()
    house_policy = object()
    result = solar_return_chart(
        123.45,
        2026,
        40.7128,
        -74.0060,
        house_system="W",
        bodies=[Body.SUN, Body.MOON],
        reader=fake_reader,
        return_policy=return_policy,
        house_policy=house_policy,
    )

    assert result == {"jd_ut": 2460123.25, "latitude": 40.7128, "longitude": -74.0060}
    assert captured["return_args"] == (123.45, 2026)
    assert captured["return_reader"] is fake_reader
    assert captured["return_policy"] is return_policy
    assert captured["chart_args"] == (2460123.25, 40.7128, -74.0060)


def test_varshaphal_uses_sidereal_phase_at_the_year_boundary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    birth_jd = 2451545.0
    year_start = transits_module.julian_day(2026, 1, 1)

    class _Planet:
        def __init__(self, longitude: float):
            self.longitude = longitude

    def _fake_planet_at(body: str, jd: float, reader: object | None = None) -> _Planet:
        assert body == Body.SUN
        if abs(jd - birth_jd) < 1e-9:
            return _Planet(100.0)
        # The tropical conjunction occurred before this year. A different
        # sidereal offset puts the intended conjunction shortly after midnight.
        return _Planet((100.1 + (jd - year_start) * 360.0 / 365.25) % 360.0)

    def _fake_tropical_to_sidereal(
        longitude: float,
        jd: float,
        system: str = "Lahiri",
    ) -> float:
        if abs(jd - birth_jd) < 1e-9:
            return longitude - 20.0
        return (longitude - 20.35) % 360.0

    monkeypatch.setattr(transits_module, "planet_at", _fake_planet_at)
    monkeypatch.setattr(transits_module, "tropical_to_sidereal", _fake_tropical_to_sidereal)

    result = varshaphal(birth_jd, 2026, reader=object())

    assert result == pytest.approx(year_start + 0.25 * 365.25 / 360.0, abs=1e-6, rel=0)


def test_varshaphal_chart_delegates_to_varshaphal_and_chart_assembly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    def _fake_varshaphal(
        birth_jd: float,
        year: int,
        ayanamsa_system: str = "Lahiri",
        reader: object | None = None,
        policy: object | None = None,
    ) -> float:
        captured["return_args"] = (birth_jd, year, ayanamsa_system)
        captured["return_reader"] = reader
        captured["return_policy"] = policy
        return 2460123.25

    def _fake_create_chart(
        jd_ut: float,
        latitude: float,
        longitude: float,
        house_system: str,
        bodies: list[str] | None = None,
        reader: object | None = None,
        policy: object | None = None,
    ) -> object:
        captured["chart_args"] = (jd_ut, latitude, longitude)
        captured["house_system"] = house_system
        captured["bodies"] = bodies
        captured["chart_reader"] = reader
        captured["house_policy"] = policy
        return {"jd_ut": jd_ut, "latitude": latitude, "longitude": longitude}

    monkeypatch.setattr(transits_module, "varshaphal", _fake_varshaphal)
    monkeypatch.setattr(transits_module, "create_chart", _fake_create_chart)

    fake_reader = object()
    return_policy = object()
    house_policy = object()
    result = varshaphal_chart(
        2451545.0,
        2026,
        40.7128,
        -74.0060,
        ayanamsa_system="Krishnamurti",
        house_system="W",
        bodies=[Body.SUN, Body.MOON],
        reader=fake_reader,
        return_policy=return_policy,
        house_policy=house_policy,
    )

    assert result == {"jd_ut": 2460123.25, "latitude": 40.7128, "longitude": -74.0060}
    assert captured["return_args"] == (2451545.0, 2026, "Krishnamurti")
    assert captured["return_reader"] is fake_reader
    assert captured["return_policy"] is return_policy
    assert captured["chart_args"] == (2460123.25, 40.7128, -74.0060)
    assert captured["house_system"] == "W"
    assert captured["bodies"] == [Body.SUN, Body.MOON]
    assert captured["chart_reader"] is fake_reader
    assert captured["house_policy"] is house_policy


@pytest.mark.requires_ephemeris
def test_next_transit_finds_exact_direct_crossing_for_sun() -> None:
    start = jd_from_datetime(datetime(2024, 3, 20, 0, 0, tzinfo=timezone.utc))
    target = 0.0

    event = next_transit(Body.SUN, target, start - 2.0, direction="direct", max_days=10.0)

    assert isinstance(event, TransitEvent)
    assert event is not None
    assert event.body == Body.SUN
    assert event.direction == "direct"
    assert _angle_diff(planet_at(Body.SUN, event.jd_ut).longitude, target) < 1e-3

    assert event.computation_truth is not None
    assert event.computation_truth.body == Body.SUN
    assert event.computation_truth.requested_target == target
    assert event.computation_truth.direction_filter == "direct"
    assert event.computation_truth.target_truth.resolved_kind == "numeric_longitude"
    assert event.computation_truth.target_truth.longitude == pytest.approx(event.longitude, abs=1e-9)
    assert event.computation_truth.search_truth.crossing_jd_ut == pytest.approx(event.jd_ut, abs=1e-12)
    assert event.computation_truth.search_truth.bracket_start_jd_ut <= event.jd_ut <= event.computation_truth.search_truth.bracket_end_jd_ut
    assert event.classification is not None
    assert event.classification.target.target_kind is TransitTargetKind.NUMERIC_LONGITUDE
    assert event.classification.search.search_kind is TransitSearchKind.LONGITUDE_CROSSING
    assert event.classification.search.wrapper_kind is TransitWrapperKind.DIRECT_TRANSIT
    assert event.relation is not None
    assert event.relation.relation_kind is TransitRelationKind.TARGET_CROSSING
    assert event.relation.basis is TransitRelationBasis.NUMERIC_LONGITUDE
    assert event.relation.target_longitude == pytest.approx(event.longitude, abs=1e-12)
    assert event.relation_kind is TransitRelationKind.TARGET_CROSSING
    assert event.relation_basis is TransitRelationBasis.NUMERIC_LONGITUDE
    assert event.relation_target_name == "0.000000000000"
    assert event.has_relation is True
    assert event.relation.is_target_crossing is True
    assert event.relation.is_sign_ingress is False
    assert event.condition_profile is not None
    assert event.condition_state is TransitConditionState.STATIC_TARGET
    assert event.target_kind is TransitTargetKind.NUMERIC_LONGITUDE
    assert event.search_kind is TransitSearchKind.LONGITUDE_CROSSING
    assert event.wrapper_kind is TransitWrapperKind.DIRECT_TRANSIT
    assert event.uses_dynamic_target is False


@pytest.mark.requires_ephemeris
@pytest.mark.parametrize(
    ("body", "target", "start_dt", "max_days", "expected_direction"),
    [
        (Body.VENUS, 330.0, datetime(2025, 1, 1, tzinfo=timezone.utc), 120.0, "direct"),
        (Body.MARS, 120.0, datetime(2024, 5, 1, tzinfo=timezone.utc), 220.0, "direct"),
        (Body.JUPITER, 60.0, datetime(2024, 1, 1, tzinfo=timezone.utc), 600.0, "direct"),
        (Body.SATURN, 345.0, datetime(2024, 1, 1, tzinfo=timezone.utc), 365.0, "direct"),
        (Body.PLUTO, 300.0, datetime(2024, 1, 1, tzinfo=timezone.utc), 120.0, "direct"),
    ],
)
def test_next_transit_finds_exact_crossing_for_multiple_bodies(
    body: str,
    target: float,
    start_dt: datetime,
    max_days: float,
    expected_direction: str,
) -> None:
    event = next_transit(body, target, jd_from_datetime(start_dt), direction="either", max_days=max_days)

    assert event is not None
    assert event.body == body
    assert event.direction == expected_direction
    assert _angle_diff(planet_at(body, event.jd_ut).longitude, target) < 1e-3


@pytest.mark.requires_ephemeris
def test_find_transits_captures_mercury_retrograde_multi_passes() -> None:
    start = jd_from_datetime(datetime(2023, 12, 1, 0, 0, tzinfo=timezone.utc))
    end = jd_from_datetime(datetime(2024, 1, 20, 0, 0, tzinfo=timezone.utc))
    natal_point = 270.0

    events = find_transits(Body.MERCURY, natal_point, start, end)

    assert len(events) >= 3
    assert events == sorted(events, key=lambda e: e.jd_ut)
    assert {event.direction for event in events} >= {"direct", "retrograde"}
    for event in events:
        assert _angle_diff(planet_at(Body.MERCURY, event.jd_ut).longitude, natal_point) < 1e-3


@pytest.mark.requires_ephemeris
def test_next_transit_supports_backward_search_motion_for_previous_crossing() -> None:
    start = jd_from_datetime(datetime(2024, 3, 25, 0, 0, tzinfo=timezone.utc))

    previous_event = next_transit(
        Body.SUN,
        0.0,
        start,
        direction="direct",
        max_days=10.0,
        search_motion="backward",
    )
    forward_event = next_transit(
        Body.SUN,
        0.0,
        start - 10.0,
        direction="direct",
        max_days=10.0,
    )

    assert previous_event is not None
    assert forward_event is not None
    assert previous_event.jd_ut < start
    assert previous_event.jd_ut == pytest.approx(forward_event.jd_ut, abs=1e-6)
    assert previous_event.search_motion == "backward"
    assert previous_event.computation_truth is not None
    assert previous_event.computation_truth.search_truth.search_end_jd_ut == pytest.approx(start, abs=1e-12)


@pytest.mark.requires_ephemeris
def test_find_transits_supports_backward_search_motion_in_reverse_chronology() -> None:
    start = jd_from_datetime(datetime(2023, 12, 1, 0, 0, tzinfo=timezone.utc))
    end = jd_from_datetime(datetime(2024, 1, 20, 0, 0, tzinfo=timezone.utc))
    natal_point = 270.0

    forward_events = find_transits(Body.MERCURY, natal_point, start, end)
    backward_events = find_transits(Body.MERCURY, natal_point, start, end, search_motion="backward")

    assert forward_events
    assert backward_events
    assert [event.direction for event in backward_events] == [event.direction for event in reversed(forward_events)]
    assert [event.search_motion for event in backward_events] == ["backward"] * len(backward_events)
    assert [event.jd_ut for event in backward_events] == pytest.approx(
        [event.jd_ut for event in reversed(forward_events)],
        abs=1e-6,
    )


@pytest.mark.requires_ephemeris
def test_find_ingresses_detects_both_directions_for_mercury_window() -> None:
    start = jd_from_datetime(datetime(2023, 12, 1, 0, 0, tzinfo=timezone.utc))
    end = jd_from_datetime(datetime(2024, 1, 20, 0, 0, tzinfo=timezone.utc))

    events = find_ingresses(Body.MERCURY, start, end)

    assert events
    assert events == sorted(events, key=lambda e: e.jd_ut)
    assert any(event.direction == "direct" for event in events)
    assert any(event.direction == "retrograde" for event in events)
    for event in events:
        target = event.sign_longitude
        assert _angle_diff(planet_at(Body.MERCURY, event.jd_ut).longitude, target) < 1e-3
        assert event.computation_truth is not None
        assert event.computation_truth.sign == event.sign
        assert event.computation_truth.boundary_longitude == pytest.approx(event.sign_longitude)
        assert event.computation_truth.search_truth.crossing_jd_ut == pytest.approx(event.jd_ut, abs=1e-12)
        assert event.classification is not None
        assert event.classification.search.search_kind is TransitSearchKind.SIGN_INGRESS
        assert event.classification.search.wrapper_kind is TransitWrapperKind.INGRESS
        assert event.relation is not None
        assert event.relation.relation_kind is TransitRelationKind.SIGN_INGRESS
        assert event.relation.basis is TransitRelationBasis.SIGN_BOUNDARY
        assert event.relation.target_name == event.sign
        assert event.relation.target_longitude == pytest.approx(event.sign_longitude, abs=1e-12)
        assert event.relation_kind is TransitRelationKind.SIGN_INGRESS
        assert event.relation_basis is TransitRelationBasis.SIGN_BOUNDARY
        assert event.has_relation is True
        assert event.relation.is_sign_ingress is True
        assert event.relation.is_target_crossing is False
        assert event.condition_profile is not None
        assert event.condition_state is TransitConditionState.BOUNDARY_EVENT
        assert event.search_kind is TransitSearchKind.SIGN_INGRESS
        assert event.wrapper_kind is TransitWrapperKind.INGRESS


@pytest.mark.requires_ephemeris
def test_find_ingresses_reports_entered_sign_for_retrograde_crossings() -> None:
    start = jd_from_datetime(datetime(2023, 12, 1, 0, 0, tzinfo=timezone.utc))
    end = jd_from_datetime(datetime(2024, 1, 20, 0, 0, tzinfo=timezone.utc))

    retrograde_events = [
        event for event in find_ingresses(Body.MERCURY, start, end)
        if event.direction == "retrograde"
    ]

    assert retrograde_events
    for event in retrograde_events:
        lon_after = planet_at(Body.MERCURY, event.jd_ut + 0.02).longitude % 360.0
        entered_sign = SIGNS[int(lon_after // 30.0) % 12]
        assert event.sign == entered_sign


@pytest.mark.requires_ephemeris
def test_next_ingress_wrappers_use_ingress_safe_defaults_for_saturn() -> None:
    start = jd_from_datetime(datetime(2024, 1, 1, 0, 0, tzinfo=timezone.utc))

    expected_events = find_ingresses(Body.SATURN, start, start + 1000.0)
    assert expected_events

    first_any = next_ingress(Body.SATURN, start)
    first_aries = next_ingress_into(Body.SATURN, "Aries", start)

    assert first_any is not None
    assert first_any.sign == "Aries"
    assert first_any.jd_ut == pytest.approx(expected_events[0].jd_ut, abs=1e-6)
    assert first_aries is not None
    assert first_aries.sign == "Aries"
    assert first_aries.jd_ut == pytest.approx(expected_events[0].jd_ut, abs=1e-6)


@pytest.mark.requires_ephemeris
def test_next_transit_supports_fixed_star_targets() -> None:
    event = next_transit(Body.VENUS, "Sirius", jd_from_datetime(datetime(2024, 1, 1, tzinfo=timezone.utc)), max_days=365.0)

    assert event is not None
    assert event.body == Body.VENUS
    target_lon = star_at("Sirius", ut_to_tt(event.jd_ut)).longitude
    assert _angle_diff(planet_at(Body.VENUS, event.jd_ut).longitude, target_lon) < 1e-3
    assert event.computation_truth is not None
    assert event.computation_truth.target_truth.resolved_kind == "fixed_star"
    assert event.computation_truth.target_truth.resolved_name == "Sirius"
    assert event.classification is not None
    assert event.classification.target.target_kind is TransitTargetKind.FIXED_STAR
    assert event.relation is not None
    assert event.relation.basis is TransitRelationBasis.FIXED_STAR
    assert event.relation.target_name == "Sirius"
    assert event.condition_profile is not None
    assert event.condition_state is TransitConditionState.DYNAMIC_TARGET
    assert event.uses_dynamic_target is True


@pytest.mark.requires_ephemeris
def test_next_transit_supports_node_targets() -> None:
    event = next_transit(Body.MARS, Body.TRUE_NODE, jd_from_datetime(datetime(2024, 1, 1, tzinfo=timezone.utc)), max_days=800.0)

    assert event is not None
    assert event.body == Body.MARS
    target_lon = true_node(event.jd_ut).longitude
    assert _angle_diff(planet_at(Body.MARS, event.jd_ut).longitude, target_lon) < 1e-3
    assert event.computation_truth is not None
    assert event.computation_truth.target_truth.resolved_kind == "node"
    assert event.computation_truth.target_truth.resolved_name == Body.TRUE_NODE
    assert event.classification is not None
    assert event.classification.target.target_kind is TransitTargetKind.NODE
    assert event.relation is not None
    assert event.relation.basis is TransitRelationBasis.NODE
    assert event.condition_profile is not None
    assert event.condition_state is TransitConditionState.DYNAMIC_TARGET
    assert event.uses_dynamic_target is True


def test_transit_truth_and_classification_vessels_preserve_computational_path_internally() -> None:
    target_truth = LongitudeResolutionTruth(
        requested_spec=0.0,
        resolved_kind="numeric_longitude",
        resolved_name="0.000000000000",
        jd_ut=2451545.0,
        longitude=0.0,
    )
    search_truth = CrossingSearchTruth(
        search_start_jd_ut=2451544.0,
        search_end_jd_ut=2451546.0,
        step_days=0.5,
        bracket_start_jd_ut=2451544.9,
        bracket_end_jd_ut=2451545.1,
        crossing_jd_ut=2451545.0,
        solver_tolerance_days=1e-6,
    )
    computation_truth = TransitComputationTruth(
        body=Body.SUN,
        requested_target=0.0,
        direction_filter="either",
        search_motion="forward",
        target_truth=target_truth,
        search_truth=search_truth,
    )
    ingress_truth = IngressComputationTruth(
        body=Body.SUN,
        sign="Aries",
        boundary_longitude=0.0,
        search_truth=search_truth,
    )
    target_classification = LongitudeResolutionClassification(
        target_kind=TransitTargetKind.NUMERIC_LONGITUDE,
        resolved_name="0.000000000000",
    )
    search_classification = CrossingSearchClassification(
        search_kind=TransitSearchKind.LONGITUDE_CROSSING,
        wrapper_kind=TransitWrapperKind.DIRECT_TRANSIT,
        uses_bisection=True,
        uses_dynamic_target=False,
    )
    ingress_search_classification = CrossingSearchClassification(
        search_kind=TransitSearchKind.SIGN_INGRESS,
        wrapper_kind=TransitWrapperKind.INGRESS,
        uses_bisection=True,
        uses_dynamic_target=False,
    )
    classification = TransitComputationClassification(
        body=Body.SUN,
        target=target_classification,
        search=search_classification,
    )
    ingress_classification = IngressComputationClassification(
        body=Body.SUN,
        sign="Aries",
        search=ingress_search_classification,
    )

    event = TransitEvent(
        body=Body.SUN,
        longitude=0.0,
        jd_ut=2451545.0,
        direction="direct",
        computation_truth=computation_truth,
        classification=classification,
        relation=TransitRelation(
            source_body=Body.SUN,
            relation_kind=TransitRelationKind.TARGET_CROSSING,
            basis=TransitRelationBasis.NUMERIC_LONGITUDE,
            target_name="0.000000000000",
            target_longitude=0.0,
            is_dynamic_target=False,
        ),
        condition_profile=TransitConditionProfile(
            source_body=Body.SUN,
            wrapper_kind=TransitWrapperKind.DIRECT_TRANSIT,
            search_kind=TransitSearchKind.LONGITUDE_CROSSING,
            relation_kind=TransitRelationKind.TARGET_CROSSING,
            relation_basis=TransitRelationBasis.NUMERIC_LONGITUDE,
            target_kind=TransitTargetKind.NUMERIC_LONGITUDE,
            uses_dynamic_target=False,
            condition_state=TransitConditionState.STATIC_TARGET,
        ),
    )
    ingress = IngressEvent(
        body=Body.SUN,
        sign="Aries",
        jd_ut=2451545.0,
        direction="direct",
        computation_truth=ingress_truth,
        classification=ingress_classification,
        relation=TransitRelation(
            source_body=Body.SUN,
            relation_kind=TransitRelationKind.SIGN_INGRESS,
            basis=TransitRelationBasis.SIGN_BOUNDARY,
            target_name="Aries",
            target_longitude=0.0,
            is_dynamic_target=False,
        ),
        condition_profile=TransitConditionProfile(
            source_body=Body.SUN,
            wrapper_kind=TransitWrapperKind.INGRESS,
            search_kind=TransitSearchKind.SIGN_INGRESS,
            relation_kind=TransitRelationKind.SIGN_INGRESS,
            relation_basis=TransitRelationBasis.SIGN_BOUNDARY,
            target_kind=None,
            uses_dynamic_target=False,
            condition_state=TransitConditionState.BOUNDARY_EVENT,
        ),
    )

    assert event.computation_truth.target_truth.longitude == 0.0
    assert event.computation_truth.search_truth.bracket_start_jd_ut < event.jd_ut
    assert event.classification.target.target_kind is TransitTargetKind.NUMERIC_LONGITUDE
    assert event.target_kind is TransitTargetKind.NUMERIC_LONGITUDE
    assert event.relation is not None
    assert event.relation.basis is TransitRelationBasis.NUMERIC_LONGITUDE
    assert event.relation_kind is TransitRelationKind.TARGET_CROSSING
    assert event.condition_state is TransitConditionState.STATIC_TARGET
    assert ingress.computation_truth.boundary_longitude == 0.0
    assert ingress.computation_truth.search_truth.crossing_jd_ut == ingress.jd_ut
    assert ingress.classification.search.search_kind is TransitSearchKind.SIGN_INGRESS
    assert ingress.search_kind is TransitSearchKind.SIGN_INGRESS
    assert ingress.relation is not None
    assert ingress.relation.basis is TransitRelationBasis.SIGN_BOUNDARY
    assert ingress.relation_kind is TransitRelationKind.SIGN_INGRESS
    assert ingress.condition_state is TransitConditionState.BOUNDARY_EVENT


@pytest.mark.requires_ephemeris
def test_transit_events_expose_read_only_inspectability_and_fail_loudly_on_drift(moira_engine) -> None:
    event = next_transit(
        Body.SUN,
        0.0,
        jd_from_datetime(datetime(2024, 3, 18, 0, 0, tzinfo=timezone.utc)),
        direction="direct",
        max_days=10.0,
        reader=moira_engine._reader,
    )
    assert event is not None
    assert event.computation_truth is not None
    assert event.classification is not None

    with pytest.raises((AttributeError, TypeError)):
        setattr(event, "target_kind", TransitTargetKind.FIXED_STAR)

    with pytest.raises((AttributeError, TypeError)):
        setattr(event, "relation_kind", TransitRelationKind.SIGN_INGRESS)

    with pytest.raises(ValueError, match="classification target kind must match computation truth"):
        replace(
            event,
            classification=replace(
                event.classification,
                target=replace(
                    event.classification.target,
                    target_kind=TransitTargetKind.FIXED_STAR,
                ),
            ),
        )

    with pytest.raises(ValueError, match="relation basis must match computation truth"):
        replace(
            event,
            relation=replace(
                event.relation,
                basis=TransitRelationBasis.FIXED_STAR,
            ),
        )

    with pytest.raises(ValueError, match="condition_profile target_kind must match classification"):
        replace(
            event,
            condition_profile=replace(
                event.condition_profile,
                target_kind=TransitTargetKind.FIXED_STAR,
            ),
        )

    ingress = IngressEvent(
        body=Body.SUN,
        sign="Aries",
        jd_ut=2451545.0,
        direction="direct",
        computation_truth=IngressComputationTruth(
            body=Body.SUN,
            sign="Aries",
            boundary_longitude=0.0,
            search_truth=CrossingSearchTruth(
                search_start_jd_ut=2451544.0,
                search_end_jd_ut=2451546.0,
                step_days=0.5,
                bracket_start_jd_ut=2451544.9,
                bracket_end_jd_ut=2451545.1,
                crossing_jd_ut=2451545.0,
                solver_tolerance_days=1e-6,
            ),
        ),
        classification=IngressComputationClassification(
            body=Body.SUN,
            sign="Aries",
            search=CrossingSearchClassification(
                search_kind=TransitSearchKind.SIGN_INGRESS,
                wrapper_kind=TransitWrapperKind.INGRESS,
                uses_bisection=True,
                uses_dynamic_target=False,
            ),
        ),
        relation=TransitRelation(
            source_body=Body.SUN,
            relation_kind=TransitRelationKind.SIGN_INGRESS,
            basis=TransitRelationBasis.SIGN_BOUNDARY,
            target_name="Aries",
            target_longitude=0.0,
            is_dynamic_target=False,
        ),
    )
    assert ingress.search_kind is TransitSearchKind.SIGN_INGRESS


def test_transit_truth_vessels_fail_loudly_on_invalid_internal_state() -> None:
    with pytest.raises(ValueError, match="resolved_kind must be supported"):
        LongitudeResolutionTruth(
            requested_spec="X",
            resolved_kind="invalid",
            resolved_name="X",
            jd_ut=2451545.0,
            longitude=0.0,
        )

    with pytest.raises(ValueError, match="crossing_jd_ut must lie inside bracket"):
        CrossingSearchTruth(
            search_start_jd_ut=2451544.0,
            search_end_jd_ut=2451546.0,
            step_days=0.5,
            bracket_start_jd_ut=2451544.9,
            bracket_end_jd_ut=2451545.1,
            crossing_jd_ut=2451545.2,
            solver_tolerance_days=1e-6,
        )

    with pytest.raises(ValueError, match="search_kind must be sign_ingress"):
        IngressComputationClassification(
            body=Body.SUN,
            sign="Aries",
            search=CrossingSearchClassification(
                search_kind=TransitSearchKind.LONGITUDE_CROSSING,
                wrapper_kind=TransitWrapperKind.INGRESS,
                uses_bisection=True,
                uses_dynamic_target=False,
            ),
        )

    with pytest.raises(ValueError, match="Transit search policy step_days_override must be positive"):
        next_transit(
            Body.SUN,
            0.0,
            2451545.0,
            policy=TransitComputationPolicy(
                transit=TransitSearchPolicy(step_days_override=0.0),
            ),
        )

    with pytest.raises(ValueError, match="Transit input body must be a non-empty string"):
        next_transit("", 0.0, 2451545.0)

    with pytest.raises(ValueError, match="Transit input direction must be 'direct', 'retrograde', or 'either'"):
        next_transit(Body.SUN, 0.0, 2451545.0, direction="forward")

    with pytest.raises(ValueError, match="Transit search_motion must be 'forward' or 'backward'"):
        next_transit(Body.SUN, 0.0, 2451545.0, search_motion="sideways")

    with pytest.raises(ValueError, match="Transit input target longitude must be finite"):
        next_transit(Body.SUN, float("nan"), 2451545.0)

    with pytest.raises(ValueError, match="Transit input range must be strictly increasing"):
        find_transits(Body.SUN, 0.0, 2451545.0, 2451545.0)

    with pytest.raises(ValueError, match="Transit input range must be strictly increasing"):
        find_ingresses(Body.SUN, 2451546.0, 2451545.0)

    with pytest.raises(ValueError, match="Transit input natal_lon must be finite"):
        planet_return(Body.SUN, float("nan"), 2451545.0)

    with pytest.raises(ValueError, match="Transit input natal_sun_lon must be finite"):
        solar_return(float("nan"), 2024)

    with pytest.raises(ValueError, match="Transit input natal_moon_lon must be finite"):
        lunar_return(float("nan"), 2451545.0)

    with pytest.raises(ValueError, match="Transit input jd must be finite"):
        last_new_moon(float("nan"))


@pytest.mark.requires_ephemeris
def test_unresolvable_transit_target_fails_loudly(moira_engine) -> None:
    with pytest.raises(ValueError, match="Transit target specification could not be resolved"):
        next_transit(
            Body.SUN, "Definitely Not A Real Target", 2451545.0, max_days=1.0, reader=moira_engine._reader
        )


def test_planet_target_resolution_surfaces_substrate_failures(monkeypatch: pytest.MonkeyPatch) -> None:
    def _broken_planet_at(name: str, jd: float, reader: object | None = None) -> object:
        raise RuntimeError(f"kernel failure for {name}")

    monkeypatch.setattr(transits_module, "planet_at", _broken_planet_at)

    with pytest.raises(RuntimeError, match="kernel failure for Mars"):
        transits_module._resolve_longitude_truth(Body.MARS, 2451545.0, object())


def test_small_body_without_a_loaded_kernel_names_the_body(monkeypatch: pytest.MonkeyPatch) -> None:
    # The reader's own KeyError names only NAIF segment numbers.
    def _missing_segment(name: str, jd: float, reader: object | None = None) -> object:
        raise KeyError("no segment for 2002060 relative to 10")

    monkeypatch.setattr(transits_module, "planet_at", _missing_segment)

    with pytest.raises(KeyError, match="No loaded small-body kernel has asteroid:Chiron"):
        transits_module._resolve_longitude_truth("Chiron", 2451545.0, object())


@pytest.mark.requires_ephemeris
def test_default_transit_policy_preserves_current_behavior() -> None:
    start = jd_from_datetime(datetime(2024, 3, 20, 0, 0, tzinfo=timezone.utc))

    baseline = next_transit(Body.SUN, 0.0, start - 2.0, direction="direct", max_days=10.0)
    with_default_policy = next_transit(
        Body.SUN,
        0.0,
        start - 2.0,
        direction="direct",
        max_days=10.0,
        policy=TransitComputationPolicy(),
    )

    assert baseline is not None
    assert with_default_policy is not None
    assert with_default_policy.jd_ut == pytest.approx(baseline.jd_ut, abs=1e-12)
    assert with_default_policy.longitude == pytest.approx(baseline.longitude, abs=1e-12)
    assert with_default_policy.direction == baseline.direction


@pytest.mark.requires_ephemeris
def test_transit_relations_are_deterministic_and_align_with_source_truth() -> None:
    start = jd_from_datetime(datetime(2024, 1, 1, tzinfo=timezone.utc))
    transit_events = find_transits(Body.MERCURY, 270.0, start, start + 50.0)
    ingress_events = find_ingresses(Body.MERCURY, start, start + 50.0)

    transit_relation_list = transit_relations(transit_events)
    ingress_relation_list = ingress_relations(ingress_events)

    assert len(transit_relation_list) == len(transit_events)
    assert len(ingress_relation_list) == len(ingress_events)
    assert all(relation.relation_kind is TransitRelationKind.TARGET_CROSSING for relation in transit_relation_list)
    assert all(relation.basis is TransitRelationBasis.NUMERIC_LONGITUDE for relation in transit_relation_list)
    assert all(relation.relation_kind is TransitRelationKind.SIGN_INGRESS for relation in ingress_relation_list)
    assert all(relation.basis is TransitRelationBasis.SIGN_BOUNDARY for relation in ingress_relation_list)

    for event, relation in zip(transit_events, transit_relation_list):
        assert event.relation == relation
        assert relation.target_longitude == pytest.approx(event.longitude, abs=1e-12)

    for event, relation in zip(ingress_events, ingress_relation_list):
        assert event.relation == relation
        assert relation.target_name == event.sign
        assert relation.target_longitude == pytest.approx(event.sign_longitude, abs=1e-12)


@pytest.mark.requires_ephemeris
def test_condition_profiles_are_deterministic_and_align_with_event_truth() -> None:
    start = jd_from_datetime(datetime(2024, 1, 1, tzinfo=timezone.utc))
    transit_events = find_transits(Body.MERCURY, 270.0, start, start + 50.0)
    ingress_events = find_ingresses(Body.MERCURY, start, start + 50.0)

    transit_profiles = transit_condition_profiles(transit_events)
    ingress_profiles = ingress_condition_profiles(ingress_events)

    assert len(transit_profiles) == len(transit_events)
    assert len(ingress_profiles) == len(ingress_events)
    assert all(profile.condition_state is TransitConditionState.STATIC_TARGET for profile in transit_profiles)
    assert all(profile.condition_state is TransitConditionState.BOUNDARY_EVENT for profile in ingress_profiles)

    for event, profile in zip(transit_events, transit_profiles):
        assert event.condition_profile == profile
        assert profile.relation_basis is event.relation_basis
        assert profile.target_kind is event.target_kind

    for event, profile in zip(ingress_events, ingress_profiles):
        assert event.condition_profile == profile
        assert profile.relation_kind is event.relation_kind
        assert profile.target_kind is None


@pytest.mark.requires_ephemeris
def test_chart_condition_profile_is_deterministic_and_aligns_with_source_profiles() -> None:
    start = jd_from_datetime(datetime(2024, 1, 1, tzinfo=timezone.utc))
    transit_events = find_transits(Body.MERCURY, 270.0, start, start + 50.0)
    ingress_events = find_ingresses(Body.MERCURY, start, start + 50.0)

    chart = transit_chart_condition_profile(transit_events, ingress_events)

    assert isinstance(chart, TransitChartConditionProfile)
    assert chart.profile_count == len(transit_events) + len(ingress_events)
    assert chart.dynamic_target_count == 0
    assert chart.static_target_count == len(transit_events)
    assert chart.boundary_event_count == len(ingress_events)
    assert chart.target_crossing_count == len(transit_events)
    assert chart.sign_ingress_count == len(ingress_events)
    assert chart.dynamic_relation_count == 0
    assert chart.strongest_bodies == (Body.MERCURY,)
    assert chart.weakest_bodies == (Body.MERCURY,)
    assert chart.strongest_count == 1
    assert chart.weakest_count == 1
    assert chart.profiles == tuple(sorted(chart.profiles, key=lambda profile: (
        profile.source_body,
        profile.wrapper_kind.value,
        profile.search_kind.value,
        profile.relation_kind.value,
        profile.relation_basis.value,
    )))


@pytest.mark.requires_ephemeris
def test_transit_condition_network_profile_is_deterministic_and_aligns_with_source_truth() -> None:
    start = jd_from_datetime(datetime(2024, 1, 1, tzinfo=timezone.utc))
    transit_events = find_transits(Body.MERCURY, 270.0, start, start + 50.0)
    ingress_events = find_ingresses(Body.MERCURY, start, start + 50.0)

    network = transit_condition_network_profile(transit_events, ingress_events)

    assert isinstance(network, TransitConditionNetworkProfile)
    assert network.body_node_count == 1
    assert network.target_crossing_edge_count == len(transit_events)
    assert network.sign_ingress_edge_count == len(ingress_events)
    assert network.edge_count == len(transit_events) + len(ingress_events)
    assert network.dynamic_edge_count == 0
    assert "body:Mercury" in network.most_connected_nodes
    assert all(edge.source_node_id == "body:Mercury" for edge in network.edges)
    assert any(edge.relation_kind is TransitRelationKind.SIGN_INGRESS for edge in network.edges)
    assert any(edge.relation_kind is TransitRelationKind.TARGET_CROSSING for edge in network.edges)
    assert network.nodes == tuple(sorted(network.nodes, key=lambda node: node.node_id))
    assert network.edges == tuple(sorted(network.edges, key=lambda edge: (
        edge.source_node_id,
        edge.target_node_id,
        edge.relation_kind.value,
        edge.relation_basis.value,
        edge.condition_state.value,
    )))


@pytest.mark.requires_ephemeris
def test_dynamic_target_edges_are_visible_in_transit_network() -> None:
    event = next_transit(
        Body.MARS,
        Body.TRUE_NODE,
        jd_from_datetime(datetime(2024, 1, 1, tzinfo=timezone.utc)),
        max_days=800.0,
    )

    assert event is not None
    network = transit_condition_network_profile([event])
    assert network.dynamic_edge_count == 1
    assert network.target_crossing_edge_count == 1
    assert network.sign_ingress_edge_count == 0
    assert network.edges[0].uses_dynamic_target is True
    assert network.edges[0].relation_basis is TransitRelationBasis.NODE


def test_relation_vessels_and_helpers_fail_loudly_on_invalid_internal_state() -> None:
    with pytest.raises(ValueError, match="sign ingress must use sign_boundary basis"):
        TransitRelation(
            source_body=Body.SUN,
            relation_kind=TransitRelationKind.SIGN_INGRESS,
            basis=TransitRelationBasis.NUMERIC_LONGITUDE,
            target_name="Aries",
            target_longitude=0.0,
            is_dynamic_target=False,
        )

    with pytest.raises(ValueError, match="sign ingress must not be dynamic"):
        TransitRelation(
            source_body=Body.SUN,
            relation_kind=TransitRelationKind.SIGN_INGRESS,
            basis=TransitRelationBasis.SIGN_BOUNDARY,
            target_name="Aries",
            target_longitude=0.0,
            is_dynamic_target=True,
        )

    with pytest.raises(ValueError, match="sign_boundary basis is reserved for sign ingress"):
        TransitRelation(
            source_body=Body.SUN,
            relation_kind=TransitRelationKind.TARGET_CROSSING,
            basis=TransitRelationBasis.SIGN_BOUNDARY,
            target_name="0.000000000000",
            target_longitude=0.0,
            is_dynamic_target=False,
        )

    with pytest.raises(ValueError, match="target crossing state must match dynamic target truth"):
        TransitConditionProfile(
            source_body=Body.SUN,
            wrapper_kind=TransitWrapperKind.DIRECT_TRANSIT,
            search_kind=TransitSearchKind.LONGITUDE_CROSSING,
            relation_kind=TransitRelationKind.TARGET_CROSSING,
            relation_basis=TransitRelationBasis.NUMERIC_LONGITUDE,
            target_kind=TransitTargetKind.NUMERIC_LONGITUDE,
            uses_dynamic_target=False,
            condition_state=TransitConditionState.DYNAMIC_TARGET,
        )

    with pytest.raises(ValueError, match="ingress profile target_kind must be None"):
        TransitConditionProfile(
            source_body=Body.SUN,
            wrapper_kind=TransitWrapperKind.INGRESS,
            search_kind=TransitSearchKind.SIGN_INGRESS,
            relation_kind=TransitRelationKind.SIGN_INGRESS,
            relation_basis=TransitRelationBasis.SIGN_BOUNDARY,
            target_kind=TransitTargetKind.NUMERIC_LONGITUDE,
            uses_dynamic_target=False,
            condition_state=TransitConditionState.BOUNDARY_EVENT,
        )

    with pytest.raises(ValueError, match="static_target_count must match profiles"):
        TransitChartConditionProfile(
            profiles=(
                TransitConditionProfile(
                    source_body=Body.SUN,
                    wrapper_kind=TransitWrapperKind.DIRECT_TRANSIT,
                    search_kind=TransitSearchKind.LONGITUDE_CROSSING,
                    relation_kind=TransitRelationKind.TARGET_CROSSING,
                    relation_basis=TransitRelationBasis.NUMERIC_LONGITUDE,
                    target_kind=TransitTargetKind.NUMERIC_LONGITUDE,
                    uses_dynamic_target=False,
                    condition_state=TransitConditionState.STATIC_TARGET,
                ),
            ),
            static_target_count=0,
            dynamic_target_count=0,
            boundary_event_count=0,
            target_crossing_count=1,
            sign_ingress_count=0,
            dynamic_relation_count=0,
            strongest_bodies=(Body.SUN,),
            weakest_bodies=(Body.SUN,),
        )

    with pytest.raises(ValueError, match="total_degree must equal incoming plus outgoing"):
        TransitConditionNetworkNode(
            node_id="body:Sun",
            node_kind=TransitConditionNetworkNodeKind.BODY,
            name=Body.SUN,
            incoming_count=0,
            outgoing_count=1,
            total_degree=0,
        )

    with pytest.raises(ValueError, match="sign ingress must use sign_boundary basis"):
        TransitConditionNetworkEdge(
            source_node_id="body:Sun",
            target_node_id="target:sign:Aries",
            relation_kind=TransitRelationKind.SIGN_INGRESS,
            relation_basis=TransitRelationBasis.NUMERIC_LONGITUDE,
            condition_state=TransitConditionState.BOUNDARY_EVENT,
            uses_dynamic_target=False,
        )

    with pytest.raises(ValueError, match="body_node_count must match nodes"):
        TransitConditionNetworkProfile(
            nodes=(
                TransitConditionNetworkNode(
                    node_id="body:Sun",
                    node_kind=TransitConditionNetworkNodeKind.BODY,
                    name=Body.SUN,
                    incoming_count=0,
                    outgoing_count=0,
                    total_degree=0,
                ),
            ),
            edges=(),
            body_node_count=0,
            target_node_count=0,
            target_crossing_edge_count=0,
            sign_ingress_edge_count=0,
            dynamic_edge_count=0,
            isolated_nodes=("body:Sun",),
            most_connected_nodes=("body:Sun",),
        )

    with pytest.raises(ValueError, match="profiles must be deterministically ordered"):
        TransitChartConditionProfile(
            profiles=(
                TransitConditionProfile(
                    source_body=Body.SUN,
                    wrapper_kind=TransitWrapperKind.INGRESS,
                    search_kind=TransitSearchKind.SIGN_INGRESS,
                    relation_kind=TransitRelationKind.SIGN_INGRESS,
                    relation_basis=TransitRelationBasis.SIGN_BOUNDARY,
                    target_kind=None,
                    uses_dynamic_target=False,
                    condition_state=TransitConditionState.BOUNDARY_EVENT,
                ),
                TransitConditionProfile(
                    source_body=Body.SUN,
                    wrapper_kind=TransitWrapperKind.DIRECT_TRANSIT,
                    search_kind=TransitSearchKind.LONGITUDE_CROSSING,
                    relation_kind=TransitRelationKind.TARGET_CROSSING,
                    relation_basis=TransitRelationBasis.NUMERIC_LONGITUDE,
                    target_kind=TransitTargetKind.NUMERIC_LONGITUDE,
                    uses_dynamic_target=False,
                    condition_state=TransitConditionState.STATIC_TARGET,
                ),
            ),
            static_target_count=1,
            dynamic_target_count=0,
            boundary_event_count=1,
            target_crossing_count=1,
            sign_ingress_count=1,
            dynamic_relation_count=0,
            strongest_bodies=(Body.SUN,),
            weakest_bodies=(Body.SUN,),
        )


@pytest.mark.requires_ephemeris
def test_explicit_return_and_syzygy_policy_is_deterministic_and_inspectable() -> None:
    natal_dt = datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc)
    natal_moon_lon = planet_at(Body.MOON, jd_from_datetime(natal_dt)).longitude
    start = jd_from_datetime(datetime(2000, 1, 10, 0, 0, tzinfo=timezone.utc))
    policy = TransitComputationPolicy(
        returns=ReturnSearchPolicy(
            step_days_override=0.25,
            per_body_max_days=((Body.MOON, 35.0),),
        ),
        syzygy=SyzygySearchPolicy(
            scan_step_days=0.5,
            solver_tolerance_days=1e-6,
            max_synodic_multiple=1.1,
        ),
    )

    jd_lunar = lunar_return(natal_moon_lon, start, policy=policy)
    jd_generic = planet_return(Body.MOON, natal_moon_lon, start, policy=policy)

    assert jd_lunar == pytest.approx(jd_generic, abs=1e-6)
    assert _angle_diff(planet_at(Body.MOON, jd_lunar).longitude, natal_moon_lon) < 1e-3

    ref = jd_from_datetime(datetime(2024, 4, 20, 0, 0, tzinfo=timezone.utc))
    jd_nm = last_new_moon(ref, policy=policy)
    jd_fm = last_full_moon(ref, policy=policy)
    jd_syzygy, phase = prenatal_syzygy(ref, policy=policy)

    assert jd_nm < ref
    assert jd_fm < ref
    assert jd_syzygy == max(jd_nm, jd_fm)
    assert phase == ("New Moon" if jd_nm >= jd_fm else "Full Moon")


@pytest.mark.requires_ephemeris
def test_narrow_return_policy_can_fail_explicitly_without_changing_default_behavior() -> None:
    natal_dt = datetime(1995, 3, 15, 6, 0, tzinfo=timezone.utc)
    start = jd_from_datetime(datetime(1995, 3, 16, 0, 0, tzinfo=timezone.utc))
    natal_lon = planet_at(Body.MERCURY, jd_from_datetime(natal_dt)).longitude

    with pytest.raises(RuntimeError, match="not found within 10 days"):
        planet_return(
            Body.MERCURY,
            natal_lon,
            start,
            direction="either",
            policy=TransitComputationPolicy(
                returns=ReturnSearchPolicy(
                    per_body_max_days=((Body.MERCURY, 10.0),),
                ),
            ),
        )

    jd_return = planet_return(Body.MERCURY, natal_lon, start, direction="either")
    assert jd_return > start
    assert _angle_diff(planet_at(Body.MERCURY, jd_return).longitude, natal_lon) < 1e-3


@pytest.mark.requires_ephemeris
def test_facade_planet_return_exposes_explicit_max_days(moira_engine) -> None:
    natal_dt = datetime(1995, 3, 15, 6, 0, tzinfo=timezone.utc)
    start = jd_from_datetime(datetime(1995, 3, 16, 0, 0, tzinfo=timezone.utc))
    natal_lon = planet_at(
        Body.MERCURY,
        jd_from_datetime(natal_dt),
        reader=moira_engine._reader,
    ).longitude

    with pytest.raises(RuntimeError, match="not found within 10 days"):
        moira_engine.planet_return(
            Body.MERCURY,
            natal_lon,
            start,
            direction="either",
            max_days=10.0,
        )


@pytest.mark.requires_ephemeris
def test_solar_return_matches_solar_transit_to_natal_longitude() -> None:
    natal_dt = datetime(1990, 7, 11, 12, 0, tzinfo=timezone.utc)
    natal_sun_lon = planet_at(Body.SUN, jd_from_datetime(natal_dt)).longitude

    jd_return = solar_return(natal_sun_lon, 2024)
    returned_sun_lon = planet_at(Body.SUN, jd_return).longitude

    assert _angle_diff(returned_sun_lon, natal_sun_lon) < 1e-3


@pytest.mark.requires_ephemeris
def test_solar_return_chart_matches_natal_sun_longitude() -> None:
    natal_dt = datetime(1990, 7, 11, 12, 0, tzinfo=timezone.utc)
    natal_sun_lon = planet_at(Body.SUN, jd_from_datetime(natal_dt)).longitude

    chart = solar_return_chart(natal_sun_lon, 2024, 51.5, -0.1)

    assert _angle_diff(chart.planets[Body.SUN].longitude, natal_sun_lon) < 1e-3


@pytest.mark.requires_ephemeris
def test_lunar_and_generic_planet_return_agree_for_moon() -> None:
    natal_dt = datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc)
    natal_moon_lon = planet_at(Body.MOON, jd_from_datetime(natal_dt)).longitude
    start = jd_from_datetime(datetime(2000, 1, 10, 0, 0, tzinfo=timezone.utc))

    jd_lunar = lunar_return(natal_moon_lon, start)
    jd_generic = planet_return(Body.MOON, natal_moon_lon, start)

    assert jd_lunar == pytest.approx(jd_generic, abs=1e-6)
    assert _angle_diff(planet_at(Body.MOON, jd_lunar).longitude, natal_moon_lon) < 1e-3


@pytest.mark.requires_ephemeris
def test_mercury_return_uses_geocentric_search_window_not_orbital_period() -> None:
    natal_dt = datetime(1995, 3, 15, 6, 0, tzinfo=timezone.utc)
    start = jd_from_datetime(datetime(1995, 3, 16, 0, 0, tzinfo=timezone.utc))
    natal_lon = planet_at(Body.MERCURY, jd_from_datetime(natal_dt)).longitude

    jd_return = planet_return(Body.MERCURY, natal_lon, start, direction="either")

    assert jd_return > start
    assert _angle_diff(planet_at(Body.MERCURY, jd_return).longitude, natal_lon) < 1e-3


@pytest.mark.parametrize(
    "body",
    (Body.JUPITER, Body.SATURN, Body.URANUS, Body.NEPTUNE, Body.PLUTO),
)
def test_outer_planet_default_return_window_spans_full_sidereal_period(body: str) -> None:
    window = transits_module._return_window_days(body, TransitComputationPolicy())

    assert window == pytest.approx(Body.SIDEREAL_PERIODS[body] * 1.5)


@pytest.mark.requires_ephemeris
@pytest.mark.slow
def test_outer_planet_returns_resolve_beyond_legacy_search_windows() -> None:
    natal_jd = jd_from_datetime(datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc))
    jd_start = jd_from_datetime(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc))

    for body in (Body.JUPITER, Body.SATURN, Body.URANUS, Body.NEPTUNE, Body.PLUTO):
        natal_lon = planet_at(body, natal_jd).longitude
        jd_return = planet_return(body, natal_lon, jd_start)

        assert jd_return > jd_start
        assert _angle_diff(planet_at(body, jd_return).longitude, natal_lon) < 1e-3


@pytest.mark.requires_ephemeris
@pytest.mark.parametrize("body", ("asteroid:Ceres", "comet:2P/Encke"))
def test_catalogued_small_body_returns_use_osculating_period_window(
    body: str,
    small_body_reader_pool,
) -> None:
    natal_jd = jd_from_datetime(datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc))
    jd_start = jd_from_datetime(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc))
    reader = small_body_reader_pool
    natal_lon = planet_at(body, natal_jd, reader=reader).longitude
    window = transits_module._return_window_days(
        body,
        TransitComputationPolicy(),
        jd_start=jd_start,
        reader=reader,
    )

    event = transits_module._planet_return_event(body, natal_lon, jd_start, reader=reader)

    assert window > 400.0
    assert event.jd_ut > jd_start
    assert event.wrapper_kind is TransitWrapperKind.PLANET_RETURN
    assert _angle_diff(planet_at(body, event.jd_ut, reader=reader).longitude, natal_lon) < 1e-3


@pytest.mark.requires_ephemeris
def test_halley_return_window_uses_long_period_comet_scale(small_body_reader_pool) -> None:
    jd_start = jd_from_datetime(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc))

    window = transits_module._return_window_days(
        "comet:1P/Halley",
        TransitComputationPolicy(),
        jd_start=jd_start,
        reader=small_body_reader_pool,
    )

    assert window > 40_000.0


def test_last_new_moon_private_helper_preserves_complete_search_truth(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    anchor_jd = 100.0
    expected_root = 98.25
    policy = TransitComputationPolicy(
        syzygy=SyzygySearchPolicy(
            scan_step_days=1.0,
            solver_tolerance_days=1e-5,
        ),
    )

    monkeypatch.setattr(
        transits_module,
        "_sun_moon_elongation",
        lambda jd, reader: jd - expected_root,
    )

    root, truth = transits_module._last_new_moon_search_truth(
        anchor_jd,
        reader=object(),
        policy=policy,
    )

    assert root == truth.crossing_jd_ut
    assert root == pytest.approx(expected_root, abs=policy.syzygy.solver_tolerance_days)
    assert truth.search_start_jd_ut == 98.0
    assert truth.search_end_jd_ut == anchor_jd
    assert truth.step_days == policy.syzygy.scan_step_days
    assert 98.0 <= truth.bracket_start_jd_ut <= root
    assert root <= truth.bracket_end_jd_ut <= 99.0
    assert (
        truth.bracket_end_jd_ut - truth.bracket_start_jd_ut
        < policy.syzygy.solver_tolerance_days
    )
    assert truth.solver_tolerance_days == policy.syzygy.solver_tolerance_days
    assert root < anchor_jd


def test_last_full_moon_private_helper_preserves_complete_search_truth(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    anchor_jd = 100.0
    expected_root = 99.5
    policy = TransitComputationPolicy(
        syzygy=SyzygySearchPolicy(
            scan_step_days=1.0,
            solver_tolerance_days=1e-5,
        ),
    )

    def _full_moon_elongation(jd: float, reader: object) -> float:
        unwrapped = 181.0 + 2.0 * (jd - anchor_jd)
        return (unwrapped + 180.0) % 360.0 - 180.0

    monkeypatch.setattr(
        transits_module,
        "_sun_moon_elongation",
        _full_moon_elongation,
    )

    root, truth = transits_module._last_full_moon_search_truth(
        anchor_jd,
        reader=object(),
        policy=policy,
    )

    assert root == truth.crossing_jd_ut
    assert root == pytest.approx(expected_root, abs=policy.syzygy.solver_tolerance_days)
    assert truth.search_start_jd_ut == 99.0
    assert truth.search_end_jd_ut == anchor_jd
    assert truth.step_days == policy.syzygy.scan_step_days
    assert 99.0 <= truth.bracket_start_jd_ut <= root
    assert root <= truth.bracket_end_jd_ut <= 100.0
    assert (
        truth.bracket_end_jd_ut - truth.bracket_start_jd_ut
        < policy.syzygy.solver_tolerance_days
    )
    assert truth.solver_tolerance_days == policy.syzygy.solver_tolerance_days
    assert root < anchor_jd


@pytest.mark.parametrize(
    ("helper_name", "target_elongation"),
    [
        ("_last_new_moon_search_truth", 0.0),
        ("_last_full_moon_search_truth", 180.0),
    ],
)
def test_last_phase_private_helpers_accept_exact_interior_scan_boundary(
    monkeypatch: pytest.MonkeyPatch,
    helper_name: str,
    target_elongation: float,
) -> None:
    anchor_jd = 100.0
    exact_root = 99.0
    policy = TransitComputationPolicy(
        syzygy=SyzygySearchPolicy(
            scan_step_days=1.0,
            solver_tolerance_days=1e-5,
        ),
    )

    def _boundary_elongation(jd: float, reader: object) -> float:
        offset = jd - exact_root
        return (target_elongation + offset + 180.0) % 360.0 - 180.0

    monkeypatch.setattr(
        transits_module,
        "_sun_moon_elongation",
        _boundary_elongation,
    )

    helper = getattr(transits_module, helper_name)
    root, truth = helper(anchor_jd, reader=object(), policy=policy)

    assert root == exact_root
    assert truth.search_start_jd_ut == exact_root
    assert truth.search_end_jd_ut == anchor_jd
    assert truth.bracket_start_jd_ut == exact_root
    assert truth.bracket_end_jd_ut == exact_root
    assert truth.crossing_jd_ut == exact_root
    assert truth.step_days == policy.syzygy.scan_step_days
    assert truth.solver_tolerance_days == policy.syzygy.solver_tolerance_days


@pytest.mark.parametrize(
    ("helper_name", "target_elongation"),
    [
        ("_last_new_moon_search_truth", 0.0),
        ("_last_full_moon_search_truth", 180.0),
    ],
)
def test_last_phase_private_helpers_exclude_exact_anchor_boundary(
    monkeypatch: pytest.MonkeyPatch,
    helper_name: str,
    target_elongation: float,
) -> None:
    anchor_jd = 100.0
    preceding_root = 98.0
    policy = TransitComputationPolicy(
        syzygy=SyzygySearchPolicy(
            scan_step_days=1.0,
            solver_tolerance_days=1e-5,
        ),
    )

    def _two_boundary_elongation(jd: float, reader: object) -> float:
        offset = (jd - anchor_jd) * (jd - preceding_root)
        return (target_elongation + offset + 180.0) % 360.0 - 180.0

    monkeypatch.setattr(
        transits_module,
        "_sun_moon_elongation",
        _two_boundary_elongation,
    )

    helper = getattr(transits_module, helper_name)
    root, truth = helper(anchor_jd, reader=object(), policy=policy)

    assert root == preceding_root
    assert truth.crossing_jd_ut == preceding_root
    assert truth.bracket_start_jd_ut == preceding_root
    assert truth.bracket_end_jd_ut == preceding_root
    assert root < anchor_jd


def test_public_last_phase_functions_delegate_without_changing_return_shape(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    policy = TransitComputationPolicy()
    reader = object()
    calls: list[tuple[str, float, object | None, object | None]] = []

    def _truth(root: float) -> CrossingSearchTruth:
        return CrossingSearchTruth(
            search_start_jd_ut=90.0,
            search_end_jd_ut=100.0,
            step_days=1.0,
            bracket_start_jd_ut=root - 1e-7,
            bracket_end_jd_ut=root + 1e-7,
            crossing_jd_ut=root,
            solver_tolerance_days=1e-6,
        )

    def _new(
        jd: float,
        supplied_reader: object | None,
        supplied_policy: object | None,
    ) -> tuple[float, CrossingSearchTruth]:
        calls.append(("new", jd, supplied_reader, supplied_policy))
        return 95.0, _truth(95.0)

    def _full(
        jd: float,
        supplied_reader: object | None,
        supplied_policy: object | None,
    ) -> tuple[float, CrossingSearchTruth]:
        calls.append(("full", jd, supplied_reader, supplied_policy))
        return 97.0, _truth(97.0)

    monkeypatch.setattr(transits_module, "_last_new_moon_search_truth", _new)
    monkeypatch.setattr(transits_module, "_last_full_moon_search_truth", _full)

    new_root = last_new_moon(100.0, reader=reader, policy=policy)
    full_root = last_full_moon(100.0, reader=reader, policy=policy)

    assert new_root == 95.0
    assert full_root == 97.0
    assert isinstance(new_root, float)
    assert isinstance(full_root, float)
    assert calls == [
        ("new", 100.0, reader, policy),
        ("full", 100.0, reader, policy),
    ]


def test_prenatal_syzygy_delegates_to_both_truth_helpers_before_selection(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []
    reader = object()
    reader_calls = 0

    def _reader() -> object:
        nonlocal reader_calls
        reader_calls += 1
        return reader

    def _truth(root: float) -> CrossingSearchTruth:
        return CrossingSearchTruth(
            search_start_jd_ut=90.0,
            search_end_jd_ut=100.0,
            step_days=1.0,
            bracket_start_jd_ut=root - 1e-7,
            bracket_end_jd_ut=root + 1e-7,
            crossing_jd_ut=root,
            solver_tolerance_days=1e-6,
        )

    def _new(
        jd: float,
        supplied_reader: object,
        policy: object,
    ) -> tuple[float, CrossingSearchTruth]:
        calls.append("new")
        assert jd == 100.0
        assert supplied_reader is reader
        assert isinstance(policy, TransitComputationPolicy)
        return 95.0, _truth(95.0)

    def _full(
        jd: float,
        supplied_reader: object,
        policy: object,
    ) -> tuple[float, CrossingSearchTruth]:
        calls.append("full")
        assert jd == 100.0
        assert supplied_reader is reader
        assert isinstance(policy, TransitComputationPolicy)
        return 97.0, _truth(97.0)

    monkeypatch.setattr(transits_module, "get_reader", _reader)
    monkeypatch.setattr(transits_module, "_last_new_moon_search_truth", _new)
    monkeypatch.setattr(transits_module, "_last_full_moon_search_truth", _full)

    result = prenatal_syzygy(100.0, policy=TransitComputationPolicy())

    assert result == (97.0, "Full Moon")
    assert isinstance(result, tuple)
    assert calls == ["new", "full"]
    assert reader_calls == 1


@pytest.mark.requires_ephemeris
def test_last_new_moon_and_full_moon_hit_expected_syzygies() -> None:
    ref = jd_from_datetime(datetime(2024, 4, 20, 0, 0, tzinfo=timezone.utc))

    jd_nm = last_new_moon(ref)
    jd_fm = last_full_moon(ref)
    jd_nm_truth, nm_truth = transits_module._last_new_moon_search_truth(ref)
    jd_fm_truth, fm_truth = transits_module._last_full_moon_search_truth(ref)

    nm_sep = _angle_diff(
        planet_at(Body.MOON, jd_nm).longitude,
        planet_at(Body.SUN, jd_nm).longitude,
    )
    fm_sep = _angle_diff(
        planet_at(Body.MOON, jd_fm).longitude,
        (planet_at(Body.SUN, jd_fm).longitude + 180.0) % 360.0,
    )

    assert jd_nm < ref
    assert jd_fm < ref
    assert jd_nm == jd_nm_truth == nm_truth.crossing_jd_ut
    assert jd_fm == jd_fm_truth == fm_truth.crossing_jd_ut
    assert nm_truth.search_start_jd_ut <= nm_truth.bracket_start_jd_ut
    assert nm_truth.bracket_end_jd_ut <= nm_truth.search_end_jd_ut == ref
    assert fm_truth.search_start_jd_ut <= fm_truth.bracket_start_jd_ut
    assert fm_truth.bracket_end_jd_ut <= fm_truth.search_end_jd_ut == ref
    assert (
        nm_truth.bracket_end_jd_ut - nm_truth.bracket_start_jd_ut
        < nm_truth.solver_tolerance_days
    )
    assert (
        fm_truth.bracket_end_jd_ut - fm_truth.bracket_start_jd_ut
        < fm_truth.solver_tolerance_days
    )
    assert nm_sep < 1e-3
    assert fm_sep < 1e-3


@pytest.mark.requires_ephemeris
def test_prenatal_syzygy_returns_latest_of_new_or_full_moon() -> None:
    ref = jd_from_datetime(datetime(2024, 4, 20, 0, 0, tzinfo=timezone.utc))

    jd_syzygy, phase = prenatal_syzygy(ref)
    jd_nm = last_new_moon(ref)
    jd_fm = last_full_moon(ref)

    assert phase in {"New Moon", "Full Moon"}
    assert jd_syzygy == max(jd_nm, jd_fm)


def test_find_lunar_phases_rejects_inverted_range() -> None:
    with pytest.raises(ValueError, match="jd_end must be >="):
        find_lunar_phases(10.0, 9.0)


@pytest.mark.requires_ephemeris
def test_find_lunar_phases_returns_phase_type_and_jd() -> None:
    jd_start = jd_from_datetime(datetime(2024, 4, 1, 0, 0, tzinfo=timezone.utc))
    jd_end = jd_from_datetime(datetime(2024, 4, 30, 0, 0, tzinfo=timezone.utc))

    phases = find_lunar_phases(jd_start, jd_end)

    assert phases
    assert all(isinstance(event, LunarPhaseEvent) for event in phases)
    assert phases == tuple(sorted(phases, key=lambda event: event.jd_ut))
    assert {"New Moon", "First Quarter", "Full Moon", "Last Quarter"} <= {event.phase_type for event in phases}
    assert all(jd_start <= event.jd_ut <= jd_end for event in phases)


@pytest.mark.requires_ephemeris
@pytest.mark.slow
def test_transit_stress_matrix_remains_coherent() -> None:
    transit_cases = [
        (Body.SUN, 0.0, datetime(2024, 3, 15, tzinfo=timezone.utc), datetime(2024, 3, 30, tzinfo=timezone.utc)),
        (Body.MERCURY, 270.0, datetime(2023, 12, 1, tzinfo=timezone.utc), datetime(2024, 1, 20, tzinfo=timezone.utc)),
        (Body.VENUS, 330.0, datetime(2025, 1, 1, tzinfo=timezone.utc), datetime(2025, 2, 28, tzinfo=timezone.utc)),
        (Body.MARS, 120.0, datetime(2024, 5, 1, tzinfo=timezone.utc), datetime(2024, 12, 1, tzinfo=timezone.utc)),
        (Body.JUPITER, 60.0, datetime(2024, 1, 1, tzinfo=timezone.utc), datetime(2025, 6, 1, tzinfo=timezone.utc)),
        (Body.SATURN, 345.0, datetime(2024, 1, 1, tzinfo=timezone.utc), datetime(2024, 12, 31, tzinfo=timezone.utc)),
    ]

    seen_event_fingerprints: set[tuple[str, int, str]] = set()

    for body, target, start_dt, end_dt in transit_cases:
        jd_start = jd_from_datetime(start_dt)
        jd_end = jd_from_datetime(end_dt)

        events = find_transits(body, target, jd_start, jd_end)
        assert events
        assert events == sorted(events, key=lambda e: e.jd_ut)

        if len(events) > 1:
            assert len({round(event.jd_ut, 6) for event in events}) == len(events)

        for event in events:
            assert jd_start <= event.jd_ut <= jd_end
            assert event.direction in {"direct", "retrograde"}
            assert _angle_diff(planet_at(body, event.jd_ut).longitude, target) < 1e-3
            seen_event_fingerprints.add((body, int(round(event.jd_ut)), event.direction))

        first = next_transit(body, target, jd_start, max_days=(jd_end - jd_start) + 1.0)
        assert first is not None
        assert first.jd_ut == pytest.approx(events[0].jd_ut, abs=1e-6)

    assert len(seen_event_fingerprints) >= len(transit_cases)

    ingress_cases = [
        (Body.MERCURY, datetime(2023, 12, 1, tzinfo=timezone.utc), datetime(2024, 1, 20, tzinfo=timezone.utc)),
        (Body.VENUS, datetime(2025, 2, 1, tzinfo=timezone.utc), datetime(2025, 5, 1, tzinfo=timezone.utc)),
        (Body.MARS, datetime(2024, 10, 1, tzinfo=timezone.utc), datetime(2025, 2, 1, tzinfo=timezone.utc)),
    ]

    for body, start_dt, end_dt in ingress_cases:
        jd_start = jd_from_datetime(start_dt)
        jd_end = jd_from_datetime(end_dt)
        ingresses = find_ingresses(body, jd_start, jd_end)

        assert ingresses
        assert ingresses == sorted(ingresses, key=lambda e: e.jd_ut)
        assert len({round(event.jd_ut, 6) for event in ingresses}) == len(ingresses)

        for event in ingresses:
            assert jd_start <= event.jd_ut <= jd_end
            assert _angle_diff(planet_at(body, event.jd_ut).longitude, event.sign_longitude) < 1e-3


@pytest.mark.requires_ephemeris
@pytest.mark.slow
def test_return_and_syzygy_stress_matrix_remains_exact() -> None:
    natal_cases = [
        (Body.SUN, datetime(1990, 7, 11, 12, 0, tzinfo=timezone.utc), datetime(2024, 1, 1, tzinfo=timezone.utc)),
        (Body.MOON, datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc), datetime(2000, 1, 10, tzinfo=timezone.utc)),
        (Body.MERCURY, datetime(1995, 3, 15, 6, 0, tzinfo=timezone.utc), datetime(1995, 3, 16, tzinfo=timezone.utc)),
        (Body.VENUS, datetime(1988, 11, 2, 18, 0, tzinfo=timezone.utc), datetime(1989, 1, 1, tzinfo=timezone.utc)),
        (Body.MARS, datetime(1984, 4, 8, 0, 0, tzinfo=timezone.utc), datetime(1985, 1, 1, tzinfo=timezone.utc)),
    ]

    for body, natal_dt, start_dt in natal_cases:
        natal_lon = planet_at(body, jd_from_datetime(natal_dt)).longitude
        jd_start = jd_from_datetime(start_dt)
        jd_return = planet_return(body, natal_lon, jd_start, direction="either")

        assert jd_return >= jd_start
        assert _angle_diff(planet_at(body, jd_return).longitude, natal_lon) < 1e-3

        if body == Body.SUN:
            expected = solar_return(natal_lon, 2024)
            assert jd_return == pytest.approx(expected, abs=1e-6)
        if body == Body.MOON:
            expected = lunar_return(natal_lon, jd_start)
            assert jd_return == pytest.approx(expected, abs=1e-6)

    syzygy_refs = [
        datetime(2024, 4, 20, tzinfo=timezone.utc),
        datetime(2024, 9, 20, tzinfo=timezone.utc),
        datetime(2025, 1, 20, tzinfo=timezone.utc),
    ]

    for ref_dt in syzygy_refs:
        ref = jd_from_datetime(ref_dt)
        jd_nm = last_new_moon(ref)
        jd_fm = last_full_moon(ref)
        jd_syzygy, phase = prenatal_syzygy(ref)

        assert jd_nm < ref
        assert jd_fm < ref
        assert jd_syzygy == max(jd_nm, jd_fm)
        assert phase == ("New Moon" if jd_nm >= jd_fm else "Full Moon")

        nm_sep = _angle_diff(
            planet_at(Body.MOON, jd_nm).longitude,
            planet_at(Body.SUN, jd_nm).longitude,
        )
        fm_sep = _angle_diff(
            planet_at(Body.MOON, jd_fm).longitude,
            (planet_at(Body.SUN, jd_fm).longitude + 180.0) % 360.0,
        )
        assert nm_sep < 1e-3
        assert fm_sep < 1e-3


@pytest.mark.requires_ephemeris
def test_last_syzygy_with_truth_matches_scalar_syzygy_and_search_truth() -> None:
    ref = jd_from_datetime(datetime(2024, 4, 20, 12, 0, tzinfo=timezone.utc))

    nm = last_new_moon(ref)
    nm_with_truth = last_new_moon_with_truth(ref)
    assert isinstance(nm_with_truth, SyzygySearchWithTruth)
    assert nm_with_truth.jd_ut == nm
    assert nm_with_truth.phase_kind == "New Moon"
    assert nm_with_truth.target_elongation_deg == 0.0
    assert nm_with_truth.reference_frame == "apparent_geocentric_true_ecliptic_of_date"
    assert nm_with_truth.search_truth.crossing_jd_ut == nm
    assert nm_with_truth.search_truth.search_end_jd_ut == ref
    assert (
        nm_with_truth.search_truth.bracket_start_jd_ut
        <= nm_with_truth.jd_ut
        <= nm_with_truth.search_truth.bracket_end_jd_ut
    )

    fm = last_full_moon(ref)
    fm_with_truth = last_full_moon_with_truth(ref)
    assert isinstance(fm_with_truth, SyzygySearchWithTruth)
    assert fm_with_truth.jd_ut == fm
    assert fm_with_truth.phase_kind == "Full Moon"
    assert fm_with_truth.target_elongation_deg == 180.0
    assert fm_with_truth.reference_frame == "apparent_geocentric_true_ecliptic_of_date"
    assert fm_with_truth.search_truth.crossing_jd_ut == fm
    assert fm_with_truth.search_truth.search_end_jd_ut == ref
    assert (
        fm_with_truth.search_truth.bracket_start_jd_ut
        <= fm_with_truth.jd_ut
        <= fm_with_truth.search_truth.bracket_end_jd_ut
    )


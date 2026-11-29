"""Admission tests for named, source-scoped Pancha Pakshi REST routes."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

from moira.pancha_pakshi import (
    PanchaPakshiHalf,
    PanchaPakshiOmission,
    PanchaPakshiPaksha,
    PanchaPakshiWeekday,
    pancha_pakshi_schedule,
)
from moira_server.app import create_app
from moira_server.config import ServerConfig


pytestmark = pytest.mark.loopback

_PROFILE_ID = "agastya_madras_1879_akshara_fixed_clock"


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr("moira_server.app.create_engine", lambda config: object())
    app = create_app(ServerConfig(docs_enabled=False))
    with TestClient(app) as test_client:
        yield test_client


def _assert_validation_envelope(response, *, message_fragment: str) -> None:
    assert response.status_code == 422
    body = response.json()
    assert body["error_code"] == "validation_error"
    assert body["category"] == "input_validation"
    assert body["request_id"]
    assert response.headers["X-Request-ID"] == body["request_id"]
    assert message_fragment in body["message"]


def _fixed_clock_current_cell_selection(*, tail: bool) -> SimpleNamespace:
    schedule = pancha_pakshi_schedule(
        _PROFILE_ID,
        paksha=PanchaPakshiPaksha.PURVA,
        half=PanchaPakshiHalf.DAY,
        weekday=PanchaPakshiWeekday.SUNDAY,
    )
    anchor_jd_tt = 2461241.9998
    tt_minus_ut1_days = 69.0 / 86400.0
    fixed_end_jd_tt = anchor_jd_tt + 0.5
    governing_end_jd_tt = anchor_jd_tt + (13.0 if tail else 11.0) / 24.0
    requested_jd_tt = (
        fixed_end_jd_tt + 0.02 if tail else anchor_jd_tt + 0.01
    )
    current_cell = None
    if not tail:
        nominal_cell = schedule.cells[0]
        current_cell = SimpleNamespace(
            schedule_cell_index=0,
            nominal_cell=nominal_cell,
            start_jd_tt=anchor_jd_tt,
            end_jd_tt=(
                anchor_jd_tt
                + float(nominal_cell.end_nazhigai) / 60.0
            ),
            start_jd_ut1=anchor_jd_tt - tt_minus_ut1_days,
            end_jd_ut1=(
                anchor_jd_tt
                + float(nominal_cell.end_nazhigai) / 60.0
                - tt_minus_ut1_days
            ),
            duration_seconds=nominal_cell.duration_nazhigai * 1440,
            solar_half_relation="within_governing_solar_half",
        )

    context = SimpleNamespace(
        profile_id=_PROFILE_ID,
        requested_jd_ut1=requested_jd_tt - tt_minus_ut1_days,
        latitude=13.0827,
        longitude=80.2707,
        paksha=PanchaPakshiPaksha.PURVA,
        half=PanchaPakshiHalf.DAY,
        weekday=PanchaPakshiWeekday.SUNDAY,
    )
    materialization = SimpleNamespace(
        context=context,
        anchor_jd_tt=anchor_jd_tt,
        anchor_jd_ut1=anchor_jd_tt - tt_minus_ut1_days,
        governing_solar_half_end_jd_tt=governing_end_jd_tt,
        governing_solar_half_end_jd_ut1=(
            governing_end_jd_tt - tt_minus_ut1_days
        ),
        fixed_end_jd_tt=fixed_end_jd_tt,
        fixed_end_jd_ut1=fixed_end_jd_tt - tt_minus_ut1_days,
        signed_fixed_end_minus_solar_end_seconds_tt=(
            fixed_end_jd_tt - governing_end_jd_tt
        )
        * 86400.0,
        solar_boundary_relation=(
            "ends_before_solar_boundary" if tail else "ends_after_solar_boundary"
        ),
    )
    policy = SimpleNamespace(
        policy_id="fixed_clock_current_cell_half_open_solar_precedence_v1",
        materialization_policy_id=(
            "fixed_24_minute_nazhigai_from_local_solar_half_start_v1"
        ),
        paksha_basis="caller_supplied_source_label",
        selection_time_scale="reader_bound_tt",
        interval_ownership="half_open",
        solar_half_precedence="resolve_governing_solar_half_before_selection",
        membership_tolerance_seconds=0.0,
        unmaterialized_solar_half_tail="explicit_no_current_cell",
        solar_end_clipping="none",
        fixed_span_wrap="none",
        fixed_span_repeat="none",
        solar_proportional_scaling_status="not_performed",
        astronomical_paksha_inference_status="not_performed",
    )
    return SimpleNamespace(
        materialization=materialization,
        policy=policy,
        requested_jd_tt=requested_jd_tt,
        selection_status=(
            "unmaterialized_solar_half_tail" if tail else "selected"
        ),
        current_cell=current_cell,
        provenance=replace(
            schedule.provenance,
            astronomical_routing_status=(
                "fixed_clock_current_cell_selection_performed_"
                "paksha_caller_supplied_no_scaling_or_inference"
            ),
        ),
    )


def _solar_proportional_materialization() -> SimpleNamespace:
    schedule = pancha_pakshi_schedule(
        _PROFILE_ID,
        paksha=PanchaPakshiPaksha.PURVA,
        half=PanchaPakshiHalf.DAY,
        weekday=PanchaPakshiWeekday.SUNDAY,
    )
    anchor_jd_tt = 2461241.9998
    tt_minus_ut1_days = 69.0 / 86400.0
    solar_half_duration_seconds_tt = 11.0 * 3600.0
    solar_half_days_tt = solar_half_duration_seconds_tt / 86400.0
    governing_end_jd_tt = anchor_jd_tt + solar_half_days_tt
    context = SimpleNamespace(
        profile_id=_PROFILE_ID,
        requested_jd_ut1=2461242.1667,
        latitude=13.0827,
        longitude=80.2707,
        sunrise_jd_ut1=anchor_jd_tt - tt_minus_ut1_days,
        sunset_jd_ut1=governing_end_jd_tt - tt_minus_ut1_days,
        next_sunrise_jd_ut1=(
            governing_end_jd_tt - tt_minus_ut1_days + 13.0 / 24.0
        ),
        paksha=PanchaPakshiPaksha.PURVA,
        half=PanchaPakshiHalf.DAY,
        weekday=PanchaPakshiWeekday.SUNDAY,
        policy=SimpleNamespace(
            policy_id="local_solar_day_explicit_paksha_v1",
            paksha_basis="caller_supplied_source_label",
            solar_day_basis="topocentric_sunrise_to_next_sunrise",
            solar_event_altitude_deg=-0.833,
            observer_elevation_m=0.0,
            solar_altitude_refraction_mode=(
                "unrefracted_signal_standard_refraction_and_semidiameter_in_threshold"
            ),
            half_basis="topocentric_sunrise_sunset",
            weekday_basis="local_mean_solar_time_at_governing_sunrise",
            offset_materialization_status="not_performed",
        ),
        nominal_schedule=schedule,
        provenance=replace(
            schedule.provenance,
            astronomical_routing_status=(
                "local_solar_half_and_weekday_performed_paksha_caller_supplied"
            ),
        ),
    )
    cells = []
    for index, nominal_cell in enumerate(schedule.cells):
        start_fraction = nominal_cell.start_nazhigai / schedule.span_nazhigai
        end_fraction = nominal_cell.end_nazhigai / schedule.span_nazhigai
        span_fraction = nominal_cell.duration_nazhigai / schedule.span_nazhigai
        cells.append(
            SimpleNamespace(
                schedule_cell_index=index,
                nominal_cell=nominal_cell,
                start_offset_fraction=start_fraction,
                end_offset_fraction=end_fraction,
                span_fraction=span_fraction,
                start_jd_tt=(
                    anchor_jd_tt + float(start_fraction) * solar_half_days_tt
                ),
                end_jd_tt=(
                    anchor_jd_tt + float(end_fraction) * solar_half_days_tt
                ),
                start_jd_ut1=(
                    anchor_jd_tt
                    + float(start_fraction) * solar_half_days_tt
                    - tt_minus_ut1_days
                ),
                end_jd_ut1=(
                    anchor_jd_tt
                    + float(end_fraction) * solar_half_days_tt
                    - tt_minus_ut1_days
                ),
                duration_seconds_tt=(
                    float(span_fraction) * solar_half_duration_seconds_tt
                ),
            )
        )
    policy = SimpleNamespace(
        policy_id=(
            "solar_proportional_nominal_offsets_over_governing_half_tt_v1"
        ),
        paksha_basis="caller_supplied_source_label",
        solar_context_basis="topocentric_sunrise_to_next_sunrise",
        day_anchor="governing_topocentric_sunrise",
        night_anchor="governing_topocentric_sunset",
        nominal_offset_basis="exact_fraction_of_nominal_schedule_span",
        mapping_time_scale="reader_bound_tt",
        published_endpoint_time_scale="ut1",
        endpoint_mapping=(
            "independent_anchor_plus_fraction_of_governing_solar_half"
        ),
        endpoint_closure="exact_anchor_and_governing_solar_half_end",
        interval_ownership="half_open",
        solar_end_clipping="none",
        solar_half_wrap="none",
        solar_half_repeat="none",
        fixed_nazhigai_seconds_status="not_used",
        current_cell_status="not_performed",
        astronomical_paksha_inference_status="not_performed",
    )
    declared_omissions = tuple(
        omission
        for omission in schedule.provenance.declared_omissions
        if omission.feature != "seasonal_scaling"
    ) + (
        PanchaPakshiOmission(
            feature="source_attested_solar_proportional_materialization",
            status="omitted",
            reason=(
                "The 1879 witness does not attest solar-proportional scaling; "
                "Moira Stage 2D performs a separately admitted modern "
                "proportional composition under its explicit policy."
            ),
        ),
    )
    return SimpleNamespace(
        context=context,
        policy=policy,
        anchor_jd_tt=anchor_jd_tt,
        anchor_jd_ut1=anchor_jd_tt - tt_minus_ut1_days,
        governing_solar_half_end_jd_tt=governing_end_jd_tt,
        governing_solar_half_end_jd_ut1=(
            governing_end_jd_tt - tt_minus_ut1_days
        ),
        solar_half_duration_seconds_tt=solar_half_duration_seconds_tt,
        cells=tuple(cells),
        provenance=replace(
            schedule.provenance,
            declared_omissions=declared_omissions,
            astronomical_routing_status=(
                "solar_proportional_materialization_performed_"
                "paksha_caller_supplied_no_current_cell_or_inference"
            ),
        ),
    )


def _solar_proportional_current_cell_selection() -> SimpleNamespace:
    materialization = _solar_proportional_materialization()
    current_cell = materialization.cells[0]
    requested_jd_tt = (
        current_cell.start_jd_tt + current_cell.end_jd_tt
    ) / 2.0
    materialization.context.requested_jd_ut1 = (
        materialization.anchor_jd_ut1
        + (requested_jd_tt - materialization.anchor_jd_tt)
    )
    return SimpleNamespace(
        materialization=materialization,
        policy=SimpleNamespace(
            policy_id=(
                "solar_proportional_current_cell_half_open_"
                "solar_precedence_v1"
            ),
            materialization_policy_id=(
                "solar_proportional_nominal_offsets_over_governing_half_tt_v1"
            ),
            paksha_basis="caller_supplied_source_label",
            selection_time_scale="reader_bound_tt",
            interval_ownership="half_open",
            solar_half_precedence=(
                "resolve_governing_solar_half_before_selection"
            ),
            membership_tolerance_seconds=0.0,
            coverage_requirement="complete_governing_solar_half",
            required_match_count=1,
            unmaterialized_solar_half_tail_status="not_applicable",
            invalid_match_policy="fail_closed",
            fixed_clock_mixing_status="not_performed",
            astronomical_paksha_inference_status="not_performed",
        ),
        requested_jd_tt=requested_jd_tt,
        selection_status="selected",
        current_cell=current_cell,
        provenance=replace(
            materialization.provenance,
            astronomical_routing_status=(
                "solar_proportional_current_cell_selection_performed_"
                "paksha_caller_supplied_no_fixed_clock_mixing_or_inference"
            ),
        ),
    )


def test_profiles_and_profile_info_expose_source_scope_without_a_default(
    client: TestClient,
) -> None:
    profiles = client.get("/v1/pancha-pakshi/profiles")

    assert profiles.status_code == 200
    catalog = profiles.json()
    assert catalog["default_profile_selected"] is False
    assert catalog["total"] == len(catalog["profiles"]) == 8
    descriptor = next(item for item in catalog["profiles"] if item["profile_id"] == _PROFILE_ID)
    assert descriptor["admission_status"] == "source_scoped_public"
    assert descriptor["default_selection_allowed"] is False
    assert set(descriptor["capabilities"]) >= {
        "aksara_identity",
        "nominal_schedule",
        "directed_relationships",
    }
    natal_descriptor = next(
        item
        for item in catalog["profiles"]
        if item["profile_id"]
        == "bogamuni_chennai_2024_nakshatra_natal_identity"
    )
    assert natal_descriptor["product_kind"] == "natal_moon_bird_identity"
    assert natal_descriptor["capabilities"] == [
        "nakshatra_bird_mapping",
        "natal_identity",
    ]
    assert natal_descriptor["default_selection_allowed"] is False
    sookshma_descriptor = next(
        item
        for item in catalog["profiles"]
        if item["profile_id"]
        == "bogamuni_chennai_2024_sookshma_temporal_selector"
    )
    assert sookshma_descriptor["product_kind"] == (
        "sookshma_temporal_selector"
    )
    assert sookshma_descriptor["capabilities"] == [
        "sookshma_temporal_selection"
    ]
    assert sookshma_descriptor["default_selection_allowed"] is False

    response = client.get(f"/v1/pancha-pakshi/profiles/{_PROFILE_ID}")

    assert response.status_code == 200
    body = response.json()
    provenance = body["provenance"]
    assert provenance["profile_id"] == _PROFILE_ID
    assert provenance["astronomical_routing_status"] == "not_performed"
    assert provenance["default_selection_allowed"] is False
    assert body["source_locators"]
    assert {item["feature"] for item in provenance["declared_omissions"]} >= {
        "natal_mapping",
        "scoring",
        "seasonal_scaling",
    }


def test_aksara_identity_route_is_explicit_and_not_natal(client: TestClient) -> None:
    response = client.post(
        "/v1/pancha-pakshi/identity/aksara",
        json={"profile_id": _PROFILE_ID, "initial_vowel": "A"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["profile_id"] == _PROFILE_ID
    assert body["bird"] == "vulture"
    assert body["is_natal_moon_identity"] is False
    assert body["source_locators"]
    assert body["provenance"]["astronomical_routing_status"] == "not_performed"


def test_nominal_schedule_preserves_exact_fractional_time_and_source_context(
    client: TestClient,
) -> None:
    response = client.post(
        "/v1/pancha-pakshi/schedule/nominal",
        json={
            "profile_id": _PROFILE_ID,
            "paksha": "purva",
            "half": "day",
            "weekday": "sunday",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["temporal_model_kind"] == "fixed_nominal_nazhigai_halves"
    assert body["span_nazhigai"] == {"numerator": 30, "denominator": 1}
    assert len(body["cells"]) == 25
    first = body["cells"][0]
    assert first["start_nazhigai"] == {"numerator": 0, "denominator": 1}
    assert first["duration_nazhigai"] == {"numerator": 5, "denominator": 4}
    assert first["source_locators"]
    assert body["provenance"]["astronomical_routing_status"] == "not_performed"


def test_local_solar_context_route_is_policy_explicit_and_does_not_materialize_offsets(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    schedule = pancha_pakshi_schedule(
        _PROFILE_ID,
        paksha=PanchaPakshiPaksha.PURVA,
        half=PanchaPakshiHalf.DAY,
        weekday=PanchaPakshiWeekday.SUNDAY,
    )
    context = SimpleNamespace(
        profile_id=_PROFILE_ID,
        requested_jd_ut1=2461242.1667,
        latitude=13.0827,
        longitude=80.2707,
        sunrise_jd_ut1=2461241.999,
        sunset_jd_ut1=2461242.499,
        next_sunrise_jd_ut1=2461242.999,
        paksha=PanchaPakshiPaksha.PURVA,
        half=PanchaPakshiHalf.DAY,
        weekday=PanchaPakshiWeekday.SUNDAY,
        policy=SimpleNamespace(
            policy_id="local_solar_day_explicit_paksha_v1",
            paksha_basis="caller_supplied_source_label",
            solar_day_basis="topocentric_sunrise_to_next_sunrise",
            solar_event_altitude_deg=-0.833,
            observer_elevation_m=0.0,
            solar_altitude_refraction_mode=(
                "unrefracted_signal_standard_refraction_and_semidiameter_in_threshold"
            ),
            half_basis="topocentric_sunrise_sunset",
            weekday_basis="local_mean_solar_time_at_governing_sunrise",
            offset_materialization_status="not_performed",
        ),
        nominal_schedule=schedule,
        provenance=replace(
            schedule.provenance,
            astronomical_routing_status=(
                "local_solar_half_and_weekday_performed_paksha_caller_supplied"
            ),
        ),
    )
    calls = []

    def compute(_engine, request):
        calls.append(request)
        return context

    monkeypatch.setattr(
        "moira_server.routers.pancha_pakshi.compute_local_solar_context",
        compute,
    )
    response = client.post(
        "/v1/pancha-pakshi/context/local-solar",
        json={
            "profile_id": _PROFILE_ID,
            "dt": "2026-07-20T12:00:00-04:00",
            "latitude": 13.0827,
            "longitude": 80.2707,
            "paksha": "purva",
            "policy_id": "local_solar_day_explicit_paksha_v1",
        },
    )

    assert response.status_code == 200
    assert len(calls) == 1
    assert calls[0].dt.isoformat() == "2026-07-20T16:00:00+00:00"
    body = response.json()
    assert body["requested_jd_ut1"] == context.requested_jd_ut1
    assert body["half"] == "day"
    assert body["weekday"] == "sunday"
    assert body["policy"]["paksha_basis"] == "caller_supplied_source_label"
    assert body["policy"]["observer_elevation_m"] == 0.0
    assert body["policy"]["solar_altitude_refraction_mode"] == (
        "unrefracted_signal_standard_refraction_and_semidiameter_in_threshold"
    )
    assert body["policy"]["offset_materialization_status"] == "not_performed"
    assert body["nominal_schedule"]["paksha"] == "purva"
    assert body["provenance"]["astronomical_routing_status"] == (
        "local_solar_half_and_weekday_performed_paksha_caller_supplied"
    )


def test_local_solar_context_route_rejects_implicit_policy_naive_time_and_extra_routing(
    client: TestClient,
) -> None:
    base = {
        "profile_id": _PROFILE_ID,
        "dt": "2026-07-20T16:00:00Z",
        "latitude": 13.0827,
        "longitude": 80.2707,
        "paksha": "purva",
        "policy_id": "local_solar_day_explicit_paksha_v1",
    }
    missing_policy = client.post(
        "/v1/pancha-pakshi/context/local-solar",
        json={key: value for key, value in base.items() if key != "policy_id"},
    )
    wrong_policy = client.post(
        "/v1/pancha-pakshi/context/local-solar",
        json={**base, "policy_id": "ambient_default"},
    )
    naive_time = client.post(
        "/v1/pancha-pakshi/context/local-solar",
        json={**base, "dt": "2026-07-20T16:00:00"},
    )
    extra_half = client.post(
        "/v1/pancha-pakshi/context/local-solar",
        json={**base, "half": "day"},
    )
    extra_elevation = client.post(
        "/v1/pancha-pakshi/context/local-solar",
        json={**base, "observer_elevation_m": 100.0},
    )
    bad_latitude = client.post(
        "/v1/pancha-pakshi/context/local-solar",
        json={**base, "latitude": 90.1},
    )

    _assert_validation_envelope(missing_policy, message_fragment="Field required")
    _assert_validation_envelope(wrong_policy, message_fragment="local_solar_day_explicit_paksha_v1")
    _assert_validation_envelope(naive_time, message_fragment="timezone-aware")
    _assert_validation_envelope(extra_half, message_fragment="Extra inputs are not permitted")
    _assert_validation_envelope(
        extra_elevation,
        message_fragment="Extra inputs are not permitted",
    )
    _assert_validation_envelope(bad_latitude, message_fragment="less than or equal to 90")


def test_fixed_clock_materialization_route_serializes_explicit_policy_and_cells(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    schedule = pancha_pakshi_schedule(
        _PROFILE_ID,
        paksha=PanchaPakshiPaksha.PURVA,
        half=PanchaPakshiHalf.DAY,
        weekday=PanchaPakshiWeekday.SUNDAY,
    )
    context = SimpleNamespace(
        profile_id=_PROFILE_ID,
        requested_jd_ut1=2461242.1667,
        latitude=13.0827,
        longitude=80.2707,
        sunrise_jd_ut1=2461241.999,
        sunset_jd_ut1=2461242.499,
        next_sunrise_jd_ut1=2461242.999,
        paksha=PanchaPakshiPaksha.PURVA,
        half=PanchaPakshiHalf.DAY,
        weekday=PanchaPakshiWeekday.SUNDAY,
        policy=SimpleNamespace(
            policy_id="local_solar_day_explicit_paksha_v1",
            paksha_basis="caller_supplied_source_label",
            solar_day_basis="topocentric_sunrise_to_next_sunrise",
            solar_event_altitude_deg=-0.833,
            observer_elevation_m=0.0,
            solar_altitude_refraction_mode=(
                "unrefracted_signal_standard_refraction_and_semidiameter_in_threshold"
            ),
            half_basis="topocentric_sunrise_sunset",
            weekday_basis="local_mean_solar_time_at_governing_sunrise",
            offset_materialization_status="not_performed",
        ),
        nominal_schedule=schedule,
        provenance=replace(
            schedule.provenance,
            astronomical_routing_status=(
                "local_solar_half_and_weekday_performed_paksha_caller_supplied"
            ),
        ),
    )
    anchor_jd_tt = 2461241.9998
    tt_minus_ut1_days = 69.0 / 86400.0
    cells = tuple(
        SimpleNamespace(
            schedule_cell_index=index,
            nominal_cell=cell,
            start_jd_tt=anchor_jd_tt + float(cell.start_nazhigai) / 60.0,
            end_jd_tt=anchor_jd_tt + float(cell.end_nazhigai) / 60.0,
            start_jd_ut1=(
                anchor_jd_tt
                + float(cell.start_nazhigai) / 60.0
                - tt_minus_ut1_days
            ),
            end_jd_ut1=(
                anchor_jd_tt
                + float(cell.end_nazhigai) / 60.0
                - tt_minus_ut1_days
            ),
            duration_seconds=cell.duration_nazhigai * 1440,
            solar_half_relation="within_governing_solar_half",
        )
        for index, cell in enumerate(schedule.cells)
    )
    materialization = SimpleNamespace(
        context=context,
        policy=SimpleNamespace(
            policy_id=(
                "fixed_24_minute_nazhigai_from_local_solar_half_start_v1"
            ),
            paksha_basis="caller_supplied_source_label",
            solar_context_basis="topocentric_sunrise_to_next_sunrise",
            day_anchor="governing_topocentric_sunrise",
            night_anchor="governing_topocentric_sunset",
            nazhigai_seconds=1440,
            half_span_nazhigai=30,
            half_span_seconds=43200,
            offset_arithmetic_time_scale="reader_bound_tt",
            published_endpoint_time_scale="ut1",
            interval_ownership="half_open",
            solar_end_clipping="none",
            topology_metric="fixed_end_jd_tt_minus_solar_end_jd_tt",
            topology_coalescence_seconds=0.0001,
            current_cell_status="not_performed",
            solar_proportional_scaling_status="not_performed",
        ),
        anchor_jd_tt=anchor_jd_tt,
        anchor_jd_ut1=anchor_jd_tt - tt_minus_ut1_days,
        governing_solar_half_end_jd_tt=2461242.4998,
        governing_solar_half_end_jd_ut1=2461242.499,
        fixed_end_jd_tt=anchor_jd_tt + 0.5,
        fixed_end_jd_ut1=anchor_jd_tt + 0.5 - tt_minus_ut1_days,
        signed_fixed_end_minus_solar_end_seconds_tt=0.0,
        solar_boundary_relation="ends_at_solar_boundary",
        cells=cells,
        provenance=replace(
            schedule.provenance,
            astronomical_routing_status=(
                "fixed_clock_materialization_performed_paksha_caller_supplied_no_current_cell"
            ),
        ),
    )
    calls = []

    def compute(_engine, request):
        calls.append(request)
        return materialization

    monkeypatch.setattr(
        "moira_server.routers.pancha_pakshi.compute_fixed_clock_materialization",
        compute,
    )
    response = client.post(
        "/v1/pancha-pakshi/schedule/fixed-clock",
        json={
            "profile_id": _PROFILE_ID,
            "dt": "2026-07-20T12:00:00-04:00",
            "latitude": 13.0827,
            "longitude": 80.2707,
            "paksha": "purva",
            "policy_id": (
                "fixed_24_minute_nazhigai_from_local_solar_half_start_v1"
            ),
        },
    )

    assert response.status_code == 200
    assert len(calls) == 1
    assert calls[0].dt.isoformat() == "2026-07-20T16:00:00+00:00"
    body = response.json()
    assert body["local_solar_context"]["policy"]["offset_materialization_status"] == (
        "not_performed"
    )
    assert body["policy"]["offset_arithmetic_time_scale"] == "reader_bound_tt"
    assert body["policy"]["published_endpoint_time_scale"] == "ut1"
    assert body["policy"]["nazhigai_seconds"] == 1440
    assert body["policy"]["half_span_nazhigai"] == 30
    assert body["policy"]["half_span_seconds"] == 43200
    assert body["policy"]["solar_end_clipping"] == "none"
    assert body["policy"]["topology_metric"] == (
        "fixed_end_jd_tt_minus_solar_end_jd_tt"
    )
    assert body["anchor_jd_tt"] == materialization.anchor_jd_tt
    assert body["anchor_jd_ut1"] == materialization.anchor_jd_ut1
    assert body["governing_solar_half_end_jd_tt"] == (
        materialization.governing_solar_half_end_jd_tt
    )
    assert body["fixed_end_jd_ut1"] == materialization.fixed_end_jd_ut1
    assert body["signed_fixed_end_minus_solar_end_seconds_tt"] == 0.0
    assert body["solar_boundary_relation"] == "ends_at_solar_boundary"
    assert len(body["cells"]) == 25
    first = body["cells"][0]
    assert first["schedule_cell_index"] == 0
    assert first["nominal_cell"]["start_nazhigai"] == {
        "numerator": 0,
        "denominator": 1,
    }
    assert first["duration_seconds"] == {"numerator": 1800, "denominator": 1}
    assert first["solar_half_relation"] == "within_governing_solar_half"
    assert "current_cell" not in body
    assert body["provenance"]["astronomical_routing_status"] == (
        "fixed_clock_materialization_performed_paksha_caller_supplied_no_current_cell"
    )


def test_fixed_clock_materialization_route_rejects_implicit_or_scaling_policy(
    client: TestClient,
) -> None:
    base = {
        "profile_id": _PROFILE_ID,
        "dt": "2026-07-20T16:00:00Z",
        "latitude": 13.0827,
        "longitude": 80.2707,
        "paksha": "purva",
        "policy_id": "fixed_24_minute_nazhigai_from_local_solar_half_start_v1",
    }
    missing_policy = client.post(
        "/v1/pancha-pakshi/schedule/fixed-clock",
        json={key: value for key, value in base.items() if key != "policy_id"},
    )
    wrong_policy = client.post(
        "/v1/pancha-pakshi/schedule/fixed-clock",
        json={**base, "policy_id": "solar_proportional_actual_half_v1"},
    )
    naive_time = client.post(
        "/v1/pancha-pakshi/schedule/fixed-clock",
        json={**base, "dt": "2026-07-20T16:00:00"},
    )
    scaling_input = client.post(
        "/v1/pancha-pakshi/schedule/fixed-clock",
        json={**base, "solar_proportional_scaling": True},
    )
    current_cell_input = client.post(
        "/v1/pancha-pakshi/schedule/fixed-clock",
        json={**base, "current_cell": True},
    )

    _assert_validation_envelope(missing_policy, message_fragment="Field required")
    _assert_validation_envelope(
        wrong_policy,
        message_fragment="fixed_24_minute_nazhigai_from_local_solar_half_start_v1",
    )
    _assert_validation_envelope(naive_time, message_fragment="timezone-aware")
    _assert_validation_envelope(
        scaling_input,
        message_fragment="Extra inputs are not permitted",
    )
    _assert_validation_envelope(
        current_cell_input,
        message_fragment="Extra inputs are not permitted",
    )


def test_fixed_clock_current_cell_route_returns_one_bounded_selected_cell(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selection = _fixed_clock_current_cell_selection(tail=False)
    calls = []

    def compute(_engine, request):
        calls.append(request)
        return selection

    monkeypatch.setattr(
        "moira_server.routers.pancha_pakshi.compute_fixed_clock_current_cell",
        compute,
    )
    response = client.post(
        "/v1/pancha-pakshi/schedule/fixed-clock/current-cell",
        json={
            "profile_id": _PROFILE_ID,
            "dt": "2026-07-20T12:00:00-04:00",
            "latitude": 13.0827,
            "longitude": 80.2707,
            "paksha": "purva",
            "policy_id": (
                "fixed_clock_current_cell_half_open_solar_precedence_v1"
            ),
        },
    )

    assert response.status_code == 200
    assert len(calls) == 1
    assert calls[0].dt.isoformat() == "2026-07-20T16:00:00+00:00"
    body = response.json()
    assert body["profile_id"] == _PROFILE_ID
    assert body["requested_jd_ut1"] == (
        selection.materialization.context.requested_jd_ut1
    )
    assert body["requested_jd_tt"] == selection.requested_jd_tt
    assert body["latitude"] == 13.0827
    assert body["longitude"] == 80.2707
    assert body["paksha"] == "purva"
    assert body["half"] == "day"
    assert body["weekday"] == "sunday"
    assert body["policy"] == {
        "policy_id": "fixed_clock_current_cell_half_open_solar_precedence_v1",
        "materialization_policy_id": (
            "fixed_24_minute_nazhigai_from_local_solar_half_start_v1"
        ),
        "paksha_basis": "caller_supplied_source_label",
        "selection_time_scale": "reader_bound_tt",
        "interval_ownership": "half_open",
        "solar_half_precedence": (
            "resolve_governing_solar_half_before_selection"
        ),
        "membership_tolerance_seconds": 0.0,
        "unmaterialized_solar_half_tail": "explicit_no_current_cell",
        "solar_end_clipping": "none",
        "fixed_span_wrap": "none",
        "fixed_span_repeat": "none",
        "solar_proportional_scaling_status": "not_performed",
        "astronomical_paksha_inference_status": "not_performed",
    }
    assert body["selection_status"] == "selected"
    assert body["current_cell"]["schedule_cell_index"] == 0
    assert body["current_cell"]["duration_seconds"] == {
        "numerator": 1800,
        "denominator": 1,
    }
    assert "cells" not in body
    assert "local_solar_context" not in body
    assert "materialization" not in body


def test_fixed_clock_current_cell_route_preserves_unmaterialized_tail(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selection = _fixed_clock_current_cell_selection(tail=True)
    monkeypatch.setattr(
        "moira_server.routers.pancha_pakshi.compute_fixed_clock_current_cell",
        lambda _engine, _request: selection,
    )
    response = client.post(
        "/v1/pancha-pakshi/schedule/fixed-clock/current-cell",
        json={
            "profile_id": _PROFILE_ID,
            "dt": "2026-07-20T16:00:00Z",
            "latitude": 13.0827,
            "longitude": 80.2707,
            "paksha": "purva",
            "policy_id": (
                "fixed_clock_current_cell_half_open_solar_precedence_v1"
            ),
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["selection_status"] == "unmaterialized_solar_half_tail"
    assert body["current_cell"] is None
    assert body["solar_boundary_relation"] == "ends_before_solar_boundary"
    assert body["fixed_end_jd_tt"] < body["requested_jd_tt"]
    assert body["requested_jd_tt"] < body["governing_solar_half_end_jd_tt"]
    assert "cells" not in body
    assert "local_solar_context" not in body
    assert "materialization" not in body


def test_fixed_clock_current_cell_route_rejects_implicit_or_ambient_policy(
    client: TestClient,
) -> None:
    path = "/v1/pancha-pakshi/schedule/fixed-clock/current-cell"
    base = {
        "profile_id": _PROFILE_ID,
        "dt": "2026-07-20T16:00:00Z",
        "latitude": 13.0827,
        "longitude": 80.2707,
        "paksha": "purva",
        "policy_id": "fixed_clock_current_cell_half_open_solar_precedence_v1",
    }
    responses = (
        (
            client.post(
                path,
                json={key: value for key, value in base.items() if key != "policy_id"},
            ),
            "Field required",
        ),
        (
            client.post(path, json={**base, "policy_id": "ambient_current_cell"}),
            "fixed_clock_current_cell_half_open_solar_precedence_v1",
        ),
        (
            client.post(path, json={**base, "dt": "2026-07-20T16:00:00"}),
            "timezone-aware",
        ),
        (
            client.post(path, json={**base, "solar_proportional_scaling": True}),
            "Extra inputs are not permitted",
        ),
        (
            client.post(path, json={**base, "wrap_fixed_span": True}),
            "Extra inputs are not permitted",
        ),
        (
            client.post(path, json={**base, "latitude": -90.1}),
            "greater than or equal to -90",
        ),
    )
    for response, message_fragment in responses:
        _assert_validation_envelope(
            response,
            message_fragment=message_fragment,
        )


def test_solar_proportional_route_serializes_exact_full_half_materialization(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    materialization = _solar_proportional_materialization()
    calls = []

    def compute(_engine, request):
        calls.append(request)
        return materialization

    monkeypatch.setattr(
        "moira_server.routers.pancha_pakshi."
        "compute_solar_proportional_materialization",
        compute,
    )
    response = client.post(
        "/v1/pancha-pakshi/schedule/solar-proportional",
        json={
            "profile_id": _PROFILE_ID,
            "dt": "2026-07-20T12:00:00-04:00",
            "latitude": 13.0827,
            "longitude": 80.2707,
            "paksha": "purva",
            "policy_id": (
                "solar_proportional_nominal_offsets_over_governing_half_tt_v1"
            ),
        },
    )

    assert response.status_code == 200
    assert len(calls) == 1
    assert calls[0].dt.isoformat() == "2026-07-20T16:00:00+00:00"
    body = response.json()
    assert body["local_solar_context"]["half"] == "day"
    assert body["local_solar_context"]["weekday"] == "sunday"
    assert body["policy"] == {
        "policy_id": (
            "solar_proportional_nominal_offsets_over_governing_half_tt_v1"
        ),
        "paksha_basis": "caller_supplied_source_label",
        "solar_context_basis": "topocentric_sunrise_to_next_sunrise",
        "day_anchor": "governing_topocentric_sunrise",
        "night_anchor": "governing_topocentric_sunset",
        "nominal_offset_basis": "exact_fraction_of_nominal_schedule_span",
        "mapping_time_scale": "reader_bound_tt",
        "published_endpoint_time_scale": "ut1",
        "endpoint_mapping": (
            "independent_anchor_plus_fraction_of_governing_solar_half"
        ),
        "endpoint_closure": "exact_anchor_and_governing_solar_half_end",
        "interval_ownership": "half_open",
        "solar_end_clipping": "none",
        "solar_half_wrap": "none",
        "solar_half_repeat": "none",
        "fixed_nazhigai_seconds_status": "not_used",
        "current_cell_status": "not_performed",
        "astronomical_paksha_inference_status": "not_performed",
    }
    assert body["solar_half_duration_seconds_tt"] == 39600.0
    assert len(body["cells"]) == 25
    first = body["cells"][0]
    last = body["cells"][-1]
    assert first["start_offset_fraction"] == {
        "numerator": 0,
        "denominator": 1,
    }
    assert first["end_offset_fraction"] == {
        "numerator": 1,
        "denominator": 24,
    }
    assert first["span_fraction"] == first["end_offset_fraction"]
    assert first["duration_seconds_tt"] == 1650.0
    assert last["end_offset_fraction"] == {
        "numerator": 1,
        "denominator": 1,
    }
    assert body["anchor_jd_tt"] == first["start_jd_tt"]
    assert body["governing_solar_half_end_jd_tt"] == last["end_jd_tt"]
    assert "current_cell" not in body
    provenance = body["provenance"]
    assert "solar_proportional_materialization" in provenance["capabilities"]
    omissions = {item["feature"]: item for item in provenance["declared_omissions"]}
    assert "seasonal_scaling" not in omissions
    assert omissions["source_attested_solar_proportional_materialization"][
        "status"
    ] == "omitted"
    assert provenance["astronomical_routing_status"] == (
        "solar_proportional_materialization_performed_"
        "paksha_caller_supplied_no_current_cell_or_inference"
    )


def test_solar_proportional_route_rejects_implicit_or_mixed_timing_policy(
    client: TestClient,
) -> None:
    path = "/v1/pancha-pakshi/schedule/solar-proportional"
    base = {
        "profile_id": _PROFILE_ID,
        "dt": "2026-07-20T16:00:00Z",
        "latitude": 13.0827,
        "longitude": 80.2707,
        "paksha": "purva",
        "policy_id": (
            "solar_proportional_nominal_offsets_over_governing_half_tt_v1"
        ),
    }
    responses = (
        (
            client.post(
                path,
                json={key: value for key, value in base.items() if key != "policy_id"},
            ),
            "Field required",
        ),
        (
            client.post(
                path,
                json={
                    **base,
                    "policy_id": (
                        "fixed_24_minute_nazhigai_from_local_solar_half_start_v1"
                    ),
                },
            ),
            "solar_proportional_nominal_offsets_over_governing_half_tt_v1",
        ),
        (
            client.post(path, json={**base, "dt": "2026-07-20T16:00:00"}),
            "timezone-aware",
        ),
        (
            client.post(path, json={**base, "current_cell": True}),
            "Extra inputs are not permitted",
        ),
        (
            client.post(path, json={**base, "nazhigai_seconds": 1440}),
            "Extra inputs are not permitted",
        ),
        (
            client.post(path, json={**base, "solar_half_wrap": "repeat"}),
            "Extra inputs are not permitted",
        ),
    )
    for response, message_fragment in responses:
        _assert_validation_envelope(
            response,
            message_fragment=message_fragment,
        )


def test_solar_proportional_current_cell_route_returns_one_selected_cell(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    selection = _solar_proportional_current_cell_selection()
    calls = []

    def compute(_engine, request):
        calls.append(request)
        return selection

    monkeypatch.setattr(
        "moira_server.routers.pancha_pakshi."
        "compute_solar_proportional_current_cell",
        compute,
    )
    response = client.post(
        "/v1/pancha-pakshi/schedule/solar-proportional/current-cell",
        json={
            "profile_id": _PROFILE_ID,
            "dt": "2026-07-20T12:00:00-04:00",
            "latitude": 13.0827,
            "longitude": 80.2707,
            "paksha": "purva",
            "policy_id": (
                "solar_proportional_current_cell_half_open_"
                "solar_precedence_v1"
            ),
        },
    )

    assert response.status_code == 200
    assert len(calls) == 1
    assert calls[0].dt.isoformat() == "2026-07-20T16:00:00+00:00"
    body = response.json()
    assert body["profile_id"] == _PROFILE_ID
    assert body["requested_jd_ut1"] == (
        selection.materialization.context.requested_jd_ut1
    )
    assert body["requested_jd_tt"] == selection.requested_jd_tt
    assert body["latitude"] == 13.0827
    assert body["longitude"] == 80.2707
    assert body["paksha"] == "purva"
    assert body["half"] == "day"
    assert body["weekday"] == "sunday"
    assert body["policy"] == {
        "policy_id": (
            "solar_proportional_current_cell_half_open_solar_precedence_v1"
        ),
        "materialization_policy_id": (
            "solar_proportional_nominal_offsets_over_governing_half_tt_v1"
        ),
        "paksha_basis": "caller_supplied_source_label",
        "selection_time_scale": "reader_bound_tt",
        "interval_ownership": "half_open",
        "solar_half_precedence": (
            "resolve_governing_solar_half_before_selection"
        ),
        "membership_tolerance_seconds": 0.0,
        "coverage_requirement": "complete_governing_solar_half",
        "required_match_count": 1,
        "unmaterialized_solar_half_tail_status": "not_applicable",
        "invalid_match_policy": "fail_closed",
        "fixed_clock_mixing_status": "not_performed",
        "astronomical_paksha_inference_status": "not_performed",
    }
    assert body["solar_half_duration_seconds_tt"] == 39600.0
    assert body["selection_status"] == "selected"
    assert body["current_cell"]["schedule_cell_index"] == 0
    assert body["current_cell"]["start_offset_fraction"] == {
        "numerator": 0,
        "denominator": 1,
    }
    assert body["current_cell"]["end_offset_fraction"] == {
        "numerator": 1,
        "denominator": 24,
    }
    assert "cells" not in body
    assert "local_solar_context" not in body
    assert "materialization" not in body
    assert body["provenance"]["astronomical_routing_status"] == (
        "solar_proportional_current_cell_selection_performed_"
        "paksha_caller_supplied_no_fixed_clock_mixing_or_inference"
    )


def test_solar_proportional_current_cell_route_rejects_implicit_or_mixed_policy(
    client: TestClient,
) -> None:
    path = "/v1/pancha-pakshi/schedule/solar-proportional/current-cell"
    base = {
        "profile_id": _PROFILE_ID,
        "dt": "2026-07-20T16:00:00Z",
        "latitude": 13.0827,
        "longitude": 80.2707,
        "paksha": "purva",
        "policy_id": (
            "solar_proportional_current_cell_half_open_solar_precedence_v1"
        ),
    }
    responses = (
        (
            client.post(
                path,
                json={key: value for key, value in base.items() if key != "policy_id"},
            ),
            "Field required",
        ),
        (
            client.post(
                path,
                json={
                    **base,
                    "policy_id": (
                        "solar_proportional_nominal_offsets_over_"
                        "governing_half_tt_v1"
                    ),
                },
            ),
            "solar_proportional_current_cell_half_open_solar_precedence_v1",
        ),
        (
            client.post(
                path,
                json={
                    **base,
                    "policy_id": (
                        "fixed_clock_current_cell_half_open_solar_precedence_v1"
                    ),
                },
            ),
            "solar_proportional_current_cell_half_open_solar_precedence_v1",
        ),
        (
            client.post(path, json={**base, "dt": "2026-07-20T16:00:00"}),
            "timezone-aware",
        ),
        (
            client.post(path, json={**base, "latitude": -90.1}),
            "greater than or equal to -90",
        ),
        (
            client.post(path, json={**base, "longitude": 180.1}),
            "less than or equal to 180",
        ),
        (
            client.post(path, json={**base, "current_cell": True}),
            "Extra inputs are not permitted",
        ),
        (
            client.post(path, json={**base, "half": "day"}),
            "Extra inputs are not permitted",
        ),
        (
            client.post(path, json={**base, "membership_tolerance_seconds": 1}),
            "Extra inputs are not permitted",
        ),
        (
            client.post(path, json={**base, "solar_half_wrap": "repeat"}),
            "Extra inputs are not permitted",
        ),
        (
            client.post(path, json={**base, "infer_paksha": True}),
            "Extra inputs are not permitted",
        ),
        (
            client.post(path, json={**base, "natal_bird": "owl"}),
            "Extra inputs are not permitted",
        ),
    )
    for response, message_fragment in responses:
        _assert_validation_envelope(
            response,
            message_fragment=message_fragment,
        )


def test_directed_relationship_route_does_not_infer_reciprocity(client: TestClient) -> None:
    response = client.post(
        "/v1/pancha-pakshi/relationships/directed",
        json={"profile_id": _PROFILE_ID, "subject": "owl", "target": "peacock"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["relation"] == "friend"
    assert body["is_reciprocal_inference"] is False
    assert body["source_locators"]


def test_routes_reject_implicit_profiles_and_unadmitted_context(client: TestClient) -> None:
    missing_profile = client.post(
        "/v1/pancha-pakshi/identity/aksara",
        json={"initial_vowel": "A"},
    )
    extra_astronomy = client.post(
        "/v1/pancha-pakshi/schedule/nominal",
        json={
            "profile_id": _PROFILE_ID,
            "paksha": "purva",
            "half": "day",
            "weekday": "sunday",
            "jd": 2451545.0,
        },
    )
    self_relation = client.post(
        "/v1/pancha-pakshi/relationships/directed",
        json={"profile_id": _PROFILE_ID, "subject": "crow", "target": "crow"},
    )
    unknown_profile = client.get("/v1/pancha-pakshi/profiles/not-a-profile")
    unmapped_symbol = client.post(
        "/v1/pancha-pakshi/identity/aksara",
        json={"profile_id": _PROFILE_ID, "initial_vowel": "Y"},
    )

    _assert_validation_envelope(missing_profile, message_fragment="Field required")
    _assert_validation_envelope(extra_astronomy, message_fragment="Extra inputs are not permitted")
    _assert_validation_envelope(self_relation, message_fragment="self-relation")
    _assert_validation_envelope(unknown_profile, message_fragment="no default canon")
    _assert_validation_envelope(unmapped_symbol, message_fragment="not explicitly mapped")


def test_adhikara_route_requires_explicit_inputs_and_preserves_the_source(
    client: TestClient,
) -> None:
    route = "/v1/pancha-pakshi/roles/adhikara"
    payload = {
        "profile_id": "sarasvati_mahal_thanjavur_2014_adhikara_bird_mapping",
        "profile_paksha": "amara",
        "half": "day",
        "weekday": "wednesday",
    }
    response = client.post(route, json=payload)
    assert response.status_code == 200, response.text
    assert response.json()["bird"] == "crow"
    assert response.json()["source_locators"][1]["url"].endswith("#page=256")
    assert response.json()["provenance"]["capabilities"] == ["adhikara_bird_mapping"]
    assert client.post(route, json={**payload, "half": "night"}).json()["bird"] == "owl"
    assert client.post(route, json={**payload, "profile_id": _PROFILE_ID}).status_code == 422
    missing_half = {key: value for key, value in payload.items() if key != "half"}
    assert client.post(route, json=missing_half).status_code == 422
    assert client.post(route, json={**payload, "score": True}).status_code == 422


def test_sookshma_bird_selection_matches_printed_boundary(client: TestClient) -> None:
    route = "/v1/pancha-pakshi/sookshma/bird-select"
    payload = {
        "profile_id": "sarasvati_mahal_thanjavur_2014_sookshma_bird_selector",
        "policy_id": "sarasvati_mahal_2014_waxing_night_sookshma_v1",
        "subject_bird": "vulture",
        "parent_activity": "die",
        "elapsed_nazhigai": {"numerator": 3, "denominator": 2},
    }
    response = client.post(route, json=payload)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["birds_by_ordinal"] == ["vulture", "peacock", "cock", "crow", "owl"]
    assert result["selected_bird"] == "peacock"
    assert result["timing"]["selected_ordinal"] == 2
    assert result["timing"]["selected_interval"]["activity"] == "walk"
    assert result["source_locators"][1]["url"].endswith("#page=151")
    assert result["provenance"]["capabilities"] == ["sookshma_bird_selection"]
    missing_subject = {key: value for key, value in payload.items() if key != "subject_bird"}
    assert client.post(route, json=missing_subject).status_code == 422
    other_policy = {**payload, "policy_id": "bogamuni_2024_weighted_sookshma_samam_v1"}
    assert client.post(route, json=other_policy).status_code == 422
    assert client.post(route, json={**payload, "weekday": "sunday"}).status_code == 422


def test_sarasvati_nominal_schedule_keeps_the_corrected_cock_labels(
    client: TestClient,
) -> None:
    route = "/v1/pancha-pakshi/schedule/sarasvati-nominal"
    payload = {
        "profile_id": "sarasvati_mahal_thanjavur_2014_nominal_schedule",
        "profile_paksha": "amara",
        "half": "day",
        "weekday": "tuesday",
    }
    response = client.post(route, json=payload)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["adhikara_bird"] == "cock"
    assert result["samams"][3] == {
        "samam_index": 4,
        "start_nazhigai": 18,
        "end_nazhigai": 24,
        "activities_by_bird": {
            "cock": "rule",
            "owl": "walk",
            "peacock": "eat",
            "crow": "die",
            "vulture": "sleep",
        },
    }
    assert result["samams"][4]["activities_by_bird"]["cock"] == "walk"
    assert result["samams"][4]["end_nazhigai"] == 30
    assert result["provenance"]["capabilities"] == ["sarasvati_nominal_schedule"]
    assert "sarasvati_2014_nominal_p145" in {
        locator["locator_id"] for locator in result["source_locators"]
    }
    assert (
        client.post(route, json={**payload, "profile_id": _PROFILE_ID}).status_code
        == 422
    )
    assert client.post(route, json={**payload, "jd_ut1": 2451545.0}).status_code == 422
    missing_half = {key: value for key, value in payload.items() if key != "half"}
    assert client.post(route, json=missing_half).status_code == 422


def test_sarasvati_schedule_sookshma_uses_the_corrected_parent(
    client: TestClient,
) -> None:
    route = "/v1/pancha-pakshi/sookshma/sarasvati-schedule-select"
    payload = {
        "schedule_profile_id": "sarasvati_mahal_thanjavur_2014_nominal_schedule",
        "selector_profile_id": "sarasvati_mahal_thanjavur_2014_sookshma_bird_selector",
        "profile_paksha": "amara",
        "half": "day",
        "weekday": "tuesday",
        "samam_index": 4,
        "subject_bird": "cock",
        "elapsed_nazhigai": {"numerator": 3, "denominator": 4},
    }
    response = client.post(route, json=payload)
    assert response.status_code == 200, response.text
    body = response.json()
    assert (
        body["composition_policy_id"]
        == "sarasvati_mahal_2014_schedule_samam_to_sookshma_v1"
    )
    assert body["samam_index"] == 4
    assert body["schedule"]["samams"][3]["activities_by_bird"]["cock"] == "rule"
    selected = body["sookshma_selection"]
    assert selected["subject_bird"] == "cock"
    assert selected["selected_bird"] == "owl"
    assert selected["timing"]["parent_activity"] == "rule"
    assert selected["timing"]["selected_interval"]["activity"] == "walk"
    assert selected["timing"]["elapsed_nazhigai"] == payload["elapsed_nazhigai"]
    assert (
        selected["timing"]["policy"]["policy_id"]
        == "sarasvati_mahal_2014_waning_day_sookshma_v1"
    )
    assert (
        body["schedule"]["provenance"]["profile_id"] == payload["schedule_profile_id"]
    )
    assert selected["provenance"]["profile_id"] == payload["selector_profile_id"]
    assert "sarasvati_2014_nominal_p145" in {
        locator["locator_id"] for locator in body["schedule"]["source_locators"]
    }
    for invalid in (
        {"schedule_profile_id": _PROFILE_ID},
        {"parent_activity": "walk"},
        {"selector_policy_id": "sarasvati_mahal_2014_waning_night_sookshma_v1"},
        {"elapsed_nazhigai": {"numerator": 6, "denominator": 1}},
        {"elapsed_nazhigai": {"numerator": 6, "denominator": 8}},
        {"samam_index": True},
    ):
        assert client.post(route, json={**payload, **invalid}).status_code == 422
    for required in ("schedule_profile_id", "selector_profile_id"):
        assert (
            client.post(
                route,
                json={key: value for key, value in payload.items() if key != required},
            ).status_code
            == 422
        )


def test_pancha_pakshi_routes_are_registered(client: TestClient) -> None:
    paths = {
        route.path
        for route in client.app.routes
        if route.path.startswith("/v1/pancha-pakshi/")
    }

    assert len(paths) == 23
    assert paths == {
        "/v1/pancha-pakshi/profiles",
        "/v1/pancha-pakshi/profiles/{profile_id}",
        "/v1/pancha-pakshi/constitution/uromarisi",
        "/v1/pancha-pakshi/identity/aksara",
        "/v1/pancha-pakshi/identity/natal-moon",
        "/v1/pancha-pakshi/mappings/nakshatra-bird",
        "/v1/pancha-pakshi/context/astronomical-paksha",
        "/v1/pancha-pakshi/schedule/fixed-clock",
        "/v1/pancha-pakshi/schedule/fixed-clock/current-cell",
        "/v1/pancha-pakshi/schedule/first-eat-bird",
        "/v1/pancha-pakshi/schedule/nominal",
        "/v1/pancha-pakshi/schedule/sarasvati-nominal",
        "/v1/pancha-pakshi/schedule/solar-proportional",
        "/v1/pancha-pakshi/schedule/solar-proportional/current-cell",
        "/v1/pancha-pakshi/context/local-solar",
        "/v1/pancha-pakshi/relationships/directed",
        "/v1/pancha-pakshi/roles/padu",
        "/v1/pancha-pakshi/roles/adhikara",
        "/v1/pancha-pakshi/sookshma/select",
        "/v1/pancha-pakshi/sookshma/bird-select",
        "/v1/pancha-pakshi/sookshma/schedule-select",
        "/v1/pancha-pakshi/sookshma/sarasvati-schedule-select",
        "/v1/pancha-pakshi/sookshma/civil-time-select",
    }


def test_pancha_pakshi_openapi_is_strict_typed_and_source_scoped(
    client: TestClient,
) -> None:
    schema = client.app.openapi()
    components = schema["components"]["schemas"]

    assert "pancha-pakshi" in {tag["name"] for tag in schema["tags"]}
    request = components["PanchaPakshiNominalScheduleRequest"]
    assert request["additionalProperties"] is False
    assert set(request["required"]) == {
        "profile_id",
        "paksha",
        "half",
        "weekday",
    }
    assert components["PanchaPakshiPaksha"]["enum"] == ["purva", "amara"]
    assert components["PanchaPakshiHalf"]["enum"] == ["day", "night"]
    assert components["PanchaPakshiRelation"]["enum"] == ["friend", "enemy"]
    assert components["PanchaPakshiAdmissionStatus"]["enum"] == [
        "research_only",
        "source_scoped_public",
        "corroborated_public",
    ]
    fraction = components["PanchaPakshiFractionResponse"]
    assert set(fraction["required"]) == {"numerator", "denominator"}
    assert fraction["properties"]["denominator"]["exclusiveMinimum"] == 0
    context_request = components["PanchaPakshiLocalSolarContextRequest"]
    assert context_request["additionalProperties"] is False
    assert set(context_request["required"]) == {
        "profile_id",
        "dt",
        "latitude",
        "longitude",
        "paksha",
        "policy_id",
    }
    assert context_request["properties"]["dt"]["format"] == "date-time"
    assert context_request["properties"]["policy_id"]["const"] == (
        "local_solar_day_explicit_paksha_v1"
    )
    policy = components["PanchaPakshiLocalSolarContextPolicyResponse"]
    assert policy["properties"]["offset_materialization_status"]["const"] == (
        "not_performed"
    )
    assert policy["properties"]["solar_altitude_refraction_mode"]["const"] == (
        "unrefracted_signal_standard_refraction_and_semidiameter_in_threshold"
    )
    fixed_request = components["PanchaPakshiFixedClockMaterializationRequest"]
    assert fixed_request["additionalProperties"] is False
    assert set(fixed_request["required"]) == {
        "profile_id",
        "dt",
        "latitude",
        "longitude",
        "paksha",
        "policy_id",
    }
    assert fixed_request["properties"]["dt"]["format"] == "date-time"
    assert fixed_request["properties"]["policy_id"]["const"] == (
        "fixed_24_minute_nazhigai_from_local_solar_half_start_v1"
    )
    fixed_policy = components[
        "PanchaPakshiFixedClockMaterializationPolicyResponse"
    ]
    assert fixed_policy["additionalProperties"] is False
    assert fixed_policy["properties"]["nazhigai_seconds"]["const"] == 1440
    assert fixed_policy["properties"]["half_span_seconds"]["const"] == 43200
    assert fixed_policy["properties"]["offset_arithmetic_time_scale"]["const"] == (
        "reader_bound_tt"
    )
    assert fixed_policy["properties"]["solar_end_clipping"]["const"] == "none"
    assert fixed_policy["properties"]["current_cell_status"]["const"] == (
        "not_performed"
    )
    fixed_cell = components["PanchaPakshiFixedClockCellResponse"]
    assert fixed_cell["properties"]["schedule_cell_index"]["minimum"] == 0
    assert set(fixed_cell["required"]) == {
        "schedule_cell_index",
        "nominal_cell",
        "start_jd_tt",
        "end_jd_tt",
        "start_jd_ut1",
        "end_jd_ut1",
        "duration_seconds",
        "solar_half_relation",
    }
    assert components["PanchaPakshiSolarBoundaryRelation"]["enum"] == [
        "ends_before_solar_boundary",
        "ends_at_solar_boundary",
        "ends_after_solar_boundary",
    ]
    assert components["PanchaPakshiMaterializedCellRelation"]["enum"] == [
        "within_governing_solar_half",
        "crosses_governing_solar_half_end",
        "after_governing_solar_half",
    ]
    current_request = components["PanchaPakshiFixedClockCurrentCellRequest"]
    assert current_request["additionalProperties"] is False
    assert set(current_request["required"]) == {
        "profile_id",
        "dt",
        "latitude",
        "longitude",
        "paksha",
        "policy_id",
    }
    assert current_request["properties"]["dt"]["format"] == "date-time"
    assert current_request["properties"]["policy_id"]["const"] == (
        "fixed_clock_current_cell_half_open_solar_precedence_v1"
    )
    current_policy = components[
        "PanchaPakshiFixedClockCurrentCellSelectionPolicyResponse"
    ]
    assert current_policy["additionalProperties"] is False
    assert current_policy["properties"]["materialization_policy_id"]["const"] == (
        "fixed_24_minute_nazhigai_from_local_solar_half_start_v1"
    )
    assert current_policy["properties"]["selection_time_scale"]["const"] == (
        "reader_bound_tt"
    )
    assert current_policy["properties"]["interval_ownership"]["const"] == (
        "half_open"
    )
    assert current_policy["properties"]["membership_tolerance_seconds"][
        "const"
    ] == 0.0
    assert current_policy["properties"]["unmaterialized_solar_half_tail"][
        "const"
    ] == "explicit_no_current_cell"
    assert current_policy["properties"]["fixed_span_wrap"]["const"] == "none"
    assert current_policy["properties"]["fixed_span_repeat"]["const"] == "none"
    current_response = components["PanchaPakshiFixedClockCurrentCellResponse"]
    assert current_response["additionalProperties"] is False
    assert set(current_response["required"]) == {
        "profile_id",
        "requested_jd_ut1",
        "requested_jd_tt",
        "latitude",
        "longitude",
        "paksha",
        "half",
        "weekday",
        "policy",
        "anchor_jd_tt",
        "anchor_jd_ut1",
        "governing_solar_half_end_jd_tt",
        "governing_solar_half_end_jd_ut1",
        "fixed_end_jd_tt",
        "fixed_end_jd_ut1",
        "signed_fixed_end_minus_solar_end_seconds_tt",
        "solar_boundary_relation",
        "selection_status",
        "current_cell",
        "provenance",
    }
    current_cell_schema = current_response["properties"]["current_cell"]
    assert {item.get("type") for item in current_cell_schema["anyOf"]} == {
        None,
        "null",
    }
    assert components["PanchaPakshiCurrentCellSelectionStatus"]["enum"] == [
        "selected",
        "unmaterialized_solar_half_tail",
    ]
    proportional_request = components[
        "PanchaPakshiSolarProportionalMaterializationRequest"
    ]
    assert proportional_request["additionalProperties"] is False
    assert set(proportional_request["required"]) == {
        "profile_id",
        "dt",
        "latitude",
        "longitude",
        "paksha",
        "policy_id",
    }
    assert proportional_request["properties"]["dt"]["format"] == "date-time"
    assert proportional_request["properties"]["policy_id"]["const"] == (
        "solar_proportional_nominal_offsets_over_governing_half_tt_v1"
    )
    proportional_policy = components[
        "PanchaPakshiSolarProportionalMaterializationPolicyResponse"
    ]
    assert proportional_policy["additionalProperties"] is False
    assert proportional_policy["properties"]["nominal_offset_basis"]["const"] == (
        "exact_fraction_of_nominal_schedule_span"
    )
    assert proportional_policy["properties"]["mapping_time_scale"]["const"] == (
        "reader_bound_tt"
    )
    assert proportional_policy["properties"]["endpoint_mapping"]["const"] == (
        "independent_anchor_plus_fraction_of_governing_solar_half"
    )
    assert proportional_policy["properties"]["endpoint_closure"]["const"] == (
        "exact_anchor_and_governing_solar_half_end"
    )
    assert proportional_policy["properties"]["fixed_nazhigai_seconds_status"][
        "const"
    ] == "not_used"
    assert proportional_policy["properties"]["current_cell_status"]["const"] == (
        "not_performed"
    )
    proportional_cell = components["PanchaPakshiSolarProportionalCellResponse"]
    assert proportional_cell["additionalProperties"] is False
    assert proportional_cell["properties"]["schedule_cell_index"]["minimum"] == 0
    assert proportional_cell["properties"]["duration_seconds_tt"][
        "exclusiveMinimum"
    ] == 0.0
    assert set(proportional_cell["required"]) == {
        "schedule_cell_index",
        "nominal_cell",
        "start_offset_fraction",
        "end_offset_fraction",
        "span_fraction",
        "start_jd_tt",
        "end_jd_tt",
        "start_jd_ut1",
        "end_jd_ut1",
        "duration_seconds_tt",
    }
    proportional_response = components[
        "PanchaPakshiSolarProportionalMaterializationResponse"
    ]
    assert proportional_response["additionalProperties"] is False
    assert set(proportional_response["required"]) == {
        "local_solar_context",
        "policy",
        "anchor_jd_tt",
        "anchor_jd_ut1",
        "governing_solar_half_end_jd_tt",
        "governing_solar_half_end_jd_ut1",
        "solar_half_duration_seconds_tt",
        "cells",
        "provenance",
    }
    assert proportional_response["properties"]["solar_half_duration_seconds_tt"][
        "exclusiveMinimum"
    ] == 0.0
    assert "current_cell" not in proportional_response["properties"]
    proportional_current_request = components[
        "PanchaPakshiSolarProportionalCurrentCellRequest"
    ]
    assert proportional_current_request["additionalProperties"] is False
    assert set(proportional_current_request["required"]) == {
        "profile_id",
        "dt",
        "latitude",
        "longitude",
        "paksha",
        "policy_id",
    }
    assert proportional_current_request["properties"]["dt"]["format"] == (
        "date-time"
    )
    assert proportional_current_request["properties"]["policy_id"]["const"] == (
        "solar_proportional_current_cell_half_open_solar_precedence_v1"
    )
    proportional_current_policy = components[
        "PanchaPakshiSolarProportionalCurrentCellSelectionPolicyResponse"
    ]
    assert proportional_current_policy["additionalProperties"] is False
    assert set(proportional_current_policy["required"]) == {
        "policy_id",
        "materialization_policy_id",
        "paksha_basis",
        "selection_time_scale",
        "interval_ownership",
        "solar_half_precedence",
        "membership_tolerance_seconds",
        "coverage_requirement",
        "required_match_count",
        "unmaterialized_solar_half_tail_status",
        "invalid_match_policy",
        "fixed_clock_mixing_status",
        "astronomical_paksha_inference_status",
    }
    assert proportional_current_policy["properties"]["policy_id"]["const"] == (
        "solar_proportional_current_cell_half_open_solar_precedence_v1"
    )
    assert proportional_current_policy["properties"]["materialization_policy_id"][
        "const"
    ] == "solar_proportional_nominal_offsets_over_governing_half_tt_v1"
    assert proportional_current_policy["properties"]["selection_time_scale"][
        "const"
    ] == "reader_bound_tt"
    assert proportional_current_policy["properties"]["interval_ownership"][
        "const"
    ] == "half_open"
    assert proportional_current_policy["properties"][
        "membership_tolerance_seconds"
    ]["const"] == 0.0
    assert proportional_current_policy["properties"]["coverage_requirement"][
        "const"
    ] == "complete_governing_solar_half"
    assert proportional_current_policy["properties"]["required_match_count"][
        "const"
    ] == 1
    assert proportional_current_policy["properties"][
        "unmaterialized_solar_half_tail_status"
    ]["const"] == "not_applicable"
    assert proportional_current_policy["properties"]["invalid_match_policy"][
        "const"
    ] == "fail_closed"
    proportional_current_response = components[
        "PanchaPakshiSolarProportionalCurrentCellResponse"
    ]
    assert proportional_current_response["additionalProperties"] is False
    assert set(proportional_current_response["required"]) == {
        "profile_id",
        "requested_jd_ut1",
        "requested_jd_tt",
        "latitude",
        "longitude",
        "paksha",
        "half",
        "weekday",
        "policy",
        "anchor_jd_tt",
        "anchor_jd_ut1",
        "governing_solar_half_end_jd_tt",
        "governing_solar_half_end_jd_ut1",
        "solar_half_duration_seconds_tt",
        "selection_status",
        "current_cell",
        "provenance",
    }
    assert proportional_current_response["properties"]["selection_status"][
        "const"
    ] == "selected"
    assert proportional_current_response["properties"]["current_cell"] == {
        "$ref": "#/components/schemas/PanchaPakshiSolarProportionalCellResponse"
    }

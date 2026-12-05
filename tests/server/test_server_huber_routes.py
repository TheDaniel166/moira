"""P12-07 direct Huber route admission tests."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from moira.constants import HouseSystem
from moira.houses import HouseCusps, classify_house_system
from moira.huber import PHI, PHI_COMPLEMENT, age_point, dynamic_intensity, house_zones
from moira_server.app import create_app
from moira_server.config import ServerConfig


pytestmark = pytest.mark.loopback


class _FakeEngine:
    pass


def _frame_payload(*, system: str = HouseSystem.KOCH) -> dict[str, object]:
    return {
        "cusps": [float(i * 30) for i in range(12)],
        "asc": 0.0,
        "mc": 270.0,
        "armc": 270.0,
        "system": system,
    }


def _house_frame(*, system: str = HouseSystem.KOCH) -> dict[str, object]:
    return {"source": "direct_cusps", "direct": _frame_payload(system=system)}


def _cusps(*, system: str = HouseSystem.KOCH) -> HouseCusps:
    return HouseCusps(
        system=system,
        cusps=tuple(float(i * 30) for i in range(12)),
        asc=0.0,
        mc=270.0,
        armc=270.0,
        effective_system=system,
        classification=classify_house_system(system),
    )


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr("moira_server.app.create_engine", lambda config: _FakeEngine())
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


def test_huber_house_chart_route_uses_caller_koch_frame(client: TestClient) -> None:
    response = client.post(
        "/v1/huber/house-chart",
        json={"house_frame": _house_frame(), "points": {"Sun": 15, "Moon": 75}},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["kind"] == "house"
    assert payload["positions"][1]["house"] == 3
    assert payload["aspects"][0]["angle_deg"] == 60
    assert payload["house_frame_provenance"]["house_frame_source"] == "caller_supplied"
    assert payload["house_frame_provenance"]["is_koch_effective"] is True


def test_huber_house_chart_route_rejects_fallback(client: TestClient) -> None:
    direct = {
        **_frame_payload(),
        "effective_system": HouseSystem.PLACIDUS,
        "fallback": True,
        "fallback_reason": "test fallback",
    }
    response = client.post(
        "/v1/huber/house-chart",
        json={"house_frame": {"direct": direct}, "points": {"Sun": 15}},
    )
    _assert_validation_envelope(response, message_fragment="requires a Koch house frame without fallback")


@pytest.mark.parametrize("route", ["house-chart", "lifeclock"])
@pytest.mark.parametrize(("overrides", "message"), [
    ({"mc": 280.0}, "tenth Koch cusp must be the natal Midheaven"),
    ({"cusps": [0, 30, 60, 90, 120, 150, 185, 210, 240, 270, 300, 330]}, "antipodal Koch house cusps"),
])
def test_huber_routes_reject_contradictory_koch_frames(
    client: TestClient, route: str, overrides: dict[str, object], message: str,
) -> None:
    response = client.post(
        f"/v1/huber/{route}",
        json={
            "house_frame": {"source": "direct_cusps", "direct": {**_frame_payload(), **overrides}},
            "points": {"Sun": 15},
        },
    )
    _assert_validation_envelope(response, message_fragment=message)


def test_huber_moon_node_chart_route_replaces_natal_node(client: TestClient) -> None:
    request = {"natal_ascendant_deg": 60, "true_north_node_deg": 0, "points": {"Sun": 0}}
    response = client.post("/v1/huber/moon-node-chart", json=request)
    assert response.status_code == 200
    payload = response.json()
    assert payload["kind"] == "moon_node"
    assert payload["zodiac_direction"] == "reversed"
    assert payload["ecliptic_house_cusps_deg"][:3] == [0, 330, 300]
    assert payload["positions"][1]["point"] == "North Node"
    assert payload["positions"][1]["source_point"] == "Ascendant"
    assert payload["positions"][1]["chart_degree"] == 300
    assert payload["aspects"][0]["state"] == "full"
    invalid = client.post("/v1/huber/moon-node-chart", json={**request, "true_north_node_deg": "NaN"})
    _assert_validation_envelope(invalid, message_fragment="true_north_node_deg must be finite")


def test_click_horoscope_route_returns_endpoint_orbs_and_frame_provenance(client: TestClient) -> None:
    response = client.post("/v1/huber/click-horoscope", json={
        "first": {"house_frame": _house_frame(), "points": {"Sun": 0}},
        "second": {"house_frame": _house_frame(), "points": {"Mars": 171}},
    })
    assert response.status_code == 200
    payload = response.json()
    assert payload["mode"] == "house_house"
    assert payload["first_house_frame_provenance"]["house_frame_source"] == "caller_supplied"
    assert payload["second_house_frame_provenance"]["is_koch_effective"]
    assert payload["first_chart"]["positions"][0]["point"] == "Sun"
    assert payload["second_chart"]["positions"][0]["chart_degree"] == 171
    (click,) = payload["contacts"]
    assert click == {
        "first_point": "Sun", "second_point": "Mars", "angle_deg": 180,
        "separation_deg": 171, "orb_deg": 9, "first_limit_deg": 9, "second_limit_deg": 6,
        "state": "one_way", "one_way_from": "first",
    }


def test_click_horoscope_route_validates_mode_requirements(client: TestClient) -> None:
    first = {"house_frame": _house_frame(), "points": {"Sun": 20, "True Node": 40}}
    result = client.post("/v1/huber/click-horoscope", json={"mode": "individual", "first": first})
    assert result.status_code == 200
    assert result.json()["second_chart"]["kind"] == "moon_node"
    assert result.json()["second_house_frame_provenance"] is None
    missing_second = client.post("/v1/huber/click-horoscope", json={"first": first})
    _assert_validation_envelope(missing_second, message_fragment="require a second natal chart")
    missing_node = client.post("/v1/huber/click-horoscope", json={
        "mode": "house_moon_node", "first": first,
        "second": {"house_frame": _house_frame(), "points": {"Moon": 50}},
    })
    _assert_validation_envelope(missing_node, message_fragment="second Moon Node layer requires a natal True North Node")


def test_lifeclock_route_returns_exact_events_and_positions(client: TestClient) -> None:
    result = client.post("/v1/huber/lifeclock", json={
        "house_frame": _house_frame(),
        "points": {"Sun": 72.5, "True Node": 120},
        "age_years": 12, "birth_date": "2000-01-01",
        "start_age": 10, "end_age": 16,
    })
    assert result.status_code == 200
    payload = result.json()
    assert payload["natal"]["house"] == 3
    assert payload["nodal"]["longitude"] == 60
    assert payload["temperament"]["house"] == 9
    assert payload["house_frame_provenance"]["is_koch_effective"]
    assert payload["date_basis"] == "civil_birth_anniversaries"
    contact, = [e for e in payload["events"] if e["target"] == "Sun"
                and e["aspect_angle_deg"] == 0 and e["track"] == "natal"]
    assert contact["age_years"] == 14.5
    assert contact["event_date"] == "2014-07-02"


def test_lifeclock_route_validates_frames_and_windows(client: TestClient) -> None:
    result = client.post("/v1/huber/lifeclock", json={"house_frame": _house_frame(), "end_age": 150})
    _assert_validation_envelope(result, message_fragment="span may not exceed 144 years")
    result = client.post("/v1/huber/lifeclock", json={"house_frame": _house_frame(system="P")})
    _assert_validation_envelope(result, message_fragment="requires a Koch house frame without fallback")


def test_dynamic_counting_route_returns_tallies_and_contributions(client: TestClient) -> None:
    response = client.post("/v1/huber/dynamic-counting", json={
        "house_frame": _house_frame(), "points": {"Sun": 359, "True Node": 42},
    })
    assert response.status_code == 200
    result = response.json()
    assert result["house_frame_provenance"]["house_frame_source"] == "caller_supplied"
    assert result["signs"]["total"] == 20
    assert result["houses"]["total"] == 21
    assert result["difference"]["total"] == 1
    sun, node = result["contributions"]
    assert (sun["natal_house"], sun["scoring_house"], sun["house_zone"]) == (12, 1, 1)
    assert (sun["adjacent_sign"], sun["adjacent_sign_points"]) == ("Aries", 4)
    assert node["point"] == "True Node"


def test_dynamic_quadrants_route_returns_overlay_and_frame_provenance(client: TestClient) -> None:
    response = client.post("/v1/huber/dynamic-quadrants", json={
        "house_frame": _house_frame(), "points": {"Sun": 330, "Moon": 90},
    })
    assert response.status_code == 200
    result = response.json()
    assert result["house_frame_provenance"]["is_koch_effective"]
    assert [row["opening_fixed_house"] for row in result["quadrants"]] == [11, 2, 5, 8]
    assert [(row["point"], row["quadrant"], row["phase"]) for row in result["sequence"]] == [
        ("Sun", 1, 2), ("Moon", 2, 5),
    ]
    assert result["sequence"][0]["sequence_degree"] < result["sequence"][1]["sequence_degree"]


@pytest.mark.parametrize("route", ["dynamic-counting", "dynamic-quadrants"])
def test_dynamic_methods_reject_non_koch_and_unrecognized_points(client: TestClient, route: str) -> None:
    invalid_frame = client.post(f"/v1/huber/{route}", json={
        "house_frame": _house_frame(system="P"), "points": {"Sun": 0},
    })
    _assert_validation_envelope(invalid_frame, message_fragment="requires a Koch house frame without fallback")
    invalid_points = client.post(f"/v1/huber/{route}", json={
        "house_frame": _house_frame(), "points": {"Mean Node": 0, "Chiron": 0},
    })
    _assert_validation_envelope(invalid_points, message_fragment="natal planet or True North Node")


@pytest.mark.parametrize("longitude", [True, False])
@pytest.mark.parametrize(("route", "subject"), [
    ("dynamic-counting", None), ("dynamic-quadrants", None),
    ("click-horoscope", "first"), ("click-horoscope", "second"),
])
def test_new_huber_routes_reject_boolean_longitudes(client: TestClient, route, subject, longitude) -> None:
    valid = {"house_frame": _house_frame(), "points": {"Sun": 0}}
    invalid = {**valid, "points": {"Sun": longitude}}
    payload = {"first": valid, "second": valid, subject: invalid} if subject else invalid
    response = client.post(f"/v1/huber/{route}", json=payload)
    _assert_validation_envelope(response, message_fragment="Boolean point longitudes are invalid")


def test_dynamic_intensity_route_preserves_curve_values(client: TestClient) -> None:
    expected = dynamic_intensity(1, PHI)

    response = client.post(
        "/v1/huber/dynamic-intensity",
        json={"house": 1, "fraction": PHI},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["house"] == 1
    assert body["requested_fraction"] == pytest.approx(PHI)
    assert body["effective_fraction"] == pytest.approx(expected.fraction)
    assert body["intensity"] == pytest.approx(expected.intensity)
    assert body["zone"] == expected.zone.value
    assert body["curve_basis"] == "piecewise_half_cosine_reconstruction"
    assert body["provenance"]["source_module"] == "moira.huber"
    assert body["provenance"]["engine_entrypoint"] == "dynamic_intensity"
    assert body["provenance"]["psychological_interpretation"] == "not_provided"


def test_dynamic_intensity_route_rejects_invalid_inputs(client: TestClient) -> None:
    bad_house = client.post(
        "/v1/huber/dynamic-intensity",
        json={"house": 0, "fraction": 0.5},
    )
    bad_fraction = client.post(
        "/v1/huber/dynamic-intensity",
        json={"house": 1, "fraction": 1.1},
    )
    non_finite = client.post(
        "/v1/huber/dynamic-intensity",
        json={"house": 1, "fraction": "NaN"},
    )

    _assert_validation_envelope(bad_house, message_fragment="greater than or equal to 1")
    _assert_validation_envelope(bad_fraction, message_fragment="less than or equal to 1")
    _assert_validation_envelope(non_finite, message_fragment="fraction must be finite")


def test_house_zones_route_preserves_direct_koch_frame_truth(client: TestClient) -> None:
    direct = house_zones(_cusps())

    response = client.post(
        "/v1/huber/house-zones",
        json={"house_frame": _house_frame()},
    )

    assert response.status_code == 200
    body = response.json()
    assert len(body["zones"]) == 12
    assert [zone["house"] for zone in body["zones"]] == list(range(1, 13))
    first = body["zones"][0]
    assert first["cusp_longitude"] == pytest.approx(direct[0].cusp_longitude)
    assert first["next_cusp_longitude"] == pytest.approx(direct[0].next_cusp_longitude)
    assert first["balance_point_fraction"] == pytest.approx(PHI_COMPLEMENT)
    assert first["low_point_fraction"] == pytest.approx(PHI)
    assert body["house_frame"]["source"] == "direct_cusps"
    provenance = body["house_frame_provenance"]
    assert provenance["house_frame_source"] == "caller_supplied"
    assert provenance["cusp_derivation_owner"] == "caller_supplied"
    assert provenance["effective_system"] == HouseSystem.KOCH
    assert provenance["is_koch_effective"] is True
    assert provenance["chart_backed_derivation"] == "not_admitted_for_p12_07"


def test_house_zones_route_reports_non_koch_frame_without_relabeling(
    client: TestClient,
) -> None:
    response = client.post(
        "/v1/huber/house-zones",
        json={"house_frame": _house_frame(system=HouseSystem.WHOLE_SIGN)},
    )

    assert response.status_code == 200
    provenance = response.json()["house_frame_provenance"]
    assert provenance["effective_system"] == HouseSystem.WHOLE_SIGN
    assert provenance["is_koch_effective"] is False
    assert "non-Koch" in provenance["note"]


@pytest.mark.parametrize("age", [0.0, 18.0, 36.0, 54.0, 72.0])
def test_age_point_route_preserves_engine_truth(client: TestClient, age: float) -> None:
    expected = age_point(age, _cusps())

    response = client.post(
        "/v1/huber/age-point",
        json={"age_years": age, "house_frame": _house_frame()},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["age_years"] == pytest.approx(expected.age_years)
    assert body["cycle"] == expected.cycle
    assert body["house"] == expected.house
    assert body["fraction_through_house"] == pytest.approx(expected.fraction_through_house)
    assert body["longitude"] == pytest.approx(expected.longitude)
    assert body["zone"] == expected.zone.value
    assert body["years_into_house"] == pytest.approx(expected.years_into_house)
    # 6.9.9: the unverified editorial intensity curve is opt-in only.
    assert expected.intensity is None
    assert body["intensity"] is None
    assert body["provenance"]["engine_entrypoint"] == "age_point"
    assert body["provenance"]["curve_status"] == "unverified_editorial"

    opted_in = client.post(
        "/v1/huber/age-point",
        json={"age_years": age, "house_frame": _house_frame(), "include_intensity": True},
    )
    assert opted_in.status_code == 200
    assert opted_in.json()["intensity"] == pytest.approx(
        age_point(age, _cusps(), include_intensity=True).intensity
    )


def test_intensity_at_route_preserves_house_assignment(client: TestClient) -> None:
    response = client.post(
        "/v1/huber/intensity-at",
        json={"longitude": 15.0, "house_frame": _house_frame()},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["longitude"] == pytest.approx(15.0)
    assert body["house"] == 1
    assert body["fraction"] == pytest.approx(0.5)
    assert 0.0 <= body["intensity"] <= 1.0
    assert body["house_frame_provenance"]["is_koch_effective"] is True


def test_chart_intensity_profile_route_preserves_point_names_and_flags(
    client: TestClient,
) -> None:
    response = client.post(
        "/v1/huber/chart-intensity-profile",
        json={
            "points": {"OnCusp": 0.0, "AtLowPoint": PHI * 30.0, "Middle": 10.0},
            "house_frame": _house_frame(),
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["point_count"] == 3
    assert [score["name"] for score in body["scores"]] == ["OnCusp", "AtLowPoint", "Middle"]
    assert [score["name"] for score in body["high_intensity"]] == ["OnCusp"]
    assert [score["name"] for score in body["low_intensity"]] == ["AtLowPoint"]
    assert 0.0 <= body["mean_intensity"] <= 1.0
    assert body["provenance"]["engine_entrypoint"] == "chart_intensity_profile"


def test_age_point_contacts_route_preserves_bounded_scan(client: TestClient) -> None:
    response = client.post(
        "/v1/huber/age-point-contacts",
        json={
            "points": {"AscendantPoint": 0.0},
            "house_frame": _house_frame(),
            "orb": 0.1,
            "start_age": 0.0,
            "end_age": 1.0,
            "step_years": 1.0 / 12.0,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["orb"] == pytest.approx(0.1)
    assert body["start_age"] == pytest.approx(0.0)
    assert body["end_age"] == pytest.approx(1.0)
    assert body["step_years"] == pytest.approx(1.0 / 12.0)
    assert body["scan_bounds"]["point_count"] == 1
    assert body["contacts"][0]["age_years"] == pytest.approx(0.0)
    assert body["contacts"][0]["point_name"] == "AscendantPoint"
    assert body["contacts"][0]["separation_degrees"] == pytest.approx(0.0)
    assert body["provenance"]["engine_entrypoint"] == "age_point_contacts"


def test_huber_routes_reject_malformed_house_frames(client: TestClient) -> None:
    short_cusps = _frame_payload()
    short_cusps["cusps"] = [0.0] * 11
    non_finite = _frame_payload()
    non_finite["cusps"] = [0.0] * 11 + ["NaN"]
    chart_backed = {"source": "server_chart_backed", "direct": _frame_payload()}

    short_response = client.post(
        "/v1/huber/house-zones",
        json={"house_frame": {"source": "direct_cusps", "direct": short_cusps}},
    )
    non_finite_response = client.post(
        "/v1/huber/house-zones",
        json={"house_frame": {"source": "direct_cusps", "direct": non_finite}},
    )
    chart_backed_response = client.post(
        "/v1/huber/house-zones",
        json={"house_frame": chart_backed},
    )

    _assert_validation_envelope(short_response, message_fragment="at least 12 items")
    _assert_validation_envelope(non_finite_response, message_fragment="house_frame.cusps must be finite")
    _assert_validation_envelope(chart_backed_response, message_fragment="only source='direct_cusps'")


def test_huber_routes_reject_invalid_point_maps_and_scan_bounds(
    client: TestClient,
) -> None:
    empty_points = client.post(
        "/v1/huber/chart-intensity-profile",
        json={"points": {}, "house_frame": _house_frame()},
    )
    duplicate_after_trim = client.post(
        "/v1/huber/chart-intensity-profile",
        json={"points": {"Mars": 10.0, " Mars ": 20.0}, "house_frame": _house_frame()},
    )
    oversized_points = client.post(
        "/v1/huber/chart-intensity-profile",
        json={
            "points": {f"Point{i}": float(i) for i in range(65)},
            "house_frame": _house_frame(),
        },
    )
    bad_window = client.post(
        "/v1/huber/age-point-contacts",
        json={
            "points": {"Sun": 0.0},
            "house_frame": _house_frame(),
            "start_age": 10.0,
            "end_age": 9.0,
        },
    )
    too_fine_step = client.post(
        "/v1/huber/age-point-contacts",
        json={
            "points": {"Sun": 0.0},
            "house_frame": _house_frame(),
            "step_years": 0.001,
        },
    )

    _assert_validation_envelope(empty_points, message_fragment="at least one entry")
    _assert_validation_envelope(duplicate_after_trim, message_fragment="unique after trimming")
    _assert_validation_envelope(oversized_points, message_fragment="at most 64 entries")
    _assert_validation_envelope(bad_window, message_fragment="end_age must be greater than or equal")
    _assert_validation_envelope(too_fine_step, message_fragment="greater than or equal")


def test_huber_routes_are_registered(client: TestClient) -> None:
    paths = {
        route.path
        for route in client.app.routes
        if route.path.startswith("/v1/huber/")
    }

    assert paths == {
        "/v1/huber/lifeclock",
        "/v1/huber/house-chart",
        "/v1/huber/moon-node-chart",
        "/v1/huber/click-horoscope",
        "/v1/huber/dynamic-counting",
        "/v1/huber/dynamic-quadrants",
        "/v1/huber/dynamic-intensity",
        "/v1/huber/house-zones",
        "/v1/huber/age-point",
        "/v1/huber/intensity-at",
        "/v1/huber/chart-intensity-profile",
        "/v1/huber/age-point-contacts",
        "/v1/huber/integration-chart",
        "/v1/huber/family-model",
        "/v1/huber/partner-dynamic-quadrants",
        "/v1/huber/local-horoscope",
        "/v1/huber/local-age-point",
        "/v1/huber/seven-rays",
        "/v1/huber/nodal-age-point",
        "/v1/huber/temperament-age-point",
    }

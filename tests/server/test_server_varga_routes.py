"""P9-11 Varga route tests."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from moira.varga import (
    calculate_varga,
    navamsa,
)
from moira_server.app import create_app
from moira_server.config import ServerConfig
from moira_server.models.common import REST_BATCH_MAX_ITEMS
from moira_server.services.varga import VARGA_FUNCTIONS


pytestmark = pytest.mark.loopback


def _client() -> TestClient:
    return TestClient(create_app(ServerConfig(docs_enabled=False)))


def _assert_validation_envelope(response, *, message_fragment: str | None = None) -> None:
    assert response.status_code == 422
    body = response.json()
    assert body["error_code"] == "validation_error"
    assert body["category"] == "input_validation"
    assert body["request_id"]
    assert response.headers["X-Request-ID"] == body["request_id"]
    if message_fragment is not None:
        assert message_fragment in body["message"]


def test_varga_generic_route_matches_engine_truth() -> None:
    direct = calculate_varga(45.5, 9, "Custom D9")

    with _client() as client:
        response = client.post(
            "/v1/varga/generic",
            json={
                "sidereal_longitude": 45.5,
                "divisor": 9,
                "name": "Custom D9",
            },
        )

    assert response.status_code == 200
    body = response.json()
    assert body["varga_name"] == direct.varga_name
    assert body["varga_number"] == direct.varga_number
    assert body["longitude"] == direct.longitude
    assert body["varga_longitude"] == direct.varga_longitude
    assert body["sign"] == direct.sign
    assert body["sign_symbol"] == direct.sign_symbol
    assert body["sign_degree"] == direct.sign_degree


@pytest.mark.parametrize("selector", sorted(VARGA_FUNCTIONS))
def test_varga_named_route_matches_each_named_wrapper(selector: str) -> None:
    direct = VARGA_FUNCTIONS[selector](123.456)

    with _client() as client:
        response = client.post(
            "/v1/varga/named",
            json={"sidereal_longitude": 123.456, "varga": selector},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["varga_name"] == direct.varga_name
    assert body["varga_number"] == direct.varga_number
    assert body["varga_longitude"] == direct.varga_longitude
    assert body["sign"] == direct.sign
    assert body["sign_degree"] == direct.sign_degree


def test_varga_shodashvarga_route_returns_all_named_selectors() -> None:
    with _client() as client:
        response = client.post(
            "/v1/varga/shodashvarga",
            json={"sidereal_longitude": 123.456},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["sidereal_longitude"] == 123.456
    assert set(body["vargas"]) == set(VARGA_FUNCTIONS)
    assert body["vargas"]["navamsa"]["sign"] == navamsa(123.456).sign


def test_source_varga_sign_and_classical_bundle() -> None:
    profile = {"profile": "bphs_santhanam"}
    with _client() as client:
        single = client.post(
            "/v1/varga/sign",
            json={
                **profile,
                "sidereal_longitude": 2,
                "division": 30,
            },
        )
        bundle = client.post(
            "/v1/varga/shodashvarga/classical",
            json={
                **profile,
                "sidereal_longitude": 391,
            },
        )
        legacy = client.post("/v1/varga/shodashvarga", json={"sidereal_longitude": 31})

    assert single.status_code == 200, single.text
    point = single.json()
    assert point["profile"] == "bphs_santhanam"
    assert point["position_scope"] == "sign_only"
    assert point["sign"] == "Aries"
    assert point["trimshamsa_lord"] == "Mars"
    assert point["source_reference"] == "BPHS-Santhanam-Vol1:6.27-28:printed79-80"
    assert "varga_longitude" not in point
    assert "sign_degree" not in point

    assert bundle.status_code == 200, bundle.text
    body = bundle.json()
    assert body["longitude"] == 31
    assert body["profile"] == "bphs_santhanam"
    assert body["source_reference"] == "BPHS-Santhanam-Vol1:6.2-4:printed68"
    assert [p["division"] for p in body["placements"]] == [
        1,
        2,
        3,
        4,
        7,
        9,
        10,
        12,
        16,
        20,
        24,
        27,
        30,
        40,
        45,
        60,
    ]
    placements = {p["division"]: p for p in body["placements"]}
    assert placements[2]["sign_basis"] == "hora_lord_domicile"
    assert placements[10]["sign"] == "Capricorn"
    assert placements[12]["sign"] == "Taurus"
    assert placements[45]["sign"] == "Virgo"  # Taurus 1° lies in the second 40′ part.
    assert legacy.status_code == 200
    assert set(legacy.json()["vargas"]) == set(VARGA_FUNCTIONS)
    assert legacy.json()["vargas"]["dashamansa"]["sign"] == "Aquarius"


def test_source_varga_requests_require_strict_inputs_and_profile() -> None:
    with _client() as client:
        assert (
            client.post(
                "/v1/varga/shodashvarga/classical", json={"sidereal_longitude": 31}
            ).status_code
            == 422
        )
        base = {"profile": "bphs_santhanam", "sidereal_longitude": 31, "division": 9}
        for unsupported in (
            {"profile": "harmonic"},
            {"division": True},
            {"division": 6},
            {"division": 9.0},
            {"sidereal_longitude": True},
            {"sidereal_longitude": "31"},
            {"d60_method": "harmonic"},
        ):
            assert (
                client.post("/v1/varga/sign", json={**base, **unsupported}).status_code
                == 422
            )
        schema = client.app.openapi()["components"]["schemas"]["VargaSignRequest"]
        assert schema["additionalProperties"] is False
        assert set(schema["required"]) == {"profile", "sidereal_longitude", "division"}
        assert schema["properties"]["division"]["enum"] == [
            1,
            2,
            3,
            4,
            7,
            9,
            10,
            12,
            16,
            20,
            24,
            27,
            30,
            40,
            45,
            60,
        ]


def test_varga_named_batch_route_preserves_keys_and_truth() -> None:
    payload = {
        "Sun": 10.0,
        "Moon": 40.0,
        "Lot of Fortune": 125.0,
    }

    with _client() as client:
        response = client.post(
            "/v1/varga/named/batch",
            json={"varga": "navamsa", "longitudes": payload},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["varga"] == "navamsa"
    assert set(body["results"]) == set(payload)
    assert body["results"]["Lot of Fortune"]["sign"] == navamsa(125.0).sign


def test_varga_shodashvarga_batch_route_preserves_nested_truth() -> None:
    payload = {"Sun": 10.0, "Moon": 40.0}

    with _client() as client:
        response = client.post(
            "/v1/varga/shodashvarga/batch",
            json={"longitudes": payload},
        )

    assert response.status_code == 200
    body = response.json()
    assert set(body["results"]) == set(payload)
    assert set(body["results"]["Sun"]) == set(VARGA_FUNCTIONS)
    assert body["results"]["Moon"]["hora"]["sign"] == VARGA_FUNCTIONS["hora"](40.0).sign


def test_varga_route_rejects_non_finite_longitude() -> None:
    with _client() as client:
        response = client.post(
            "/v1/varga/named",
            json={"sidereal_longitude": "NaN", "varga": "navamsa"},
        )

    _assert_validation_envelope(response, message_fragment="sidereal_longitude")


def test_varga_generic_route_rejects_invalid_divisor() -> None:
    with _client() as client:
        response = client.post(
            "/v1/varga/generic",
            json={"sidereal_longitude": 10.0, "divisor": 0},
        )

    _assert_validation_envelope(response, message_fragment="greater than or equal to 1")


def test_varga_named_route_rejects_unknown_selector() -> None:
    with _client() as client:
        response = client.post(
            "/v1/varga/named",
            json={"sidereal_longitude": 10.0, "varga": "not_a_varga"},
        )

    _assert_validation_envelope(response, message_fragment="Input should be")


def test_varga_batch_route_rejects_empty_map() -> None:
    with _client() as client:
        response = client.post(
            "/v1/varga/named/batch",
            json={"varga": "navamsa", "longitudes": {}},
        )

    _assert_validation_envelope(response)


def test_varga_batch_route_rejects_empty_key() -> None:
    with _client() as client:
        response = client.post(
            "/v1/varga/named/batch",
            json={"varga": "navamsa", "longitudes": {"": 10.0}},
        )

    _assert_validation_envelope(response, message_fragment="keys must be non-empty")


def test_varga_routes_are_registered() -> None:
    app = create_app(ServerConfig(docs_enabled=False))
    paths = {route.path for route in app.routes}

    assert "/v1/varga/generic" in paths
    assert "/v1/varga/named" in paths
    assert "/v1/varga/shodashvarga" in paths
    assert "/v1/varga/named/batch" in paths
    assert "/v1/varga/shodashvarga/batch" in paths
    assert "/v1/varga/chart/named" in paths
    assert "/v1/varga/chart/shodashvarga" in paths
    assert "/v1/varga/chart/shodashvarga/batch" in paths


def test_varga_batch_openapi_contracts_are_bounded() -> None:
    schemas = create_app(ServerConfig(docs_enabled=False)).openapi()["components"]["schemas"]
    for schema_name, field_name in (
        ("VargaNamedBatchRequest", "longitudes"),
        ("VargaShodashvargaBatchRequest", "longitudes"),
        ("VargaChartShodashvargaBatchRequest", "bodies"),
    ):
        field_schema = schemas[schema_name]["properties"][field_name]
        assert field_schema["maxProperties" if field_name == "longitudes" else "maxItems"] == (
            REST_BATCH_MAX_ITEMS
        )


def test_varga_chart_named_route_matches_direct_named_route() -> None:
    payload = {
        "dt": datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc).isoformat(),
        "body": "Sun",
        "varga": "navamsa",
        "ayanamsa_system": "Lahiri",
    }

    with _client() as client:
        chart_response = client.post("/v1/varga/chart/named", json=payload)

    assert chart_response.status_code == 200
    chart_body = chart_response.json()
    sidereal_sun = chart_body["provenance"]["sidereal_longitudes"]["Sun"]

    with _client() as client:
        direct_response = client.post(
            "/v1/varga/named",
            json={"sidereal_longitude": sidereal_sun, "varga": "navamsa"},
        )

    assert direct_response.status_code == 200
    assert chart_body["result"] == direct_response.json()
    assert chart_body["body"] == "Sun"
    assert chart_body["varga"] == "navamsa"
    assert chart_body["provenance"]["requested_bodies"] == ["Sun"]


def test_varga_chart_shodashvarga_route_matches_direct_route() -> None:
    payload = {
        "dt": datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc).isoformat(),
        "body": "Moon",
        "ayanamsa_system": "Lahiri",
    }

    with _client() as client:
        chart_response = client.post("/v1/varga/chart/shodashvarga", json=payload)

    assert chart_response.status_code == 200
    chart_body = chart_response.json()
    sidereal_moon = chart_body["provenance"]["sidereal_longitudes"]["Moon"]

    with _client() as client:
        direct_response = client.post(
            "/v1/varga/shodashvarga",
            json={"sidereal_longitude": sidereal_moon},
        )

    assert direct_response.status_code == 200
    assert chart_body["result"] == direct_response.json()
    assert set(chart_body["result"]["vargas"]) == set(VARGA_FUNCTIONS)


def test_varga_chart_shodashvarga_batch_route_preserves_body_truth() -> None:
    payload = {
        "dt": datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc).isoformat(),
        "bodies": ["Sun", "Moon"],
        "ayanamsa_system": "Lahiri",
    }

    with _client() as client:
        chart_response = client.post("/v1/varga/chart/shodashvarga/batch", json=payload)

    assert chart_response.status_code == 200
    chart_body = chart_response.json()
    direct_payload = {
        body: chart_body["provenance"]["sidereal_longitudes"][body]
        for body in payload["bodies"]
    }

    with _client() as client:
        direct_response = client.post(
            "/v1/varga/shodashvarga/batch",
            json={"longitudes": direct_payload},
        )

    assert direct_response.status_code == 200
    assert chart_body["results"] == direct_response.json()["results"]
    assert chart_body["provenance"]["requested_bodies"] == ["Sun", "Moon"]


def test_varga_chart_named_route_rejects_naive_datetime() -> None:
    with _client() as client:
        response = client.post(
            "/v1/varga/chart/named",
            json={"dt": "2000-01-01T12:00:00", "body": "Sun", "varga": "navamsa"},
        )

    _assert_validation_envelope(response, message_fragment="timezone-aware")


def test_varga_chart_named_route_rejects_invalid_body() -> None:
    with _client() as client:
        response = client.post(
            "/v1/varga/chart/named",
            json={
                "dt": datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc).isoformat(),
                "body": "NotAPlanet",
                "varga": "navamsa",
            },
        )

    _assert_validation_envelope(response, message_fragment="unsupported chart bodies")

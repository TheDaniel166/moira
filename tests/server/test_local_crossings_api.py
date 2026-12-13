"""Local REST parity and separation from almanac rise-set schemas."""

from dataclasses import asdict
from datetime import datetime, timezone

from fastapi.encoders import jsonable_encoder
from fastapi.testclient import TestClient
import pytest

from moira import Atmosphere, LocalCrossingRequest, LocalHorizon, ObserverSite
from moira.heliacal import PhysicalHorizonProfile, PhysicalHorizonSample
from moira.sky.events import GeometricHorizonSample, RegisteredSkyline, register_apparent_skyline
from moira_server.app import create_app
from moira_server.config import ServerConfig

pytestmark = [pytest.mark.loopback, pytest.mark.requires_ephemeris(content_identity="DE441")]
URL = "/v1/rise-set/local-crossings"
START = 2461119.75
SITE = ObserverSite(40, 0, 0, 0)
PAYLOAD = dict(body="Sun", site=asdict(SITE), horizon={"kind": "level"},
               start_jd_ut1=START, end_jd_ut1=START + 0.02)


@pytest.fixture
def local_client(moira_engine, monkeypatch):
    monkeypatch.setattr("moira_server.app.create_engine", lambda config: moira_engine)
    with TestClient(create_app(ServerConfig(docs_enabled=False))) as client:
        yield client


def assert_parity(client, engine, payload, request):
    expected = jsonable_encoder(asdict(engine.find_local_crossings(request)))
    response = client.post(URL, json=payload)
    assert response.status_code == 200, response.text[:350]
    data = response.json()
    assert data.pop("request")["site"] == payload["site"]
    expected.pop("request")
    assert data == expected
    return data


def test_direct_rest_order_and_unresolved_reasons(local_client, moira_engine):
    for budget in (8192, 1):
        payload = dict(PAYLOAD, end_jd_ut1=START + 1.5, criterion="any_disc", max_evaluations=budget)
        request = LocalCrossingRequest("Sun", SITE, LocalHorizon(), START, START + 1.5,
                                       criterion="any_disc", max_evaluations=budget)
        result = assert_parity(local_client, moira_engine, payload, request)
        if budget == 1:
            assert result["unresolved"][0]["reason"] == "evaluation_budget"
        else:
            assert [c["kind"] for c in result["contacts"]] == ["entry", "exit", "entry"]
    schema = local_client.app.openapi()
    paths = schema["paths"]
    assert URL in paths and "/v1/rise-set/phenomena" in paths
    assert "horizon" not in schema["components"]["schemas"]["RiseSetPhenomenaRequest"]["properties"]


@pytest.mark.parametrize("apparent", [False, True])
def test_registered_profile_transport(local_client, moira_engine, apparent):
    angles = [(a, 2 if a == 90 else 1) for a in range(0, 360, 10)]
    identity = dict(profile_id="ridge", source_id="survey", source_receipt_sha256="9" * 64)
    meta = dict(resolution_deg=1, uncertainty_deg=0.1)
    air = None
    if apparent:
        p = PhysicalHorizonProfile(tuple(PhysicalHorizonSample(*row) for row in angles), **identity)
        skyline = register_apparent_skyline(p, SITE, **meta)
        air = Atmosphere(1005, 7, 0.8, "station", datetime(2026, 3, 20, 6, tzinfo=timezone.utc))
    else:
        skyline = RegisteredSkyline(SITE, samples=tuple(GeometricHorizonSample(*a) for a in angles),
                                     **meta, **identity)
    angle_type = "apparent" if apparent else "geometric"
    horizon = LocalHorizon("profile", skyline=skyline, angle_type=angle_type)
    request = LocalCrossingRequest("Sun", SITE, horizon, START, START + 0.02, atmosphere=air)
    survey = dict(site=asdict(SITE), **identity, **meta,
                  samples=[dict(azimuth_deg=a, altitude_deg=h) for a, h in angles])
    payload = dict(PAYLOAD, horizon=dict(kind="profile", skyline=survey, angle_type=angle_type),
                   atmosphere=jsonable_encoder(air))
    result = assert_parity(local_client, moira_engine, payload, request)
    assert result["contacts"][0]["point"]["optical_status"] == ("applied" if apparent else "disabled")
    survey["site"]["instrument_offset_m"] = 2
    assert local_client.post(URL, json=payload).status_code == 422


def test_transport_rejects_ambiguous_inputs(local_client):
    for change in [dict(max_evaluations=8193), dict(max_evaluations=True),
                   dict(site=dict(latitude_deg=40, longitude_deg=0, orthometric_height_m=0)),
                   dict(site=dict(latitude_deg=False, longitude_deg=0, ellipsoidal_height_m=0)),
                   dict(body="no_such_body"), dict(horizon=dict(kind="level", altitude_deg=2)),
                   dict(horizon=dict(kind="constant", angle_type="apparent", altitude_deg=2)),
                   dict(end_jd_ut1=START + 2.1), dict(altitude=-0.8333)]:
        assert local_client.post(URL, json={**PAYLOAD, **change}).status_code == 422

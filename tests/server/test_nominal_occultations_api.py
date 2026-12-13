"""Nominal REST contacts and the observer report use the same complete events."""

import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from moira.stars import star_at
from moira_server.app import create_app
from moira_server.config import ServerConfig


pytestmark = [pytest.mark.loopback, pytest.mark.requires_ephemeris(content_identity="DE441")]
DATA = Path(__file__).parents[1] / "fixtures" / "observer_horizon" / "baseline.json"
MARS = json.loads(DATA.read_text(encoding="utf-8"))["mars_occultation"]
START = MARS["jd_start_ut1"]
TOL = 0.001 / 86400


@pytest.fixture(scope="module")
def client(moira_engine):
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("moira_server.app.create_engine", lambda config: moira_engine)
        with TestClient(create_app(ServerConfig(docs_enabled=False))) as api:
            yield api


def post(client, route, payload):
    response = client.post("/v1/" + route, json=payload)
    assert response.status_code == 200, response.text[:500]
    return response.json()


@pytest.mark.parametrize("start_min,end_min,complete", [
    (0, 300, True), (170, 720, False), (0, 215, False),
])
def test_observer_report_retains_only_complete_mars_events(client, start_min, end_min, complete):
    start = START + start_min / 1440
    end = START + end_min / 1440
    lat, lon = MARS["latitude_deg"], MARS["longitude_deg"]
    query = dict(target="Mars", jd_start=start, jd_end=end, observer_lat=lat,
                 observer_lon=lon, observer_elev_m=2000)
    events = post(client, "occultations/lunar", query)["events"]
    assert len(events) == int(complete)
    if complete:
        assert (events[0]["jd_ingress"], events[0]["jd_egress"]) == pytest.approx(
            MARS["contacts_ut1"]["2000"], rel=0, abs=TOL,
        )
    report = post(client, "observer/contact-report", dict(
        observation=dict(
            body="Mars", start_jd_ut1=start, end_jd_ut1=end, horizon=dict(kind="level"),
            site=dict(latitude_deg=lat, longitude_deg=lon, ellipsoidal_height_m=2000),
        ),
        source=dict(type="lunar_occultation", target="Mars"),
    ))
    assert report["status"] == ("reported" if complete else "no_event")
    assert [r["original"] for r in report["reports"]] == events
    if complete:
        assert [p["point"]["jd_ut1"] for p in report["reports"][0]["observations"]] == [
            events[0][name] for name in ("jd_ingress", "jd_mid", "jd_egress")
        ]


def test_fine_step_planet_and_star_routes_keep_contact_times(client):
    planet, = post(client, "occultations/lunar", dict(
        target="Mars", jd_start=START, jd_end=START + 0.5, step_days=0.02,
        observer_lat=MARS["latitude_deg"], observer_lon=MARS["longitude_deg"],
        observer_elev_m=0,
    ))["events"]
    assert (planet["jd_ingress"], planet["jd_egress"]) == pytest.approx(
        MARS["contacts_ut1"]["0"], rel=0, abs=TOL,
    )
    epoch = 2417306.2688793056
    star = star_at("Regulus", epoch)
    fixed, = post(client, "occultations/lunar-star", dict(
        star_name="Regulus", star_lon=star.longitude, star_lat=star.latitude,
        jd_start=epoch - 0.2, jd_end=epoch + 0.2, step_days=0.01,
        observer_lat=52, observer_lon=11, observer_elev_m=132,
    ))["events"]
    assert (fixed["jd_ingress"], fixed["jd_egress"]) == pytest.approx(
        (2417306.252540019, 2417306.2854082854), rel=0, abs=TOL,
    )

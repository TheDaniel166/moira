"""Frozen REST behavior for the pre-observer rise/set endpoint."""

from datetime import datetime
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from moira_server.app import create_app
from moira_server.config import ServerConfig


pytestmark = [pytest.mark.loopback, pytest.mark.requires_ephemeris(content_identity="DE441")]
BASE = json.loads(
    (Path(__file__).parents[1] / "fixtures/observer_horizon/baseline.json").read_text(encoding="utf-8")
)


def test_legacy_observer_request_and_response(moira_engine, monkeypatch):
    monkeypatch.setattr("moira_server.app.create_engine", lambda config: moira_engine)
    site = BASE["site"]
    payload = {"body": "Sun", "jd_start": BASE["clock"]["jd_ut1"],
               "lat": site["latitude_deg"], "lon": site["longitude_deg"]}
    polar = BASE["polar"]
    url = "/v1/rise-set/phenomena"
    names = {"rise": "Rise", "set": "Set", "transit": "Transit", "anti_transit": "AntiTransit"}
    tol = BASE["event_tolerance_s"]
    with TestClient(create_app(ServerConfig(docs_enabled=False))) as client:
        for mode, fields, expected in (
            ("default", {}, BASE["events_ut1"]["Sun"]),
            ("explicit", {"policy": {}}, BASE["events_ut1"]["Sun_explicit"]),
            ("polar", {"jd_start": polar["jd_ut1"], "lat": polar["latitude_deg"]}, polar["events_ut1"]),
        ):
            response = client.post(url, json={**payload, **fields})
            assert response.status_code == 200
            result = response.json()
            assert result.keys() == names.keys()
            for field, key in names.items():
                event = result[field]
                stamp = BASE["rest_utc"][mode][field]
                if key not in expected:
                    assert event is None and stamp is None
                    continue
                assert set(event) == {"jd_ut", "datetime_utc"}
                assert abs(event["jd_ut"] - expected[key]) * 86400 <= tol
                assert event["datetime_utc"].endswith("+00:00")
                delta = datetime.fromisoformat(event["datetime_utc"]) - datetime.fromisoformat(stamp)
                assert abs(delta.total_seconds()) <= tol

        response = client.post(url, json={**payload, "elevation_m": 2000})
        assert response.status_code == 422
        error = response.json()
        assert error.pop("request_id")
        assert error == BASE["rest_invalid"]

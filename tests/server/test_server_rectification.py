from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from moira import RectificationEvidence, RectificationObservation
from moira_server.app import create_app
from moira_server.config import ServerConfig

pytestmark = pytest.mark.loopback


@pytest.fixture
def client_with_engine(moira_engine, monkeypatch):
    monkeypatch.setattr("moira_server.app.create_engine", lambda config: moira_engine)
    with TestClient(create_app(ServerConfig(docs_enabled=True))) as client:
        yield client


@pytest.mark.requires_ephemeris
def test_rectification_route_matches_reader_bound_python(client_with_engine, moira_engine):
    observation = {
        "id": "event", "source": "fixture", "promittor": "Mars", "precision": "month",
        "start": "2005-07-01T00:00:00Z", "end": "2005-08-01T00:00:00Z",
    }
    payload = {
        "birth_start": "1990-01-09T17:00:00-07:00", "birth_end": "1990-01-09T17:02:00-07:00",
        "latitude": 53, "longitude": -110, "step_seconds": 120, "observations": [observation],
    }
    route = "/v1/rectification/evidence"
    response = client_with_engine.post(route, json=payload)
    assert response.status_code == 200
    expected = moira_engine.rectification_evidence(
        datetime.fromisoformat(payload["birth_start"]), datetime.fromisoformat(payload["birth_end"]),
        53, -110, (
            RectificationObservation(
                "event", "fixture", "Mars", "month",
                datetime.fromisoformat(observation["start"]), datetime.fromisoformat(observation["end"]),
            ),
        ), step_seconds=120,
    )
    assert response.json() == TypeAdapter(RectificationEvidence).dump_python(expected, mode="json")
    schema = client_with_engine.get("/openapi.json").json()
    assert route in schema["paths"]
    assert schema["components"]["schemas"]["RectificationEvidence"]["properties"]["policy"]["const"] == (
        "lilly_mc_sinister_trine_v1"
    )

    assert client_with_engine.post(route, json={**payload, "birth_start": 631920000}).status_code == 422
    assert client_with_engine.post(route, json={**payload, "step_seconds": True}).status_code == 422
    assert client_with_engine.post(
        route, json={**payload, "observations": [{**observation, "extra": "forbidden"}]},
    ).status_code == 422

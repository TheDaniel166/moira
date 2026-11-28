"""REST parity and published policy for the kernel-free annual revolution."""

import pytest
from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from moira import AbuMasharAnnualRevolution, abu_mashar_annual_revolution
from moira_server.app import create_app
from moira_server.config import ServerConfig

pytestmark = pytest.mark.loopback
_ROUTE = "/v1/western/annual-revolution"
_REQUEST = {"birth_jd_ut1": 2457754.4895833335, "ordinal": 1, "latitude": 51, "longitude": 4.5}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr("moira_server.app.create_engine", lambda config: object())
    with TestClient(create_app(ServerConfig(docs_enabled=True, prewarm_enabled=False))) as test_client:
        yield test_client


@pytest.mark.parametrize("latitude", [51, 90])
def test_rest_round_trips_engine_results_without_a_kernel(client, latitude):
    request = _REQUEST | {"latitude": latitude}
    response = client.post(_ROUTE, json=request)
    assert response.status_code == 200
    adapter = TypeAdapter(AbuMasharAnnualRevolution)
    assert response.json() == adapter.dump_python(abu_mashar_annual_revolution(**request), mode="json")


def test_openapi_exposes_the_canonical_policy(client):
    schema = client.get("/openapi.json").json()
    assert "post" in schema["paths"][_ROUTE]
    fields = schema["components"]["schemas"]["AbuMasharAnnualRevolution"]["properties"]
    assert fields["policy"]["const"] == "abu_mashar_almagest_v1"
    assert fields["table_model"]["const"] == "ptolemy_almagest_longitude_v1"
    assert fields["location_policy"]["const"] == "birthplace"
    assert fields["house_system"]["const"] == "Alcabitius"


@pytest.mark.parametrize(
    "change",
    [{"ordinal": True}, {"ordinal": 0}, {"latitude": 91}, {"birth_jd_ut1": 0}, {"return_longitude": 13}],
)
def test_request_rejects_out_of_domain_or_policy_override(client, change):
    assert client.post(_ROUTE, json=_REQUEST | change).status_code == 422

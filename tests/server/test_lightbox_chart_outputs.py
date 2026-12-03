"""Evidence for the chart result and its reduction envelope through HTTP."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import math
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from moira import Moira
from moira._ephemeris_time import _ut1_to_ephemeris_tt
from moira.facade import mean_lilith, mean_node, planet_at, true_lilith, true_node
from moira.julian import jd_from_datetime, utc_to_tt, utc_to_ut1
from moira.obliquity import true_obliquity
from moira_server.app import create_app
from moira_server.cache import ChartLRUCache
from moira_server.config import ServerConfig
from moira_server.dependencies import get_engine
from scripts.replay_lightbox_receipts import CHART_AUTHORITY_BODIES, CHART_COMPOSITION_CASES

pytestmark = [pytest.mark.loopback, pytest.mark.requires_ephemeris]
ROUTES = {
    "chart": "/v1/chart",
    "chart_reduction": "/v1/chart/reduction",
}
J2000_DATE = "2000-01-01T12:00:00Z"
ECLIPSE_DATE = "2024-04-08T14:00:00-04:00"
OBSERVER = {"observer_lat": 40.7128, "observer_lon": -74.006, "observer_elev_m": 10.0}
AU_KM = 149597870.7
AUTHORITY_PATH = Path(__file__).parents[1] / "evidence" / "lightbox" / "chart_horizons_reference.json"


@pytest.fixture(params=ROUTES)
def surface(request):
    return request.param


def _client(engine) -> TestClient:
    app = create_app(ServerConfig(docs_enabled=False))
    app.dependency_overrides[get_engine] = lambda: engine
    app.state.chart_cache = ChartLRUCache(maxsize=8)
    return TestClient(app)


def _chart_from_http(client, surface: str, request: dict) -> tuple[dict, dict]:
    response = client.post(ROUTES[surface], json=request)
    assert response.status_code == 200, response.text
    payload = response.json()
    if surface == "chart_reduction":
        assert set(payload) == {"result", "reduction"}
        return payload["result"], payload["reduction"]
    truth = payload.pop("computation_truth")
    return payload, truth


def _record(record_property, surface: str, case: str, residuals: dict) -> None:
    record_property(f"lightbox_{surface}", json.dumps({"case": case, "residuals": residuals}))


def _direction_difference_arcsec(actual: dict, expected: dict) -> float:
    lat1, lat2 = math.radians(actual["latitude"]), math.radians(expected["latitude_deg"])
    longitude_difference = math.radians(math.remainder(actual["longitude"] - expected["longitude_deg"], 360.0))
    square = math.sin((lat1 - lat2) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(longitude_difference / 2) ** 2
    return math.degrees(2 * math.asin(math.sqrt(square))) * 3600


def test_chart_matches_offline_horizons_positions_and_ranges(moira_engine, surface, record_property):
    authority = json.loads(AUTHORITY_PATH.read_text(encoding="utf-8"))["scenarios"]
    assert set(authority) == {"j2000-geocentric", "eclipse-topocentric-moon"}
    assert set(authority["j2000-geocentric"]["body_samples"]) == set(CHART_AUTHORITY_BODIES)
    assert set(authority["eclipse-topocentric-moon"]["body_samples"]) == {"Moon"}
    requests = {
        "j2000-geocentric": {"dt": J2000_DATE},
        "eclipse-topocentric-moon": {"dt": ECLIPSE_DATE, "bodies": ["Moon"], "include_nodes": False, **OBSERVER},
    }
    with _client(moira_engine) as client:
        for case, request in requests.items():
            chart, truth = _chart_from_http(client, surface, request)
            for body, evidence in authority[case]["body_samples"].items():
                before, center, after = evidence["samples"]
                assert truth["major_body_ephemeris_jd_tt"] == pytest.approx(center["jd_tt"], abs=1e-9, rel=0)
                observed = chart["planets"][body]
                residuals = {
                    "direction_arcsec": _direction_difference_arcsec(observed, center),
                    "distance_km": observed["distance"] - center["distance_au"] * AU_KM,
                }
                if case == "j2000-geocentric":
                    rate = math.remainder(after["longitude_deg"] - before["longitude_deg"], 360) / (after["jd_tt"] - before["jd_tt"])
                    residuals["speed_deg_per_day"] = observed["speed"] - rate
                    assert abs(residuals["speed_deg_per_day"]) < 0.002
                    assert residuals["direction_arcsec"] < 1.0
                    assert abs(residuals["distance_km"]) < 0.25
                else:
                    assert residuals["direction_arcsec"] < 2.0
                    assert abs(residuals["distance_km"]) < 2.0
                _record(record_property, surface, f"{case}/{body}", residuals)


_CATALOG_SELECTION = ["Sun", "Ceres", "comet:1P/Halley"]
CATALOG_CASES = ("catalog-selection", "topocentric-asteroid")
_CASES = {
    "default-with-nodes": ({"dt": J2000_DATE}, CHART_AUTHORITY_BODIES),
    "topocentric-selection": (
        {"dt": ECLIPSE_DATE, "bodies": ["Moon", "Sun"], "include_nodes": False, **OBSERVER},
        ("Moon", "Sun"),
    ),
    "unknown-time-default": (
        {"dt": J2000_DATE, "time_unknown": True}, tuple(body for body in CHART_AUTHORITY_BODIES if body != "Moon"),
    ),
    "unknown-time-selection": (
        {"dt": J2000_DATE, "time_unknown": True, "bodies": ["Mars", "Venus"], "include_nodes": False},
        ("Mars", "Venus"),
    ),
    "empty-selection": ({"dt": J2000_DATE, "bodies": [], "include_nodes": False}, ()),
    "historical-selection": (
        {"dt": "1500-01-01T00:00:00Z", "bodies": ["Moon"], "include_nodes": False}, ("Moon",),
    ),
    "catalog-selection": (
        {"dt": "1986-02-09T12:00:00Z", "bodies": _CATALOG_SELECTION, "include_nodes": False},
        tuple(_CATALOG_SELECTION),
    ),
    "topocentric-asteroid": (
        {"dt": J2000_DATE, "bodies": ["Ceres"], "include_nodes": False, **OBSERVER}, ("Ceres",),
    ),
}


def _compare_position(observed: dict, vessel) -> None:
    for field in ("longitude", "latitude", "distance", "speed", "sign_degree"):
        assert observed[field] == pytest.approx(getattr(vessel, field), abs=1e-8, rel=1e-13)
    assert observed["distance_au"] == pytest.approx(vessel.distance / AU_KM, rel=1e-14)
    for field in ("name", "retrograde", "is_topocentric", "sign", "sign_symbol"):
        assert observed[field] == getattr(vessel, field)


def _verify_assembly(client, engine, surface: str, case: str, record_property) -> None:
    request, bodies = _CASES[case]
    chart, truth = _chart_from_http(client, surface, request)
    assert _chart_from_http(client, surface, request) == (chart, truth)  # Warm cache path.
    reader = engine._reader
    dt = datetime.fromisoformat(request["dt"])
    jd = jd_from_datetime(dt)
    ut1, civil_tt = utc_to_ut1(jd), utc_to_tt(jd)
    topocentric = "observer_lat" in request
    ephemeris_tt = _ut1_to_ephemeris_tt(ut1, reader) if set(bodies) & set(CHART_AUTHORITY_BODIES) else None
    assert truth["engine_surface"] == "Moira.chart" and truth["source_vessel"] == "Chart"
    assert truth["requested_datetime"] == dt.isoformat()
    assert abs((datetime.fromisoformat(truth["normalized_datetime_utc"]) - dt.astimezone(timezone.utc)).total_seconds()) < 0.00005
    assert truth["jd_ut"] == chart["jd_ut"] == jd
    assert truth["jd_ut1"] == ut1 and truth["jd_tt"] == civil_tt
    assert truth["major_body_ephemeris_jd_tt"] == ephemeris_tt
    assert truth["delta_t_seconds"] == chart["delta_t"] == (civil_tt - ut1) * 86400
    assert truth["obliquity_deg"] == chart["obliquity"] == true_obliquity(civil_tt)
    assert truth["time_unknown_requested"] == request.get("time_unknown", False)
    assert truth["requested_bodies"] == request.get("bodies")
    assert truth["effective_bodies"] == truth["returned_bodies"] == list(bodies)
    assert list(chart["planets"]) == list(bodies) == list(truth["planet_reductions"])
    assert truth["topocentric_requested"] is topocentric
    assert truth["observer"]["latitude"] == request.get("observer_lat")
    assert truth["observer"]["longitude"] == request.get("observer_lon")
    assert truth["observer"]["elevation_m"] == request.get("observer_elev_m", 0.0)
    assert (truth["observer"]["local_sidereal_time_deg"] is not None) is topocentric
    assert truth["stage_sequence"] == [
        "datetime_to_jd", "utc_to_tt", "utc_to_ut1", "optional_local_sidereal_time",
        "all_planets_at", "optional_node_assembly", "chart_vessel_materialization",
    ]
    observer = {**OBSERVER, "lst_deg": truth["observer"]["local_sidereal_time_deg"]} if topocentric else {}
    for name, observed in chart["planets"].items():
        expected_tt = ephemeris_tt if name in CHART_AUTHORITY_BODIES else None
        expected = planet_at(name, ut1, reader=reader, jd_tt=expected_tt, **observer)
        _compare_position(observed, expected)
        trace = truth["planet_reductions"][name]
        assert trace["selection_surface"] == "chart.planets[body]"
        assert trace["source_vessel"] == "PlanetData"
        assert trace["topocentric_applied"] == observed["is_topocentric"]
        assert trace["frame"] == "ecliptic" and trace["center"] == "geocentric"
        assert all(trace[which] for which in ("apparent", "aberration", "grav_deflection", "nutation"))
        assert trace["stage_sequence"]

    include_nodes = request.get("include_nodes", True)
    assert truth["include_nodes_requested"] is include_nodes
    assert truth["include_nodes_returned"] is include_nodes
    expected_nodes = {
        "True Node": true_node, "Mean Node": mean_node, "Lilith": mean_lilith, "True Lilith": true_lilith,
    } if include_nodes else {}
    assert set(chart["nodes"]) == set(truth["node_reductions"]) == set(expected_nodes)
    for name, calculate in expected_nodes.items():
        kwargs = {"reader": reader} if name.startswith("True") else {}
        expected = calculate(ut1, **kwargs)
        observed = chart["nodes"][name]
        assert (observed["longitude"], observed["speed"]) == (expected.longitude, expected.speed)
        assert truth["node_reductions"][name]["source_surface"] == f"moira.{calculate.__name__}"
        assert truth["node_reductions"][name]["stage_sequence"]

    if case == "historical-selection":
        assert abs(ephemeris_tt - civil_tt) * 86400 > 1.0
        wrong_clock = planet_at("Moon", ut1, reader=reader, jd_tt=civil_tt)
        assert abs(chart["planets"]["Moon"]["longitude"] - wrong_clock.longitude) * 3600 > 0.1
    _record(record_property, surface, case, {"field_mismatches": 0})


@pytest.mark.parametrize("case", [case for case in CHART_COMPOSITION_CASES if case not in CATALOG_CASES])
def test_chart_composes_selected_body_clock_and_node_results(moira_engine, surface, case, record_property):
    with _client(moira_engine) as client:
        _verify_assembly(client, moira_engine, surface, case, record_property)


@pytest.mark.parametrize("case", CATALOG_CASES)
def test_chart_composes_admitted_asteroid_and_comet(small_body_reader_pool, monkeypatch, surface, case, record_property):
    with monkeypatch.context() as constructors:
        constructors.setattr(Moira, "_try_initialize_reader", lambda self: None)
        engine = Moira()
    engine._reader_obj = small_body_reader_pool
    try:
        with _client(engine) as client:
            _verify_assembly(client, engine, surface, case, record_property)
    finally:
        engine._reader_obj = None


@pytest.mark.parametrize("overrides", [
    {"dt": "2000-01-01T12:00:00"},
    {"bodies": ["not a body"]},
    {"bodies": ["Halley"]},
    {"time_unknown": True, "bodies": ["Moon"]},
    {"time_unknown": True, **OBSERVER},
    {"bodies": ["comet:1P/Halley"], **OBSERVER},
    {"observer_lat": 40},
    {"observer_lat": 91, "observer_lon": 0},
])
def test_chart_refuses_unsupported_body_time_or_observer(moira_engine, surface, overrides):
    with _client(moira_engine) as client:
        response = client.post(ROUTES[surface], json={"dt": J2000_DATE, **overrides})
    assert response.status_code == 422, response.text

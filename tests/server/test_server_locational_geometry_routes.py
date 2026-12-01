"""Facade and HTTP contracts for the locational geometry products."""

from datetime import datetime
from fractions import Fraction

import pytest
from fastapi.testclient import TestClient

from moira import Moira
from moira.astrocartography import zenith_nadir_points
from moira_server.app import create_app
from moira_server.config import ServerConfig

pytestmark = pytest.mark.loopback

_ACG = "/v1/astrocartography"
_GEO = "/v1/geodetic"
_LOCAL = "/v1/local-space"
_JD = 2451545.0
_DIRECTIONS = {
    "Sun": {"right_ascension_deg": 30.0, "declination_deg": 10.0},
    "Moon": {"right_ascension_deg": 130.0, "declination_deg": -5.0},
}
_LINE = {"body": "Sun", "angle": "MC", "right_ascension_deg": 30.0, "declination_deg": 0.0, "gast_deg": 0.0}
_FIRST_NATAL = {"dt": "1990-04-03T11:00:00Z", "latitude": 51.5, "longitude": -0.1}
_SECOND_NATAL = {"dt": "1993-10-29T07:00:00Z", "latitude": 40.7, "longitude": -74.0}
_COMPOSITE_FRAME = {"greenwich_sidereal_deg": 10.0, "obliquity_deg": 23.44}


def _client(monkeypatch, engine):
    monkeypatch.setattr("moira_server.app.create_engine", lambda config: engine)
    return TestClient(create_app(ServerConfig(docs_enabled=False, prewarm_enabled=False)))


@pytest.fixture
def direct_client(monkeypatch):
    with monkeypatch.context() as initialization:
        initialization.setattr(Moira, "_try_initialize_reader", lambda self: None)
        engine = Moira()
        with _client(monkeypatch, engine) as client:
            yield client


@pytest.fixture
def dated_client(monkeypatch, moira_engine):
    with _client(monkeypatch, moira_engine) as client:
        yield client


def _post(client, path, data):
    response = client.post(path, json=data)
    assert response.status_code == 200, response.text
    return response.json()


def test_facade_and_openapi_publish_the_locational_surfaces():
    methods = {
        "fixed_direction_paran_contacts", "finite_distance_moon_paran_contacts",
        "local_space_destination_alignment", "zenith_nadir_points", "prime_vertical_loci", "relocated_angle_arrivals",
        "zodiacal_aspect_to_angle_lines", "placidian_aspect_to_angle_lines", "aspect_to_angle_lines_at",
        "aspect_angle_point_at", "sample_aspect_angle_locus", "nearest_angular_line_point",
        "local_space_angular_crossings", "zodiacal_midpoint_to_angle_lines", "zodiacal_midpoint_to_angle_lines_at",
        "midpoint_angle_point_at", "sample_midpoint_angle_locus", "geodetic_aspect_to_angle_lines",
        "geodetic_midpoint_to_angle_lines", "geodetic_angle_point_at", "geodetic_birth_time_loci",
        "geodetic_birth_time_membership", "geodetic_aspect_birth_time_loci", "geodetic_aspect_birth_time_membership",
        "geodetic_midpoint_birth_time_loci", "geodetic_midpoint_birth_time_membership",
        "transiting_astrocartography", "synastry_astrocartography", "davison_astrocartography", "composite_astrocartography",
    }
    assert all(callable(getattr(Moira, method, None)) for method in methods)
    assert Moira.zenith_nadir_points is zenith_nadir_points
    paths = create_app(ServerConfig(docs_enabled=False)).openapi()["paths"]
    expected = {
        *(_ACG + suffix for suffix in (
            "/parans/birth-moment", "/zenith-nadir", "/prime-vertical", "/nearest-point", "/relocated-angle-arrivals",
            "/aspect-lines", "/midpoint-lines", "/dynamic/transits", "/relationships/synastry",
            "/relationships/davison", "/relationships/composite",
        )),
        *(_GEO + suffix for suffix in ("/aspect-lines", "/midpoint-lines", "/birth-time-loci")),
        _LOCAL + "/destination-alignment", _LOCAL + "/angular-crossings",
    }
    assert all("post" in paths.get(path, {}) for path in expected)


def test_fixed_direction_and_local_space_queries_without_a_kernel(direct_client):
    directions = {"directions": _DIRECTIONS, "gast_deg": 0.0}
    points = _post(direct_client, _ACG + "/zenith-nadir", directions)
    assert len(points) == 4 and points[0]["longitude"] == 30.0
    prime = _post(direct_client, _ACG + "/prime-vertical", {**directions, "sample_step_deg": 10.0})
    assert prime[0]["planet"] == "Sun" and prime[0]["runs"]
    parans = _post(direct_client, _ACG + "/parans/birth-moment", {**directions, "jd_ut1": _JD})
    assert parans["result"]["direction_model"] == "fixed_apparent_equatorial_of_date"
    assert parans["result"]["contacts"] and "coverage_complete" in parans
    nearest = _post(direct_client, _ACG + "/nearest-point", {"line": _LINE, "site": [0.0, 20.0]})
    assert nearest["closest_point"]["longitude_deg"] == pytest.approx(30.0)
    assert nearest["angular_distance_deg"] == pytest.approx(10.0)
    align = _post(direct_client, _LOCAL + "/destination-alignment", {
        "origin": [0.0, 0.0], "destination": [0.0, 30.0], "planetary_azimuth_deg": 90.0,
    })
    assert align["direction"] == "toward"
    assert align["cross_track_angle_deg"] == pytest.approx(0.0, abs=1e-12)
    crossings = _post(direct_client, _LOCAL + "/angular-crossings", {
        "line": _LINE, "origin": [0.0, 0.0], "planetary_azimuth_deg": 90.0, "path": "forward",
    })
    assert crossings["status"] == "resolved"
    assert crossings["crossings"][0]["point"]["longitude_deg"] == pytest.approx(30.0)


@pytest.mark.parametrize("kind", ["zodiacal", "placidian_mundane"])
def test_direct_aspect_routes_evaluate_and_sample_analytic_loci(direct_client, kind):
    fields = ({"ecliptic_longitude_deg": 359.0, "obliquity_deg": 23.44} if kind == "zodiacal"
              else {"right_ascension_deg": 359.0, "declination_deg": -2.0})
    result = _post(direct_client, _ACG + "/aspect-lines", {
        "source": {"kind": kind, "body": "Sun", "gast_deg": 0.0, **fields},
        "angles": ["MC"], "aspects": [60], "latitudes": [0.0], "sampling": {"latitude_step_deg": 30.0},
    })
    assert len(result["figure"]["loci"]) == 2
    assert len(result["evaluations"]) == 2
    assert all(item["points"][0]["longitude_deg"] is not None and item["samples"]["runs"] for item in result["evaluations"])


def test_direct_midpoint_and_geodetic_routes_preserve_exact_opposition(direct_client):
    positions = {"Sun": 0.0, "Moon": 180.0}
    pair = [["Sun", "Moon"]]
    sky = _post(direct_client, _ACG + "/midpoint-lines", {
        "source": {"kind": "positions", "ecliptic_longitudes_deg": positions, "gast_deg": 0.0, "obliquity_deg": 23.44},
        "pairs": pair, "angles": ["MC"], "latitudes": [0.0], "sampling": {"latitude_step_deg": 30.0},
    })
    assert sky["figure"]["axes"][0]["status"] == "exact_opposition"
    assert {row["points"][0]["longitude_deg"] for row in sky["evaluations"]} == {-90.0, 90.0}
    source = {"kind": "positions", "positions": positions, "source_frame": "apparent_tropical_ecliptic"}
    geo = _post(direct_client, _GEO + "/midpoint-lines", {
        "source": source, "pairs": pair, "obliquity": 23.44, "latitudes": [0.0], "angles": ["MC"],
    })
    assert geo["figure"]["axes"][0]["status"] == "exact_opposition"
    assert {row["points"][0]["longitude_deg"] for row in geo["evaluations"]} == {-90.0, 90.0}
    assert all(row["latitude_intervals_deg"] == [[-90.0, 90.0]] for row in geo["evaluations"])
    aspects = _post(direct_client, _GEO + "/aspect-lines", {
        "source": source, "obliquity": 23.44, "angles": ["MC"], "aspects": [60], "latitudes": [50.0],
    })
    assert len(aspects["evaluations"]) == 4


def test_contract_rejects_invalid_or_unavailable_requests(direct_client):
    bad = direct_client.post(_ACG + "/nearest-point", json={"line": _LINE, "site": [True, 0.0]})
    assert bad.status_code == 422
    not_loaded = direct_client.post(_ACG + "/aspect-lines", json={
        "source": {"kind": "epoch", "body": "Sun", "jd_ut1": _JD, "geometry": "zodiacal"},
    })
    assert not_loaded.status_code == 503
    unbounded = direct_client.post(_ACG + "/prime-vertical", json={
        "directions": _DIRECTIONS, "gast_deg": 0.0, "sample_step_deg": 1e-12,
    })
    assert unbounded.status_code == 422
    invalid_frame = direct_client.post(_ACG + "/dynamic/transits", json={
        "epochs_jd_ut": [_JD], "bodies": ["Sun"], "natal_jd_ut1": _JD, "observer_longitude": 0.0,
    })
    assert invalid_frame.status_code == 422


def test_supplied_composite_maps_without_a_kernel(direct_client):
    result = _post(direct_client, _ACG + "/relationships/composite", {
        "supplied": {"planets": {"Sun": 180.0}, "jd_mean": _JD},
        "frame": {"greenwich_sidereal_deg": -1e-15, "obliquity_deg": 23.44},
        "lat_step": 30.0,
    })
    assert result["construction_truth"] is None
    assert result["natal_sources"] is None
    assert result["jd_mean"] == _JD and result["tropical_longitudes"] == {"Sun": 180.0}
    ic = next(line for line in result["lines"] if line["line_type"] == "IC")
    assert ic["longitude"] == 1e-15


@pytest.mark.requires_ephemeris
def test_dated_angular_products_use_the_engine_reader(dated_client):
    epoch = {"kind": "epoch", "jd_ut1": _JD}
    aspect = _post(dated_client, _ACG + "/aspect-lines", {
        "source": {**epoch, "body": "Sun", "geometry": "zodiacal"}, "angles": ["MC"], "aspects": [60],
    })
    assert aspect["figure"]["epoch"]["jd_ut1"] == _JD
    midpoint = _post(dated_client, _ACG + "/midpoint-lines", {
        "source": epoch, "pairs": [["Sun", "Moon"]], "angles": ["MC"],
    })
    assert midpoint["figure"]["epoch"]["jd_ut1"] == _JD
    geodetic = _post(dated_client, _GEO + "/aspect-lines", {
        "source": {**epoch, "bodies": ["Sun"]}, "obliquity": 23.44, "aspects": [60], "angles": ["MC"],
    })
    assert geodetic["figure"]["snapshot"]["jd_ut1"] == _JD
    arrivals = _post(dated_client, _ACG + "/relocated-angle-arrivals", {
        "body": "Sun", "anchor_jd_ut1": _JD, "latitude_deg": 20.0, "longitude_deg": 30.0,
        "start_jd_ut1": _JD, "end_jd_ut1": _JD + 0.03125, "angles": ["MC"],
    })
    assert arrivals["result"]["axes"]["jd_ut1"] == _JD and arrivals["complete"]
    parans = _post(dated_client, _ACG + "/parans/birth-moment", {
        "directions": _DIRECTIONS, "gast_deg": 280.0, "jd_ut1": _JD, "lunar_model": "finite_distance",
    })
    assert parans["result"]["direction_model"] == "acg_finite_distance_moon"


@pytest.mark.requires_ephemeris
@pytest.mark.parametrize("kind", ["body", "aspect", "midpoint"])
def test_geodetic_birth_time_queries_and_exact_witness_serialization(dated_client, kind):
    query = {"site": [55.0, 10.0], "angle": "MC"}
    options = {"body": "Sun"} if kind != "midpoint" else {"pair": ["Sun", "Moon"]}
    if kind == "aspect":
        query["signed_aspect_deg"] = 60
        options["aspects"] = [60]
    result = _post(dated_client, _GEO + "/birth-time-loci", {
        "kind": kind, "start_jd_ut1": _JD, "end_jd_ut1": _JD + 0.03125,
        "obliquity": 23.44, "queries": [query], **options,
    })
    assert result["kind"] == kind and result["complete"] and len(result["membership"]) == 1
    if kind != "body":
        locus = result["loci"]["branches"][0]["cells"][0] if kind == "aspect" else result["loci"]["cells"][0]["rays"][0]
        _, witness = locus["point_witnesses"][0]
        assert isinstance(witness, str)
        assert isinstance(Fraction(witness), Fraction)


@pytest.mark.requires_ephemeris
def test_natal_frame_transits_publish_both_clock_pairs(dated_client):
    result = _post(dated_client, _ACG + "/dynamic/transits", {
        "epochs_jd_ut": [_JD, _JD + 0.125], "bodies": ["Sun"], "natal_jd_ut1": _JD, "lat_step": 30.0,
    })
    assert result["computation_truth"]["natal_jd_ut1"] == _JD
    a, b = (row["computation_truth"] for row in result["snapshots"])
    assert a["natal_jd_tt"] == b["natal_jd_tt"] == a["jd_tt"]
    assert a["apparent_sidereal_time_deg"] == b["apparent_sidereal_time_deg"]
    assert b["observer_latitude"] is None and a["jd_ut"] < b["jd_ut"]


@pytest.mark.requires_ephemeris
def test_relationship_maps_publish_their_distinct_frames(dated_client):
    first, second = _FIRST_NATAL, _SECOND_NATAL
    synastry = _post(dated_client, _ACG + "/relationships/synastry", {
        "first": {**first, "bodies": ["Sun"]}, "second": {**second, "bodies": ["Sun"]},
        "layer_ids": ["one", "two"], "lat_step": 30.0,
    })
    a, b = synastry["layers"]
    assert (a["layer_id"], b["layer_id"]) == ("one", "two")
    assert a["jd_ut1"] != b["jd_ut1"] and len(a["lines"]) == len(b["lines"]) == 4
    davison = _post(dated_client, _ACG + "/relationships/davison", {
        "chart": {"first": first, "second": second, "method": "corrected"}, "bodies": ["Sun"], "lat_step": 30.0,
    })
    assert davison["source_jd_utc"] == davison["construction_truth"]["used_jd"]
    assert davison["construction_truth"]["method"] == "corrected"
    composite = _post(dated_client, _ACG + "/relationships/composite", {
        "chart": {"first": first, "second": second, "method": "midpoint"}, "bodies": ["Sun"], "lat_step": 30.0,
        "frame": {"greenwich_sidereal_deg": 10.0, "obliquity_deg": 23.44},
    })
    assert composite["frame"]["policy"] == "explicit_tropical_zero_latitude"
    assert all(source["body_origins"] == {"Sun": "geocentric"} for source in composite["natal_sources"])
    assert set(composite["tropical_longitudes"]) == {"Sun"} and len(composite["lines"]) == 4


@pytest.mark.parametrize("duplicate", [["Sun", "Sun"], ["Ceres", "asteroid:Ceres"]])
def test_synastry_rejects_duplicate_body_identities_before_reader_access(direct_client, duplicate):
    response = direct_client.post(_ACG + "/relationships/synastry", json={
        "first": _FIRST_NATAL, "second": {**_SECOND_NATAL, "bodies": duplicate}, "lat_step": 30.0,
    })
    assert response.status_code == 422
    assert "distinct bodies" in response.json()["message"]


@pytest.mark.requires_ephemeris
@pytest.mark.parametrize("method", ["midpoint", "reference_place"])
def test_composite_reports_actual_natal_origins_by_body(dated_client, moira_engine, method):
    observer = {"observer_lat": 51.5, "observer_lon": -0.1, "observer_elev_m": 120.0}
    chart_payload = {"first": _FIRST_NATAL, "second": _SECOND_NATAL, "method": method}
    payload = {"chart": chart_payload, "frame": _COMPOSITE_FRAME, "bodies": ["Moon", "True Node"], "lat_step": 30.0}
    route = _ACG + "/relationships/composite"
    geocentric = _post(dated_client, route, payload)
    topocentric = _post(dated_client, route, {
        **payload, "chart": {**chart_payload, "first": {**_FIRST_NATAL, **observer}},
    })
    chart_a = moira_engine.chart(datetime.fromisoformat(_FIRST_NATAL["dt"]), **observer)
    chart_b = moira_engine.chart(datetime.fromisoformat(_SECOND_NATAL["dt"]))
    expected = moira_engine.composite_chart(chart_a, chart_b).longitudes()
    assert topocentric["tropical_longitudes"] == {name: expected[name] for name in payload["bodies"]}
    assert abs(topocentric["tropical_longitudes"]["Moon"] - geocentric["tropical_longitudes"]["Moon"]) > 0.3
    geo_a, geo_b = geocentric["natal_sources"]
    top_a, top_b = topocentric["natal_sources"]
    assert geo_a["body_origins"] == {"Moon": "geocentric", "True Node": "geocentric"}
    assert top_a == {"jd_utc": chart_a.jd_ut, "time_unknown": False, **observer,
                     "body_origins": {"Moon": "topocentric", "True Node": "geocentric"}}
    assert geo_b == top_b
    assert topocentric["construction_truth"]["method"] == method


@pytest.mark.parametrize("route", ["synastry", "davison", "composite"])
@pytest.mark.parametrize("bad_dt", ["0001-01-01T00:00:00+01:00", "9999-12-31T23:59:59-01:00"])
def test_relationship_maps_reject_unrepresentable_utc_dates_before_reader_access(direct_client, route, bad_dt):
    chart = {"first": {**_FIRST_NATAL, "dt": bad_dt}, "second": _SECOND_NATAL}
    payload = chart if route == "synastry" else {"chart": chart}
    if route == "composite":
        payload["frame"] = _COMPOSITE_FRAME
    response = direct_client.post(f"{_ACG}/relationships/{route}", json=payload)
    assert response.status_code == 422
    assert "representable in UTC" in response.json()["message"]


@pytest.mark.parametrize(("route", "chart_options", "first_options", "message"), [
    ("davison", {}, {"observer_lat": 30.0}, "Extra inputs are not permitted"),
    ("davison", {}, {"observer_elev_m": 500.0}, "Extra inputs are not permitted"),
    ("davison", {}, {"include_nodes": False}, "Extra inputs are not permitted"),
    ("davison", {"reference_longitude": 8.0}, {}, "only used by the reference_place method"),
    ("davison", {"method": "reference_place", "reference_latitude": 6.0}, {}, "requires reference_latitude"),
    ("composite", {"method": "midpoint", "house_system": "invalid"}, {}, "require the reference_place"),
    ("composite", {"method": "midpoint"}, {"house_system": "W"}, "require the reference_place"),
    ("composite", {"method": "midpoint", "include_nodes": False}, {}, "Extra inputs are not permitted"),
    ("composite", {}, {"observer_lon": -0.1}, "observer_lat and observer_lon together"),
    ("composite", {}, {"observer_elev_m": 120.0}, "requires a topocentric observer"),
])
def test_relationship_maps_reject_unused_settings(direct_client, route, chart_options, first_options, message):
    chart = {"first": {**_FIRST_NATAL, **first_options}, "second": _SECOND_NATAL, **chart_options}
    payload = {"chart": chart}
    if route == "composite":
        payload["frame"] = _COMPOSITE_FRAME
    response = direct_client.post(f"{_ACG}/relationships/{route}", json=payload)
    assert response.status_code == 422
    assert message in response.json()["message"]


@pytest.mark.requires_ephemeris
def test_davison_map_accepts_the_explicit_reference_place(dated_client):
    result = _post(dated_client, _ACG + "/relationships/davison", {
        "chart": {"first": _FIRST_NATAL, "second": _SECOND_NATAL, "method": "reference_place",
                  "reference_latitude": 6.0, "reference_longitude": 8.0},
        "bodies": ["Sun"], "lat_step": 30.0,
    })
    assert (result["layer"]["latitude"], result["layer"]["longitude"]) == (6.0, 8.0)
    assert result["construction_truth"]["method"] == "reference_place"


def test_geodetic_midpoint_resolves_source_labels_and_canonical_ids(direct_client):
    source = {"kind": "positions", "positions": {"Ceres": 10.0, "Sun": 20.0}, "source_frame": "tropical"}
    payload = {"source": source, "obliquity": 23.44, "latitudes": [0.0]}
    route = _GEO + "/midpoint-lines"
    names = _post(direct_client, route, {**payload, "pairs": [["Ceres", "Sun"]]})
    qualified = _post(direct_client, route, {**payload, "pairs": [["asteroid:Ceres", "sun"]]})
    assert names == qualified
    assert set(names["figure"]["axes"][0]["pair"]) == {"asteroid:Ceres", "Sun"}
    for pairs, detail in (
        ([["Ceres", "asteroid:Ceres"]], "pair members must be distinct"),
        ([["Ceres", "Sun"], ["sun", "asteroid:Ceres"]], "pairs must be distinct"),
        ([["Ceres", "Moon"]], "absent from snapshot"),
    ):
        response = direct_client.post(route, json={**payload, "pairs": pairs})
        assert response.status_code == 422
        assert detail in response.json()["message"]


@pytest.mark.requires_ephemeris
def test_dated_geodetic_midpoint_keeps_failed_snapshot_members(dated_client):
    result = _post(dated_client, _GEO + "/midpoint-lines", {
        "source": {"kind": "epoch", "jd_ut1": _JD, "bodies": ["cErEs", "Sun", "Moon"],
                   "error_policy": "collect"},
        "obliquity": 23.44, "pairs": [["cErEs", "Sun"], ["Moon", "Sun"]],
    })
    assert {frozenset(row["pair"]): row["status"] for row in result["figure"]["axes"]} == {
        frozenset(("asteroid:Ceres", "Sun")): "unavailable",
        frozenset(("Moon", "Sun")): "oriented",
    }

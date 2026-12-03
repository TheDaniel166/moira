"""Measured astronomical composition and geometry through the chart-wheel HTTP route."""

import cmath
from fractions import Fraction
from itertools import combinations
import math
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from moira import Chart, Moira, PlanetData
from moira.aspects import find_aspects
from moira.constants import HOUSE_SYSTEM_NAMES
from moira.houses import HouseCusps, classify_house_system
from moira_server.app import create_app
from moira_server.config import ServerConfig
from moira_server.dependencies import get_engine
from moira_server.services import chart_wheel
from scripts.compare_swetest import _parse_iterations
from tests.server.test_lightbox_house_outputs import _civil_datetime_for_ut1
from tests.support.lightbox_position_reference import (
    APPARENT_REFERENCE,
    direction_error_arcsec,
    record_position_evidence,
)


pytestmark = pytest.mark.loopback
_ROUTE = "/v1/website/chart-wheel/packet"
_SURFACE = "chart_wheel_packet"
_EPOCH = "2000-01-01T12:00:00Z"
_ECLIPSE_DATE = "2024-04-08T14:00:00-04:00"
_CITY = {"latitude": 51.5, "longitude": -0.1}
_ANGLE_TOL = 1e-9
_COORD_TOL = 1e-12
_SIGNS = tuple("Aries Taurus Gemini Cancer Leo Virgo Libra Scorpio Sagittarius Capricorn Aquarius Pisces".split())
_SYMBOLS = tuple("♈♉♊♋♌♍♎♏♐♑♒♓")
_SWISS_FIXTURE = Path(__file__).parents[1] / "fixtures" / "swe_t.exp"


def _client(engine, monkeypatch):
    monkeypatch.setattr("moira_server.app.create_engine", lambda config: engine)
    app = create_app(ServerConfig(docs_enabled=False, prewarm_enabled=False))
    app.dependency_overrides[get_engine] = lambda: engine
    return TestClient(app)


def _post(client, route, request):
    response = client.post(route, json=request)
    assert response.status_code == 200, (route, request, response.text)
    payload = response.json()
    if route != _ROUTE:
        payload.pop("computation_truth", None)
    return payload


def _phase(degrees, radius=1.0):
    return cmath.rect(radius, degrees * (math.pi / 180))


def _circle_gap(left, right):
    return abs(math.remainder(left - right, 360.0))


def _assert_house_owner(cusps, longitude):
    # Resolve the first containing edge in the ordered cusp cycle, including
    # wraparound and coincident cusps. The left boundary owns the longitude.
    for i, (left, right) in enumerate(zip(cusps, cusps[1:] + cusps[:1], strict=True), start=1):
        if left <= longitude < right or (right < left and (longitude >= left or longitude < right)):
            return i
    return min(range(12), key=lambda i: _circle_gap(longitude, cusps[i])) + 1


def _components(longitudes, threshold):
    if threshold == 0:
        return set()
    groups = [{name} for name in longitudes]
    for left, right in combinations(longitudes, 2):
        if _circle_gap(longitudes[left], longitudes[right]) <= threshold:
            a = next(group for group in groups if left in group)
            b = next(group for group in groups if right in group)
            if a is not b:
                a.update(b)
                groups.remove(b)
    return {frozenset(group) for group in groups if len(group) > 1}


def _assert_aspect_members(packet, sources):
    config = packet["config"]
    available = {name: body["longitude"] for name, body in sources.items()}
    velocities = {name: body["speed"] for name, body in sources.items()}
    canonical = find_aspects(available, speeds=velocities, tier=config["aspect_tier"], orb_factor=config["orb_factor"],
                             optional_sets=tuple(config["optional_sets"])) if config["include_aspects"] else []
    expected = [(a.body1, a.body2, a.aspect, a.symbol, a.classification.tier.value,
                 a.classification.family.value, a.applying, a.allowed_orb) for a in canonical]
    actual = [(a["body1"], a["body2"], a["aspect"], a["symbol"], a["classification_tier"],
               a["family"], a["applying"], a["allowed_orb"]) for a in packet["aspects"]]
    assert actual == expected


def _measure_geometry(packet, request):
    config, truth = packet["config"], packet["computation_truth"]
    chart, houses = packet["chart"], packet["houses"]
    points = {item["key"]: item for item in packet["points"]}
    sources = chart["planets"] | chart["nodes"]
    assert len(points) == len(packet["points"]) and points.keys() == sources.keys()
    assert truth["source_vessel"] == "ChartWheelPacketResponse"
    assert truth["chart_engine_entrypoint"] == "Moira.chart"
    orientation = config["orientation"]
    using_asc = orientation.startswith("ascendant")
    anchor = houses["asc"] if using_asc else 0.0
    target = 180.0 if orientation.endswith("_left") else 0.0
    offset = (anchor + target) % 360
    rotation = _phase(target) * _phase(anchor)
    measured = {"angle_deg": 0.0, "coordinate": 0.0, "aspect_orb_deg": 0.0, "label_constraint_deg": 0.0,
                "policy_mismatches": 0}

    def angle(actual, expected):
        assert 0 <= actual < 360
        measured["angle_deg"] = max(measured["angle_deg"], _circle_gap(actual, expected))

    def point(actual, expected):
        measured["coordinate"] = max(measured["coordinate"], abs(complex(actual["x"], actual["y"]) - expected))

    angle(packet["orientation_offset_deg"], offset)
    assert truth["orientation"] == {
        "requested_orientation": orientation, "source": "house_ascendant" if using_asc else "fixed_aries",
        "anchor_longitude_deg": anchor, "offset_deg": packet["orientation_offset_deg"],
    }
    chart_nodes = request["chart"].get("include_nodes", True)
    cfg_nodes = request.get("config", {}).get("include_nodes", True)
    assert truth["node_selection"] == {
        "chart_requested_include_nodes": chart_nodes, "config_requested_include_nodes": cfg_nodes,
        "effective_include_nodes": cfg_nodes, "config_override_applied": chart_nodes != cfg_nodes,
    }
    assert bool(chart["nodes"]) is cfg_nodes
    house_truth = truth["houses"]
    if houses is None:
        assert packet["house_cusps"] == packet["house_sectors"] == []
        assert house_truth == dict(houses_requested=False, requested_system=None, effective_system=None,
                                   fallback_applied=None, fallback_reason=None, applied_policy=None)
        assert truth["house_engine_entrypoint"] is None
    else:
        assert truth["house_engine_entrypoint"] == "Moira.houses"
        assert house_truth == {
            "houses_requested": True, "requested_system": request["houses"].get("system"),
            "effective_system": houses["effective_system"], "fallback_applied": houses["fallback"],
            "fallback_reason": houses["fallback_reason"], "applied_policy": houses["policy"],
        }
        assert len(packet["house_cusps"]) == len(packet["house_sectors"]) == 12
        cusps = houses["cusps"]
        for index, cusp, sector in zip(range(12), packet["house_cusps"], packet["house_sectors"], strict=True):
            left, right = cusps[index], cusps[(index + 1) % 12]
            assert cusp["house"] == sector["house"] == index + 1
            assert cusp["longitude"] == sector["start_longitude"] == left and sector["end_longitude"] == right
            assert cusp["radius"] == sector["radius"] == config["house_radius"]
            angle(cusp["angle_deg"], offset - left)
            angle(sector["start_angle_deg"], offset - left)
            angle(sector["end_angle_deg"], offset - right)
            point(cusp["endpoint"], rotation * _phase(-left, config["house_radius"]))

    for index, segment in zip(range(12), packet["zodiac"], strict=True):
        left, right = index * 30, (index + 1) * 30
        assert (segment["sign"], segment["sign_symbol"]) == (_SIGNS[index], _SYMBOLS[index])
        assert (segment["start_longitude"], segment["end_longitude"]) == (left, right)
        assert segment["radius"] == config["zodiac_radius"]
        angle(segment["start_angle_deg"], offset - left)
        angle(segment["end_angle_deg"], offset - right)

    mode = config["label_mode"]
    for name, entry in points.items():
        source = sources[name]
        longitude = source["longitude"]
        is_node = name in chart["nodes"]
        assert entry["kind"] == ("node" if is_node else "planet")
        assert entry["longitude"] == longitude and entry["radius"] == config["point_radius"]
        assert entry["retrograde"] == (source["speed"] < 0 if is_node else source["retrograde"])
        assert entry["sign"] == source["sign"] and entry["sign_symbol"] == source["sign_symbol"]
        assert entry["sign_degree"] == source["sign_degree"]
        expected_priority = 100 if name in {"Sun", "Moon"} else (60 if is_node else 80)
        assert entry["label_priority"] == expected_priority
        assert entry["house"] == (_assert_house_owner(houses["cusps"], longitude) if houses else None)
        angle(entry["angle_deg"], offset - longitude)
        point(entry["position"], rotation * _phase(-longitude, config["point_radius"]))
        point(entry["label_position"], _phase(entry["label_angle_deg"], config["label_radius"]))
        assert entry["glyph"]
        sample_glyphs = {"Sun": ("☉", "Su"), "Moon": ("☽", "Mo"), "Mercury": ("☿", "Me"),
                         "True Node": ("☊", "NN")}
        if name in sample_glyphs:
            assert entry["glyph"] == sample_glyphs[name][config["glyph_set"] == "text"]
        label = {"hidden": "", "compact": entry["glyph"], "full": name, "standard": f"{entry['glyph']} {name}"}
        assert entry["label"] == label[mode] and entry["hidden_label"] is (mode == "hidden")
        displacement = (entry["label_angle_deg"] - entry["angle_deg"] + 180) % 360 - 180
        assert abs(entry["label_displacement_deg"] - displacement) < _ANGLE_TOL

    longitudes = {name: entry["longitude"] for name, entry in points.items()}
    groups = packet["collision_groups"]
    components = _components(longitudes, config["collision_orb_deg"])
    assert {frozenset(item["members"]) for item in groups} == components
    assignments = {}
    for group in groups:
        assert group["label_lane"] == group["group_id"]
        vectors = [_phase(longitudes[name]) for name in group["members"]]
        center = sum(vectors)
        zero = abs(center) <= len(vectors) * 1e-12
        expected = longitudes[min(group["members"], key=lambda name: (name.casefold(), name))] if zero else math.degrees(cmath.phase(center))
        assert group["center_method"] == ("lexical_member_zero_resultant" if zero else "circular_mean")
        angle(group["center_longitude"], expected)
        for name in group["members"]:
            assert name not in assignments
            assignments[name] = group["group_id"]
    assert len({group["group_id"] for group in groups}) == len(groups)
    assert all(entry["collision_group"] == assignments.get(name) for name, entry in points.items())

    placement = truth["label_placement"]
    n = len(points)
    requested = config["min_label_separation_deg"]
    hidden = mode == "hidden"
    effective = 0.0 if hidden else (min(requested, 360 / n) if n else requested)
    expected_algorithm = "hidden" if hidden else ("identity" if n < 2 or requested == 0 else "cyclic_weighted_forward_pack_v1")
    visible = [] if hidden else [entry["label_angle_deg"] for entry in points.values()]
    pair_distances = [_circle_gap(a, b) for a, b in combinations(visible, 2)]
    achieved = min(pair_distances, default=None)
    if achieved is None:
        assert placement["achieved_minimum_separation_deg"] is None
    else:
        measured["label_constraint_deg"] = max(max(0.0, effective - achieved),
                                               abs(placement["achieved_minimum_separation_deg"] - achieved))
    assert placement["mode"] == mode and placement["algorithm"] == expected_algorithm
    assert placement["labels_considered"] == len(visible)
    assert placement["requested_minimum_separation_deg"] == requested
    assert placement["effective_minimum_separation_deg"] == effective
    assert placement["collision_threshold_deg"] == config["collision_orb_deg"]
    assert placement["requested_constraint_satisfied"] is (achieved is None or achieved + 1e-8 >= requested)
    assert placement["point_coordinates_preserved"] is True
    displacement = [abs(entry["label_displacement_deg"]) for entry in points.values()]
    assert placement["labels_displaced"] == sum(d > 1e-8 for d in displacement)
    assert placement["max_absolute_displacement_deg"] == max(displacement, default=0.0)
    assert ("label_separation_reduced" in {warning["code"] for warning in packet["warnings"]}) is (
        not hidden and effective + 1e-8 < requested
    )
    if hidden or expected_algorithm == "identity":
        assert all(entry["label_angle_deg"] == entry["angle_deg"] for entry in points.values())

    aspect_policy = truth["aspects"]
    assert aspect_policy == {
        "include_aspects_requested": config["include_aspects"], "included": config["include_aspects"],
        "tier": config["aspect_tier"], "orb_factor": config["orb_factor"],
        "positions_include_nodes": cfg_nodes, "returned_count": len(packet["aspects"]),
        "optional_sets": config["optional_sets"],
    }
    _assert_aspect_members(packet, sources)
    for aspect in packet["aspects"]:
        lon1, lon2 = (longitudes[aspect[key]] for key in ("body1", "body2"))
        separation = abs(math.degrees(cmath.phase(_phase(lon1) / _phase(lon2))))
        expected_orb = abs(separation - aspect["angle"])
        measured["aspect_orb_deg"] = max(measured["aspect_orb_deg"], abs(expected_orb - aspect["orb"]))
        assert math.isfinite(aspect["allowed_orb"]) and aspect["orb"] <= aspect["allowed_orb"]
        assert aspect["stroke_key"] == f"{aspect['family']}:{aspect['aspect'].lower().replace(' ', '_')}"
        point(aspect["start"], rotation * _phase(-lon1, config["aspect_radius"]))
        point(aspect["end"], rotation * _phase(-lon2, config["aspect_radius"]))
    assert measured["angle_deg"] < _ANGLE_TOL, measured
    assert measured["aspect_orb_deg"] < _ANGLE_TOL, measured
    assert measured["label_constraint_deg"] < _ANGLE_TOL, measured
    assert measured["coordinate"] < _COORD_TOL, measured
    return measured


def _assert_packet(client, request):
    packet = _post(client, _ROUTE, request)
    assert packet == _post(client, _ROUTE, request)
    config = packet["config"]
    chart_request = {**request["chart"], "include_nodes": config["include_nodes"]}
    assert packet["chart"] == _post(client, "/v1/chart", chart_request)
    if "houses" in request:
        house_request = {"dt": request["chart"]["dt"], **request["houses"]}
        assert packet["houses"] == _post(client, "/v1/houses", house_request)
    return packet


@pytest.mark.requires_ephemeris
def test_chart_wheel_live_packet_matrix(moira_engine, monkeypatch, record_property):
    with _client(moira_engine, monkeypatch) as client:
        presets = {item["name"]: item["config"] for item in client.get("/v1/website/chart-wheel/presets").json()}
        assert set(presets) == {"classic", "dark", "dense", "minimal", "print"}
        cases = {
            "classic": ({"dt": _EPOCH}, {}, None),
            "dark": ({"dt": _EPOCH, "include_nodes": False}, {"orientation": "aries_right", "aspect_tier": None}, None),
            "dense": ({"dt": _EPOCH, "include_nodes": False},
                      {"orientation": "ascendant_right", "min_label_separation_deg": 45}, {**_CITY, "system": "E"}),
            "minimal": ({"dt": _EPOCH, "time_unknown": True}, {"include_nodes": False}, None),
            "print": ({"dt": _EPOCH}, {"orientation": "ascendant_left", "aspect_tier": 1, "orb_factor": 0.5,
                                        "point_radius": 0.67, "house_radius": 0.91, "zodiac_radius": 1.12}, _CITY),
            "topocentric": (
                {"dt": _ECLIPSE_DATE, "bodies": ["Moon"], "include_nodes": False, "observer_lat": 40.7128,
                 "observer_lon": -74.006, "observer_elev_m": 10.0},
                {"include_nodes": False, "include_aspects": False, "label_mode": "hidden",
                 "collision_orb_deg": 0.0, "orientation": "aries_right"}, None,
            ),
            "radius-warnings": (
                {"dt": _EPOCH, "bodies": ["Sun"], "include_nodes": False},
                {"include_nodes": False, "zodiac_radius": 0.5, "point_radius": 0.72,
                 "label_radius": 0.65, "aspect_radius": 0.9}, None,
            ),
            "empty": ({"dt": _EPOCH, "bodies": [], "include_nodes": False}, {"include_nodes": False}, None),
        }
        authority = {"classic": ("j2000-geocentric", 1.0, 0.25), "topocentric": ("eclipse-topocentric-moon", 2.0, 2.0)}
        for name, (chart, options, houses) in cases.items():
            request = {"chart": chart, "config": {**presets.get(name, {}), **options}}
            if houses:
                request["houses"] = houses
            packet = _assert_packet(client, request)
            measured = _measure_geometry(packet, request)
            if name == "minimal":
                assert "Moon" not in packet["chart"]["planets"]
            if name == "radius-warnings":
                assert {warning["code"] for warning in packet["warnings"]} == {
                    "aspect_radius_not_inside_points", "point_radius_outside_zodiac", "label_radius_inside_points",
                }
            if name == "empty":
                assert packet["points"] == [] and packet["warnings"] == []
            if name in authority:
                scenario, angular_limit, range_limit = authority[name]
                data = APPARENT_REFERENCE["scenarios"][scenario]["body_samples"]
                assert set(data) == packet["chart"]["planets"].keys()
                measured["authority_direction_arcsec"] = 0.0
                measured["authority_range_km"] = 0.0
                for body, evidence in data.items():
                    reference = evidence["samples"][1]
                    value = packet["chart"]["planets"][body]
                    error = direction_error_arcsec(value["longitude"], value["latitude"],
                                                   reference["longitude_deg"], reference["latitude_deg"])
                    measured["authority_direction_arcsec"] = max(measured["authority_direction_arcsec"], error)
                    radial = abs(value["distance"] - reference["distance_au"] * 149597870.7)
                    measured["authority_range_km"] = max(measured["authority_range_km"], radial)
                assert measured["authority_direction_arcsec"] < angular_limit
                assert measured["authority_range_km"] < range_limit
            record_position_evidence(record_property, _SURFACE, name, measured)


@pytest.mark.requires_ephemeris
def test_chart_wheel_catalog_objects(small_body_reader_pool, monkeypatch, record_property):
    with monkeypatch.context() as constructors:
        constructors.setattr(Moira, "_try_initialize_reader", lambda self: None)
        engine = Moira()
    engine._reader_obj = small_body_reader_pool
    request = {
        "chart": {"dt": "1986-02-09T12:00:00Z", "bodies": ["Sun", "Ceres", "comet:1P/Halley"]},
        "config": {"include_nodes": False, "glyph_set": "text", "label_mode": "compact"},
    }
    try:
        with _client(engine, monkeypatch) as client:
            packet = _assert_packet(client, request)
            assert set(packet["chart"]["planets"]) == set(request["chart"]["bodies"])
            record_position_evidence(record_property, _SURFACE, "catalog-objects", _measure_geometry(packet, request))
    finally:
        engine._reader_obj = None


@pytest.mark.requires_ephemeris
def test_chart_wheel_house_corpus(moira_engine, monkeypatch, record_property):
    assert len(HOUSE_SYSTEM_NAMES) == 27
    chart = {"dt": _EPOCH, "bodies": ["Sun", "Moon"], "include_nodes": False}
    with _client(moira_engine, monkeypatch) as client:
        for system in sorted(HOUSE_SYSTEM_NAMES):
            request = {"chart": chart, "houses": {**_CITY, "system": system},
                       "config": {"orientation": "ascendant_right", "include_nodes": False, "include_aspects": False}}
            packet = _assert_packet(client, request)
            assert packet["houses"]["system"] == packet["houses"]["effective_system"] == system
            assert packet["houses"]["fallback"] is False
            record_position_evidence(record_property, _SURFACE, f"houses/{system}", _measure_geometry(packet, request))
        polar = {"chart": chart, "houses": {"latitude": 70.0, "longitude": 20.0, "system": "K"},
                 "config": {"orientation": "ascendant_left", "include_nodes": False}}
        packet = _assert_packet(client, polar)
        assert packet["houses"]["effective_system"] == "O" and packet["houses"]["fallback"] is True
        assert packet["houses"]["fallback_reason"]
        record_position_evidence(record_property, _SURFACE, "polar-fallback", _measure_geometry(packet, polar))

        figures = _parse_iterations(_SWISS_FIXTURE.read_text(encoding="utf-8", errors="replace"))
        reference = next(row for row in figures if row["hsys"] == "P" and 20 <= row["lat"] <= 60)
        request = {
            "chart": {**chart, "dt": _civil_datetime_for_ut1(reference["jd_ut"])},
            "houses": {"latitude": reference["lat"], "longitude": reference["lon"], "system": "P"},
            "config": {"include_nodes": False, "include_aspects": False},
        }
        packet = _assert_packet(client, request)
        measured = _measure_geometry(packet, request)
        measured["authority_cusp_deg"] = max(
            _circle_gap(a["longitude"], b) for a, b in zip(packet["house_cusps"], reference["cusps"], strict=True)
        )
        assert measured["authority_cusp_deg"] < 0.001
        record_position_evidence(record_property, _SURFACE, "swiss-placidus", measured)


def _synthetic(monkeypatch, points):
    planets = {name: PlanetData(name, longitude, 0, 1, speed, speed < 0)
               for name, longitude, speed in points}
    chart = Chart(2451545.0, planets, {}, 23.4, 64)
    monkeypatch.setattr(chart_wheel, "compute_chart", lambda *args: chart)


def test_chart_wheel_synthetic_layouts(monkeypatch, record_property):
    def witness(client, name, points, **options):
        _synthetic(monkeypatch, points)
        request = {"chart": {"dt": _EPOCH}, "config": {
            "include_nodes": False, "include_aspects": False, "orientation": "aries_right", **options,
        }}
        packet = _post(client, _ROUTE, request)
        assert packet == _post(client, _ROUTE, request)
        measured = _measure_geometry(packet, request)
        record_position_evidence(record_property, _SURFACE, name, measured)
        return packet

    with _client(object(), monkeypatch) as client:
        pair = [("Sun", 1.0, 1.0), ("Mercury", 359.0, 1.1)]
        packet = witness(client, "weighted-wrap", pair, min_label_separation_deg=10)
        by_name = {point["key"]: point for point in packet["points"]}
        assert by_name["Sun"]["label_displacement_deg"] == pytest.approx(-8 * 80 / 180, abs=1e-12)
        assert by_name["Mercury"]["label_displacement_deg"] == pytest.approx(8 * 100 / 180, abs=1e-12)
        reversed_packet = witness(client, "weighted-wrap-reversed", list(reversed(pair)), min_label_separation_deg=10)
        assert {point["key"]: point for point in reversed_packet["points"]} == by_name
        assert reversed_packet["collision_groups"] == packet["collision_groups"]

        pair = [("Sun", 0.0, 1.0), ("Mercury", 0.0, -1.0)]
        packet = witness(client, "coincident-labels", pair, min_label_separation_deg=10)
        by_name = {point["key"]: point for point in packet["points"]}
        assert abs(by_name["Sun"]["label_displacement_deg"]) == pytest.approx(10 * 80 / 180, abs=1e-12)
        assert abs(by_name["Mercury"]["label_displacement_deg"]) == pytest.approx(10 * 100 / 180, abs=1e-12)
        witness(client, "disabled-separation", pair, min_label_separation_deg=0, collision_orb_deg=0)

        chain = [("Sun", 358.0, 1.0), ("Mercury", 0.0, 1.0), ("Moon", 2.0, 1.0)]
        packet = witness(client, "transitive-wrap", chain, collision_orb_deg=2.0)
        assert {frozenset(group["members"]) for group in packet["collision_groups"]} == {
            frozenset({"Sun", "Mercury", "Moon"}),
        }

        ring = [(f"Point{i:02}", i * 30.0 + 0.125, 1.0) for i in range(12)]
        packed = witness(client, "zero-resultant", ring, min_label_separation_deg=45, collision_orb_deg=30)
        assert len(packed["collision_groups"]) == 1
        assert packed["collision_groups"][0]["center_longitude"] == 0.125
        assert packed["computation_truth"]["label_placement"]["effective_minimum_separation_deg"] == 30.0


def test_chart_wheel_cusp_ownership_across_zero(monkeypatch, record_property):
    houses = HouseCusps("E", tuple(float(i * 30) for i in range(12)), 0.0, 270.0, 270.0,
                        effective_system="E", classification=classify_house_system("E"))
    monkeypatch.setattr(chart_wheel, "compute_houses", lambda *args: houses)
    _synthetic(monkeypatch, [("Sun", 0.0, 1.0), ("Moon", 360.0 - 1e-7, 1.0), ("Mars", 1e-7, 1.0)])
    request = {"chart": {"dt": _EPOCH}, "houses": {**_CITY, "system": "E"},
               "config": {"orientation": "ascendant_left", "include_nodes": False, "include_aspects": False}}
    with _client(object(), monkeypatch) as client:
        packet = _post(client, _ROUTE, request)
        assert {item["key"]: item["house"] for item in packet["points"]} == {"Sun": 1, "Moon": 12, "Mars": 1}
        record_position_evidence(record_property, _SURFACE, "cusp-seam", _measure_geometry(packet, request))


@pytest.mark.parametrize("denominator", (13, 32, 36, 40))
def test_chart_wheel_optional_aspect_exact_fractions(monkeypatch, record_property, denominator):
    expected_angle = float(360 * Fraction(1, denominator))
    target = f"H{denominator} 1/{denominator}"
    _synthetic(monkeypatch, [("Sun", 0, 1), ("Moon", expected_angle - 0.02, 1.5)])
    request = {"chart": {"dt": _EPOCH}, "config": {
        "include_nodes": False, "aspect_tier": 0, "optional_sets": [f"H{denominator}"], "orb_factor": 0.5,
    }}
    with _client(object(), monkeypatch) as client:
        packet = _post(client, _ROUTE, request)
        hit = next(aspect for aspect in packet["aspects"] if aspect["aspect"] == target)
        assert hit["angle"] == expected_angle
        assert hit["orb"] == pytest.approx(0.02, abs=1e-12)
        assert hit["allowed_orb"] == 6 / denominator and hit["applying"] is True
        omitted = _post(client, _ROUTE, {**request, "config": {**request["config"], "optional_sets": []}})
        assert not any(aspect["aspect"] == target for aspect in omitted["aspects"])
        record_position_evidence(record_property, _SURFACE, f"optional/H{denominator}", _measure_geometry(packet, request))


@pytest.mark.requires_ephemeris
def test_chart_wheel_request_refusals(moira_engine, monkeypatch, record_property):
    chart = {"dt": _EPOCH, "bodies": ["Sun", "Moon"]}
    with _client(moira_engine, monkeypatch) as client:
        configs = [
            {"orientation": "unknown"}, {"orientation": "ascendant_left"}, {"orientation": "ascendant_right"},
            {"preset": "unknown"}, {"glyph_set": "unknown"}, {"label_mode": "unknown"}, {"aspect_tier": 3},
            {"optional_sets": ["H99"]}, {"orb_factor": 0.0}, {"orb_factor": 1e308},
            *[{field: "Infinity"} for field in ("zodiac_radius", "house_radius", "point_radius", "aspect_radius",
                                                "label_radius", "orb_factor", "min_label_separation_deg",
                                                "collision_orb_deg")],
            {"orb_factor": "NaN"}, {"collision_orb_deg": 30.01}, {"min_label_separation_deg": 45.01},
            {"zodiac_radius": 0.0},
        ]
        requests = [{"chart": chart, "config": config} for config in configs]
        requests.extend([
            {"chart": {**chart, "dt": "2000-01-01T12:00:00"}},
            {"chart": {**chart, "bodies": ["unadmitted"]}},
            {"chart": {**chart, "observer_lat": 20}},
            {"chart": {**chart, "bodies": ["Sun"], "time_unknown": True}, "houses": _CITY},
            {"chart": chart, "houses": {"latitude": 91.0, "longitude": 0.0}},
            {"chart": chart, "houses": {"latitude": 0.0, "longitude": 181.0}},
        ])
        for request in requests:
            response = client.post(_ROUTE, json=request)
            assert response.status_code == 422, (request, response.text)
            assert response.json()["error_code"] == "validation_error"
    record_position_evidence(record_property, _SURFACE, "validation", {"policy_mismatches": 0})

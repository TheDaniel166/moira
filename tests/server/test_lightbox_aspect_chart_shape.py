"""Direct arithmetic and Jones geometry evidence for the two public surfaces."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction
import json
import math
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

from moira.aspects import AspectData, find_whole_sign_aspects
from moira.declination_aspects import DeclinationAspect
from moira.facade import aspect_strength
from moira_server.app import create_app
from moira_server.config import ServerConfig
from moira_server.dependencies import get_engine
from scripts.replay_lightbox_receipts import ASPECT_STRENGTH_CASES, CHART_SHAPE_CASES

pytestmark = pytest.mark.loopback


def _zodiacal_aspect(orb: float, window: float) -> AspectData:
    return AspectData(
        body1="Sun", body2="Moon", aspect="Conjunction", symbol="☌",
        angle=0.0, separation=orb, orb=orb, allowed_orb=window,
        applying=None, stationary=False,
    )


@pytest.mark.parametrize("case", ASPECT_STRENGTH_CASES)
def test_public_aspect_strength_against_exact_arithmetic(case, record_property):
    inputs = {
        "longitude-exact": _zodiacal_aspect(0.0, 8.0),
        "longitude-interior": _zodiacal_aspect(1.125, 3.75),
        "longitude-boundary": _zodiacal_aspect(8.0, 8.0),
        "longitude-near-boundary": _zodiacal_aspect(math.nextafter(8.0, 0.0), 8.0),
        "parallel": DeclinationAspect("Mars", "Venus", "Parallel", 12.0, 12.25, 0.25, 1.0),
        "contra-parallel": DeclinationAspect("Mars", "Venus", "Contra-Parallel", 12.0, -12.75, 0.75, 1.0),
        "whole-sign": find_whole_sign_aspects({"Sun": 1.0, "Moon": 29.0})[0],
    }
    aspect = inputs[case]
    orb, window = Fraction(aspect.orb), Fraction(aspect.allowed_orb)
    exactness = Fraction(1) if case == "whole-sign" else (window - orb) / window
    observed = aspect_strength(aspect)
    residuals = {
        "operand_degrees": max(abs(observed.orb - float(orb)), abs(observed.allowed_orb - float(window))),
        "surplus_degrees": observed.surplus - float(window - orb),
        "exactness_ratio": observed.exactness - float(exactness),
    }
    assert residuals["operand_degrees"] == 0.0
    assert residuals["surplus_degrees"] == 0.0
    assert abs(residuals["exactness_ratio"]) < 1e-15
    assert 0.0 <= observed.exactness <= 1.0
    assert (aspect.orb, aspect.allowed_orb) == (float(orb), float(window))
    record_property("lightbox_aspect_strength", json.dumps({"case": case, "residuals": residuals}))


@pytest.mark.parametrize(("orb", "window"), [(math.nan, 1), (0, math.inf), (-1, 1), (0, 0), (0, -1), (2, 1)])
def test_public_aspect_strength_refuses_invalid_declination_vessels(orb, window):
    with pytest.raises(ValueError):
        aspect_strength(DeclinationAspect("Mars", "Venus", "Parallel", 0.0, 0.0, orb, window))


def test_public_aspect_strength_refuses_a_numeric_whole_sign_window():
    aspect = find_whole_sign_aspects({"Sun": 1.0, "Moon": 29.0})[0]
    with pytest.raises(ValueError, match="whole-sign vessels"):
        aspect_strength(replace(aspect, allowed_orb=1.0))


BODIES = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto")
SHAPES = {
    "bundle-limit": ([0, 10, 20, 30, 40, 50, 60, 70, 90, 120], "Bundle", "bundle_span", 120, [10], None, None),
    "bowl-limit": (list(range(0, 181, 20)), "Bowl", "bowl_span", 180, [10], "Pluto", None),
    "bucket-one-nine": ([0, 15, 30, 45, 60, 75, 90, 105, 120, 240], "Bucket", "bucket_one_nine", 120, [1, 9], "Pluto", "Pluto"),
    "seesaw-wrap": ([-20, -10, 0, 10, 20, 160, 170, 180, 190, 200], "Seesaw", "seesaw_two_groups", 220, [5, 5], None, None),
    "splay": ([0, 10, 20, 120, 130, 140, 240, 250, 260, 5], "Splay", "splay_three_groups", 260, [3, 3, 4], None, None),
    "locomotive": ([0, 25, 50, 75, 100, 125, 150, 175, 200, 230], "Locomotive", "locomotive_trine_gap", 230, [10], "Pluto", None),
    "splash": (list(range(0, 360, 36)), "Splash", "splash_residual", 324, [10], None, None),
    "coincident": ([37] * 10, "Bundle", "bundle_span", 0, [10], None, None),
}
DETECTOR_ORDER = ("bundle_span", "bowl_span", "bucket_one_nine", "seesaw_two_groups", "splay_three_groups", "locomotive_trine_gap", "splash_residual")


def _shape_envelope(positions: dict[str, float], **overrides) -> tuple[int, dict]:
    def chart(_dt, *, bodies=None, **_kwargs):
        selected = positions if bodies is None else {name: positions[name] for name in bodies}
        return SimpleNamespace(longitudes=lambda **_options: selected)

    engine = SimpleNamespace(chart=chart)
    app = create_app(ServerConfig(docs_enabled=False))
    app.dependency_overrides[get_engine] = lambda: engine
    request = {"chart": {"dt": "2000-01-01T12:00:00Z", "latitude": 0, "longitude": 0}}
    request["chart"].update(overrides.pop("chart", {}))
    request.update(overrides)
    response = TestClient(app).post("/v1/chart-shape/classify", json=request)
    return response.status_code, response.json()


@pytest.mark.parametrize("case", CHART_SHAPE_CASES)
def test_chart_shape_http_route_matches_jones_fixture(case, record_property):
    longitudes, shape, detector, arc, sizes, leading, handle = SHAPES[case]
    positions = dict(zip(BODIES, longitudes, strict=True))
    status, payload = _shape_envelope(positions)
    assert status == 200, payload
    assert payload["shape"].casefold() == shape.casefold()
    assert payload["leading_planet"] == leading
    assert payload["handle_planet"] == handle
    assert payload["handle_bodies"] == ([handle] if handle else [])
    assert sorted(map(len, payload["clusters"])) == sizes
    assert sorted(name for cluster in payload["clusters"] for name in cluster) == sorted(BODIES)
    truth = payload["computation_truth"]
    canonical = {name: value % 360 for name, value in positions.items()}
    order = sorted(canonical, key=lambda body: (canonical[body], body))
    assert truth["canonical_body_set"] == sorted(BODIES)
    assert truth["normalized_longitudes"] == canonical
    assert truth["circular_order"] == order
    assert truth["input_frame"] == "true_ecliptic_and_equinox_of_date"
    assert truth["input_source"] == "computed_natal_chart_planets"
    assert truth["selected_detector"] == detector
    assert truth["detector_attempts"] == [
        {"detector": name, "matched": name == detector}
        for name in DETECTOR_ORDER[:DETECTOR_ORDER.index(detector) + 1]
    ]
    unwrapped = [canonical[name] for name in order] + [canonical[order[0]] + 360]
    assert len(truth["gaps"]) == len(BODIES)
    deltas = [payload["occupied_arc"] - arc, payload["largest_gap"] - (360 - arc)]
    deltas.append(sum(gap["gap_deg"] for gap in truth["gaps"]) - 360)
    for index, gap in enumerate(truth["gaps"]):
        pair = {order[index], order[(index + 1) % len(BODIES)]}
        angular_gap = unwrapped[index + 1] - unwrapped[index]
        orb = 17.0 if "Sun" in pair else 12.5 if "Moon" in pair else 10.0
        assert gap["from_body"] == order[index] and gap["to_body"] == order[(index + 1) % len(BODIES)]
        assert gap["group_separating"] == (abs(angular_gap - 60) <= orb or angular_gap > 70)
        deltas.extend([gap["gap_deg"] - angular_gap, gap["boundary_aspect_orb_deg"] - orb])
    reverse_status, reverse_payload = _shape_envelope(positions, chart={"bodies": list(reversed(BODIES))})
    assert reverse_status == 200 and reverse_payload == payload
    residuals = {"angular_degrees": max(map(abs, deltas)), "decision_mismatches": 0}
    assert residuals["angular_degrees"] < 1e-12
    record_property("lightbox_chart_shape", json.dumps({"case": case, "residuals": residuals}))


@pytest.mark.parametrize("override", [
    {"include_nodes": True},
    {"chart": {"bodies": list(BODIES[:-1])}},
    {"chart": {"bodies": [*BODIES[:-1], "Sun"]}},
    {"chart": {"time_unknown": True}},
    {"chart": {"dt": "2000-01-01T12:00:00"}},
])
def test_chart_shape_http_route_refuses_an_ineligible_chart(override):
    status, _ = _shape_envelope(dict.fromkeys(BODIES, 37.0), **override)
    assert status == 422

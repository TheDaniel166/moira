"""Relationship map contracts and independent symbolic horizon checks."""

from __future__ import annotations

import math
from fractions import Fraction
from random import Random
from types import SimpleNamespace

import erfa
import pytest

from moira.astrocartography import acg_lines
from moira.chart import ChartContext
from moira.relationship_astrocartography import (
    CompositeAstrocartographyFrame,
    composite_astrocartography,
    synastry_astrocartography,
)
from moira.synastry import CompositeChart, composite_chart


def _parent(jd, sun, moon, node):
    return SimpleNamespace(
        jd_ut=jd, planets={"Sun": SimpleNamespace(longitude=sun), "Moon": SimpleNamespace(longitude=moon)},
        nodes={"True Node": SimpleNamespace(longitude=node)},
    )


def _chart(jd, bodies):
    return ChartContext(jd, jd + 0.001, 10.0, 20.0, planets=dict.fromkeys(bodies, object()))


def test_composite_parent_swap_and_explicit_frame_rotation_match_erfa(monkeypatch):
    parent_a = _parent(2451545.0, 45.0, 350.0, 100.0)
    parent_b = _parent(2451555.0, 225.0, 10.0, 140.0)
    source = composite_chart(parent_a, parent_b)
    reversed_source = composite_chart(parent_b, parent_a)
    assert source.planets == reversed_source.planets == {"Sun": 135.0, "Moon": 0.0}

    def no_lunar_ephemeris(*args, **kwargs):
        pytest.fail("a symbolic Moon cannot use the finite-distance lunar kernel")

    monkeypatch.setattr("moira.astrocartography._compute_lunar_curve_samples", no_lunar_ephemeris)
    frame = CompositeAstrocartographyFrame(170.0, 23.44)
    rotated_frame = CompositeAstrocartographyFrame(207.0, 23.44)
    baseline = composite_astrocartography(source, frame=frame, lat_step=5.0)
    reversed_map = composite_astrocartography(reversed_source, frame=frame, lat_step=5.0)
    rotated = composite_astrocartography(source, frame=rotated_frame, lat_step=5.0)
    assert baseline.source is rotated.source is source
    assert baseline.frame is frame and rotated.frame is rotated_frame
    assert baseline.frame.policy == "explicit_tropical_zero_latitude"
    assert baseline.lines == reversed_map.lines

    to_equatorial = erfa.rx(-math.radians(frame.obliquity_deg), erfa.ir())
    for first, second in zip(baseline.lines, rotated.lines, strict=True):
        assert (first.planet, first.line_type) == (second.planet, second.line_type)
        target = math.radians(source.planets[first.planet])
        ra, dec = erfa.c2s(to_equatorial @ erfa.s2c(target, 0.0))
        if first.line_type in ("MC", "IC"):
            offset = 0.0 if first.line_type == "MC" else 180.0
            expected = math.degrees(ra) - frame.greenwich_sidereal_deg + offset
            assert math.remainder(first.longitude - expected, 360.0) == pytest.approx(0.0, abs=1e-12)
            assert math.remainder(second.longitude - first.longitude, 360.0) == pytest.approx(-37.0, abs=1e-12)
        else:
            assert first.points
            for (lat, lon), (rotated_lat, rotated_lon) in zip(first.points, second.points, strict=True):
                assert lat == rotated_lat
                assert math.remainder(rotated_lon - lon, 360.0) == pytest.approx(-37.0, abs=1e-12)
                hour_angle = math.radians(frame.greenwich_sidereal_deg + lon) - ra
                azimuth, elevation = erfa.hd2ae(hour_angle, dec, math.radians(lat))
                assert math.degrees(elevation) == pytest.approx(0.0, abs=1e-11)
                assert (math.sin(azimuth) > 0.0) == (first.line_type == "ASC")


def test_composite_requires_explicit_frame_and_supports_selected_nodes():
    source = composite_chart(_parent(2451545.0, 0.0, 0.0, 100.0), _parent(2451546.0, 0.0, 0.0, 140.0))
    with pytest.raises(TypeError, match="frame"):
        composite_astrocartography(source)
    frame = CompositeAstrocartographyFrame(20.0, 0.0)
    result = composite_astrocartography(source, frame=frame, bodies=("True Node",), lat_step=178)
    assert {line.planet for line in result.lines} == {"True Node"}
    assert result.lines[0].longitude == pytest.approx(100.0)


def test_composite_preserves_east_of_greenwich_offsets_for_ic_and_asc():
    source = CompositeChart({"Sun": 180.0, "Moon": 90.0}, {}, (), None, None, 2451545.0)
    east_offset = 1e-15
    result = composite_astrocartography(source, frame=CompositeAstrocartographyFrame(-east_offset, 23.44), lat_step=1.0)
    lines = {(line.planet, line.line_type): line for line in result.lines}
    assert lines["Sun", "IC"].longitude == east_offset
    assert dict(lines["Moon", "ASC"].points)[0.0] == east_offset


def test_composite_preserves_projected_ra_offset_until_the_frame_cancels_the_cardinal():
    longitude = math.nextafter(180.0, math.inf)
    source = CompositeChart({"Sun": longitude}, {}, (), None, None, 2451545.0)
    frame = CompositeAstrocartographyFrame(180.0, 89.0)
    result = composite_astrocartography(source, frame=frame, lat_step=178.0)
    # Rotate only the ecliptic offset in ERFA. The opposite cardinal is then
    # canceled by the frame, leaving this right ascension as the longitude.
    rotated = erfa.rx(-math.radians(frame.obliquity_deg), erfa.ir()) @ erfa.s2c(math.radians(longitude - 180.0), 0.0)
    expected = math.degrees(erfa.c2s(rotated)[0])
    assert expected > 0.0
    assert result.lines[0].longitude == pytest.approx(expected, rel=1e-13, abs=0.0)


@pytest.mark.parametrize("longitude", [90.0, 270.0])
def test_composite_near_polar_ray_keeps_both_equatorial_horizon_crossings(longitude):
    source = CompositeChart({"Sun": longitude}, {}, (), None, None, 2451545.0)
    frame = CompositeAstrocartographyFrame(longitude, math.nextafter(90.0, 0.0))
    result = composite_astrocartography(source, frame=frame, lat_step=1.0)
    lines = {line.line_type: line for line in result.lines}
    assert lines["ASC"].points == [(0.0, 270.0)]
    assert lines["DSC"].points == [(0.0, 90.0)]


@pytest.mark.parametrize("bodies", [None, ("Sun",)])
def test_composite_rejects_names_shared_between_planets_and_nodes(bodies):
    source = CompositeChart({"Sun": 180.0}, {"Sun": 0.0}, (), None, None, 2451545.0)
    with pytest.raises(ValueError, match="ambiguous composite body names: Sun"):
        composite_astrocartography(source, frame=CompositeAstrocartographyFrame(0.0, 23.44), bodies=bodies)


def test_acg_meridians_and_equatorial_horizons_match_exact_modular_arithmetic():
    rng = Random(14729)
    edges = (0.0, 1e-15, -1e-15, 90.0, -90.0, 180.0, -180.0, math.nextafter(360.0, 0.0), 1e300, -1e300)
    samples = [(ra, gast) for ra in edges for gast in edges]
    samples.extend((rng.uniform(-720.0, 720.0), rng.uniform(-720.0, 720.0)) for _ in range(160))
    for ra, gast in samples:
        lines = acg_lines({"Sun": (ra, 0.0)}, gast, lat_step=89.0)
        longitudes = [line.longitude if line.longitude is not None else dict(line.points)[0.0] for line in lines]
        for longitude, offset in zip(longitudes, (0, 180, -90, 90), strict=True):
            expected = float((Fraction(ra) - Fraction(gast) + offset) % 360)
            assert longitude == (0.0 if expected == 360.0 else expected)


@pytest.mark.parametrize(("orientation", "tilt"), [(math.nan, 23.44), (0.0, math.inf), (0.0, 90.0), (True, 23.44)])
def test_composite_frame_rejects_invalid_orientation(orientation, tilt):
    with pytest.raises(ValueError):
        CompositeAstrocartographyFrame(orientation, tilt)


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"layer_ids": ("same", "same")}, "two distinct"),
        ({"bodies_b": ("Mars",)}, "absent from chart"),
        ({"bodies_b": ("Moon", "Moon")}, "distinct within"),
        ({"bodies_b": 12}, "bodies must be a sequence"),
        ({"lat_step": math.ulp(0.0)}, "latitude-sample budget"),
        ({"refraction": 1}, "refraction must be bool"),
    ],
)
def test_synastry_validates_both_layers_before_ephemeris_work(monkeypatch, options, message):
    def no_lookup(*args, **kwargs):
        pytest.fail("the whole overlay must validate before mapping either layer")

    monkeypatch.setattr("moira.relationship_astrocartography.acg_from_chart", no_lookup)
    with pytest.raises(ValueError, match=message):
        synastry_astrocartography(_chart(2451545.0, ("Sun",)), _chart(2451555.0, ("Moon",)), **options)

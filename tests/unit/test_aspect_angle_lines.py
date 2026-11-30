"""Independent and source-arithmetic checks for celestial aspect-to-angle loci."""

import math

import erfa
import numpy as np
import pytest

from moira.aspect_angle_lines import (
    _zodiac_target_longitude,
    aspect_angle_point_at,
    placidian_aspect_to_angle_lines,
    sample_aspect_angle_locus,
    zodiacal_aspect_to_angle_lines,
)


def _select(result, angle, signed_offset):
    return next(locus for locus in result.loci if any(
        reading.angle == angle and reading.signed_offset_deg == signed_offset for reading in locus.readings
    ))


def _ecliptic_angle(angle, latitude, longitude, gast, eps):
    """Recover the angle independently by intersecting two three-dimensional planes."""
    theta, phi, eps = map(math.radians, (gast + longitude, latitude, eps))
    meridian = np.array([math.cos(theta), math.sin(theta), 0.0])
    east = np.array([-math.sin(theta), math.cos(theta), 0.0])
    up = math.cos(phi) * meridian + np.array([0.0, 0.0, math.sin(phi)])
    ecliptic_pole = np.array([0.0, -math.sin(eps), math.cos(eps)])
    meridian_angle = angle in ("MC", "IC")
    normal = east if meridian_angle else up
    discriminator = meridian if meridian_angle else east
    vector = np.cross(ecliptic_pole, normal)
    dot = float(vector @ discriminator)
    assert abs(dot) > 1e-12
    if (dot > 0) != (angle in ("MC", "ASC")):
        vector = -vector
    zodiac_vector = erfa.rx(eps, erfa.ir()) @ vector
    return math.degrees(float(erfa.c2s(zodiac_vector)[0]))


def _rise_set(dec, phi):
    """Locate the two horizon events numerically and check their real orientation."""
    declination, latitude = map(math.radians, (dec, phi))

    def alt(h):
        return float(erfa.hd2ae(math.radians(h), declination, latitude)[1])

    roots = []
    for lo, hi in ((-180.0, 0.0), (0.0, 180.0)):
        assert alt(lo) * alt(hi) < 0.0
        left_below = alt(lo) < 0.0
        for _ in range(55):
            mid = (lo + hi) / 2.0
            if (alt(mid) < 0.0) == left_below:
                lo = mid
            else:
                hi = mid
        roots.append((lo + hi) / 2.0)
    for h, rises in zip(roots, (True, False), strict=True):
        azimuth, height = erfa.hd2ae(math.radians(h), declination, latitude)
        assert abs(height) < 1e-14
        assert bool(math.sin(azimuth) > 0.0) is rises
        assert (alt(h + 0.01) > alt(h - 0.01)) is rises
    return roots


def _mundane_phase(ra, dec, latitude, longitude, gast):
    """Measure elapsed sidereal fraction between independently located events."""
    rise, setting = _rise_set(dec, latitude)
    hour = math.remainder(gast + longitude - ra, 360.0)
    events = (-180.0, rise, 0.0, setting, 180.0)
    phases = (-180.0, -90.0, 0.0, 90.0, 180.0)
    for a, b, q in zip(events[:-1], events[1:], phases[:-1], strict=True):
        if a <= hour <= b:
            return q + 90.0 * ((hour - a) / (b - a))
    raise AssertionError("no hour-angle interval")


def test_lillys_signed_zodiacal_arithmetic():
    # Christian Astrology III, speculum. The example is a semisextile.
    source = 61.0 + 44.0 / 60.0
    assert _zodiac_target_longitude(source, 30) == pytest.approx(91 + 44 / 60, abs=1e-12)
    assert _zodiac_target_longitude(source, -30) == pytest.approx(31 + 44 / 60, abs=1e-12)
    assert _zodiac_target_longitude(350.0, 60) == 50.0


@pytest.mark.parametrize("latitude", [-48.0, -12.0, 0.0, 38.0])
def test_all_zodiacal_aliases_against_independent_plane_intersection(latitude):
    eps, gast = 23.44, 351.0
    lines = zodiacal_aspect_to_angle_lines("Venus", 10.0, gast, obliquity_deg=eps)
    assert len(lines.loci) == 12
    for locus in lines.loci:
        assert len(locus.readings) == 2
        point = aspect_angle_point_at(locus, latitude)
        assert point.status == "regular"
        assert abs(point.residual_deg) < 1e-8
        for reading in locus.readings:
            actual = _ecliptic_angle(reading.angle, latitude, point.longitude_deg, gast, eps)
            assert math.remainder(actual - 10.0 - reading.signed_offset_deg, 360.0) == pytest.approx(0.0, abs=1e-8)
    for sign, expected in ((1, 70.0), (-1, 310.0)):
        line = _select(lines, "MC", sign * 60)
        assert line.target_ecliptic_longitude_deg == expected
        assert aspect_angle_point_at(line, -70.0).longitude_deg == aspect_angle_point_at(line, 80.0).longitude_deg


@pytest.mark.parametrize(("latitude", "dec"), [(-55.0, 30.0), (0.0, 30.0), (45.0, 30.0), (41.0, -20.0), (89.0, 0.0)])
def test_all_placidian_aliases_against_independent_rise_set_clock(latitude, dec):
    ra, gast = 120.0, 100.0
    lines = placidian_aspect_to_angle_lines("Mars", ra, dec, gast)
    anchors = {"MC": 0.0, "DSC": 90.0, "IC": 180.0, "ASC": -90.0}
    assert len(lines.loci) == 12
    for locus in lines.loci:
        assert len(locus.readings) == 2
        point = aspect_angle_point_at(locus, latitude)
        assert point.status == "regular"
        assert abs(point.residual_deg) < 1e-8
        phase = _mundane_phase(ra, dec, latitude, point.longitude_deg, gast)
        for reading in locus.readings:
            assert math.remainder(anchors[reading.angle] - phase - reading.signed_offset_deg, 360.0) == pytest.approx(
                0.0, abs=1e-8,
            )
    if latitude == 45 and dec == 30:
        p = aspect_angle_point_at(_select(lines, "MC", -60), latitude)
        assert p.day_semi_arc_deg == pytest.approx(125.26438968275463, abs=1e-10)
        assert p.night_semi_arc_deg == pytest.approx(54.73561031724537, abs=1e-10)
        assert p.longitude_deg == pytest.approx(103.50959312183642, abs=1e-10)


def test_placidus_canon_28_printed_inputs():
    # Cooper (1814), p. 78. Printed RA and doubled horary times are the operands.
    ra, ramc, third = 271 + 5 / 60, 219 + 33 / 60, 21 + 24 / 60
    day_arc = third * 3
    phi = 45.0
    dec = math.degrees(math.atan(-math.cos(math.radians(day_arc)) / math.tan(math.radians(phi))))
    lines = placidian_aspect_to_angle_lines("Sun", ra, dec, ramc, angles=("ASC",))
    # The alternate printed chain starts two arcminutes earlier. The
    # assertions use the literal RA difference and the printed third.
    for aspect, minutes in ((60, 30 * 60 + 8), (90, 51 * 60 + 32), (120, 72 * 60 + 56)):
        p = aspect_angle_point_at(_select(lines, "ASC", -aspect), phi)
        assert p.longitude_deg == pytest.approx(minutes / 60, abs=1e-10)


def test_placidian_grazing_neighbor_and_polar_diagnostics():
    lines = placidian_aspect_to_angle_lines("Mars", 120.0, 30.0, 100.0)
    branch = _select(lines, "MC", -60)
    for sign, outside in ((-1, "always_below"), (1, "always_above")):
        limit = sign * 60.0
        near = aspect_angle_point_at(branch, math.nextafter(limit, 0.0))
        assert near.day_semi_arc_deg > 0.0 and near.night_semi_arc_deg > 0.0
        assert near.status in ("regular", "indeterminate_geometry")
        exact = aspect_angle_point_at(branch, limit)
        assert exact.status == "horizon_tangent" and exact.longitude_deg is None
        assert aspect_angle_point_at(branch, math.nextafter(limit, sign * 90.0)).status == outside
        assert aspect_angle_point_at(branch, sign * 90.0).status == "geographic_pole"
    polar = placidian_aspect_to_angle_lines("Polar source", 18.0, 90.0, 20.0)
    assert not polar.loci and polar.source_status == "celestial_pole"
    equator = _select(placidian_aspect_to_angle_lines("Equator", 120.0, 0.0, 100.0), "MC", -60)
    assert all(aspect_angle_point_at(equator, phi).longitude_deg == 80.0 for phi in (-89.99, 0.0, 89.99))
    assert aspect_angle_point_at(equator, 90.0).status == "all_day_horizon"


def test_zodiacal_horizon_plane_coincidence_and_exact_grazing():
    eps = 23.5
    critical = 90.0 - eps
    zero = zodiacal_aspect_to_angle_lines("Venus", 300.0, 0.0, obliquity_deg=eps, angles=("ASC",))
    asc_zero = _select(zero, "ASC", 60)
    assert asc_zero.target_ecliptic_longitude_deg == 0.0
    assert asc_zero.latitude_intervals_deg == ((-90.0, critical), (critical, 90.0))
    assert aspect_angle_point_at(asc_zero, critical).status == "coincident_planes"
    for latitude in (critical - 0.001, critical + 0.001):
        p = aspect_angle_point_at(asc_zero, latitude)
        assert p.status == "regular" and p.longitude_deg == -90.0
    # Cardinal targets reach the two coincident sites exactly at grazing.
    tangent = zodiacal_aspect_to_angle_lines("Venus", 150.0, 0.0, obliquity_deg=30.0, angles=("ASC",))
    asc_90 = _select(tangent, "ASC", -60)
    assert {b.status for b in asc_90.boundaries} == {"coincident_planes"}
    assert all(aspect_angle_point_at(asc_90, sign * 60.0).status == "coincident_planes" for sign in (-1, 1))
    ordinary = _select(zero, "ASC", -60)
    ends = [b for b in ordinary.boundaries if b.status == "horizon_tangent"]
    assert len(ends) == 2
    for boundary in ends:
        point = aspect_angle_point_at(ordinary, boundary.latitude_deg)
        assert (point.status == "horizon_tangent") is boundary.latitude_is_exact


def test_sampling_unwraps_date_line_splits_known_gap_and_respects_budget():
    line = _select(placidian_aspect_to_angle_lines("Mars", 170.0, 30.0, 50.0), "MC", -60)
    sample = sample_aspect_angle_locus(line, latitude_step_deg=6.0, longitude_step_deg=5.0)
    # The first representable latitude inside grazing has such a short
    # day arc that rounding its longitude moves phase beyond the covenant.
    assert not sample.complete
    assert all(g.status == "indeterminate_geometry" for g in sample.gaps)
    assert sample.gaps
    vertices, = sample.runs
    assert any(v.longitude_deg > 180 for v in vertices)
    for a, b in zip(vertices, vertices[1:]):
        assert 0.0 < b.latitude_deg - a.latitude_deg <= 6.0 + 1e-12
        assert 0.0 <= b.longitude_deg - a.longitude_deg <= 5.0 + 1e-12
    limited = sample_aspect_angle_locus(line, max_evaluations=3)
    assert limited.evaluations == 3 and not limited.complete
    equatorial = _select(placidian_aspect_to_angle_lines("Mars", 170.0, 0.0, 50.0), "MC", -60)
    assert sample_aspect_angle_locus(equatorial).complete
    zodiac = zodiacal_aspect_to_angle_lines("Venus", 300.0, 0.0, obliquity_deg=23.44, angles=("ASC",))
    branch = _select(zodiac, "ASC", 60)
    critical = 90.0 - 23.44
    result = sample_aspect_angle_locus(branch)
    assert len(result.runs) == 2
    assert all(run[-1].latitude_deg < critical or run[0].latitude_deg > critical for run in result.runs)


def test_aspect_request_is_explicit_and_order_independent():
    first = zodiacal_aspect_to_angle_lines("A", 25.0, 1e300, obliquity_deg=23.44,
                                          aspects=(90, 60), angles=("ASC", "MC"))
    second = zodiacal_aspect_to_angle_lines("A", 25.0, 1e300, obliquity_deg=23.44,
                                           aspects=(60, 90), angles=("MC", "ASC"))
    assert first == second
    assert all(abs(aspect_angle_point_at(locus, 10.0).longitude_deg) <= 180 for locus in first.loci)
    with pytest.raises(ValueError, match="aspects"):
        placidian_aspect_to_angle_lines("A", 1.0, 2.0, 3.0, aspects=(90, 90))
    with pytest.raises(ValueError, match="angles"):
        placidian_aspect_to_angle_lines("A", 1.0, 2.0, 3.0, angles=("VX",))
    with pytest.raises(ValueError, match="obliquity"):
        zodiacal_aspect_to_angle_lines("A", 1.0, 2.0, obliquity_deg=math.nan)


def test_placidian_opposite_latitudes_swap_the_day_and_night_semi_arcs():
    branch = _select(placidian_aspect_to_angle_lines("Venus", 39.0, 23.5, 150.0), "MC", 120)
    south = aspect_angle_point_at(branch, -41.0)
    north = aspect_angle_point_at(branch, 41.0)
    assert south.status == north.status == "regular"
    assert south.day_semi_arc_deg == pytest.approx(north.night_semi_arc_deg, abs=1e-12)
    assert south.night_semi_arc_deg == pytest.approx(north.day_semi_arc_deg, abs=1e-12)

"""Source arithmetic and independently recovered angles for midpoint loci."""
from __future__ import annotations

import math

import erfa
import numpy as np
import pytest

from moira.midpoint_angle_lines import (
    midpoint_angle_point_at,
    sample_midpoint_angle_locus,
    zodiacal_midpoint_to_angle_lines,
)


def _axis(first, second, *, gast=20.0, eps=24.0, angles=("MC", "IC", "ASC", "DSC")):
    return zodiacal_midpoint_to_angle_lines(
        {"A": first, "B": second}, (("A", "B"),), gast, obliquity_deg=eps, angles=angles,
    ).axes[0]


def _local_ecliptic_angle(angle, latitude, longitude, gast, eps):
    # Intersect the planes at the supplied site rather than inverting the
    # production longitude formula. ERFA supplies the frame rotation.
    theta = math.radians(longitude + gast)
    tilt = math.radians(eps)
    radial = np.array((math.cos(theta), math.sin(theta), 0.0))
    east = np.array((-math.sin(theta), math.cos(theta), 0.0))
    ecliptic_pole = np.array((0.0, -math.sin(tilt), math.cos(tilt)))
    if angle in ("MC", "IC"):
        normal, forward = east, radial if angle == "MC" else -radial
    else:
        normal = erfa.s2c(theta, math.radians(latitude))
        forward = east if angle == "ASC" else -east
    line = np.cross(ecliptic_pole, normal)
    if float(line @ forward) < 0:
        line = -line
    rotated = erfa.rx(tilt, erfa.ir()) @ line
    return math.degrees(float(erfa.c2s(rotated)[0]))


@pytest.mark.parametrize(("first", "second", "values", "roles", "status"), [
    (350.0, 10.0, (0.0, 180.0), ("near", "far"), "oriented"),
    (10.0, 190.0, (100.0, 280.0), ("unoriented", "unoriented"), "exact_opposition"),
    (-10.0, 170.0, (80.0, 260.0), ("unoriented", "unoriented"), "exact_opposition"),
    (735.0, -345.0, (15.0, 195.0), ("near", "far"), "oriented"),
])
def test_midpoint_half_sum_and_opposed_rays(first, second, values, roles, status):
    # Witte's half-sum axis gives 2m = a+b modulo a full turn.
    # Select the near endpoint by shorter arc length where it is unique.
    axis = _axis(first, second)
    assert axis.status == status
    assert tuple(p.longitude_deg for p in axis.endpoints) == values
    assert tuple(p.role for p in axis.endpoints) == roles
    for endpoint in axis.endpoints:
        assert math.remainder(2 * endpoint.longitude_deg - first - second, 360.0) == 0.0
    swapped = zodiacal_midpoint_to_angle_lines({"B": second, "A": first}, (("B", "A"),), 20.0,
                                               obliquity_deg=24.0)
    assert swapped.axes == (axis,)


def test_exact_opposition_is_not_inferred_from_a_rounded_difference():
    epsilon = math.ulp(1.0)
    left, right = _axis(-epsilon, 180.0), _axis(epsilon, 180.0)
    assert 180.0 - epsilon == 180.0 + epsilon == 180.0
    assert left.status == right.status == "oriented"
    assert tuple(p.role for p in left.endpoints) == ("far", "near")
    assert tuple(p.role for p in right.endpoints) == ("near", "far")
    assert tuple(p.role for p in _axis(0.0, 180.0).endpoints) == ("unoriented", "unoriented")


def test_signed_midpoint_is_retained_at_greenwich():
    epsilon = math.ulp(1.0)
    for sign in (-1, 1):
        axis = _axis(0.0, sign * epsilon)
        near = next(p for p in axis.endpoints if p.role == "near")
        assert near.signed_longitude_deg == sign * epsilon / 2
        locus = next(locus for locus in axis.loci if locus.geometry.canonical_angle == "MC"
                     and locus.readings[0].endpoint == near)
        assert locus.geometry.target_signed_ecliptic_longitude_deg == near.signed_longitude_deg


def test_axis_geometry_survives_near_far_swap_at_opposition():
    before, exact, after = (_axis(0.0, second) for second in (180.0 - 1e-6, 180.0, 180.0 + 1e-6))
    assert tuple(p.role for p in before.endpoints) == ("near", "far")
    assert tuple(p.role for p in after.endpoints) == ("far", "near")
    for locus, reference, other in zip(before.loci, exact.loci, after.loci, strict=True):
        points = tuple(midpoint_angle_point_at(row, 35.0) for row in (locus, reference, other))
        assert all(p.status == "regular" for p in points)
        for point in (points[0], points[2]):
            difference = math.remainder(point.longitude_deg - points[1].longitude_deg, 360.0)
            assert abs(difference) <= 1e-6


@pytest.mark.parametrize(("first", "second"), [(350.0, 10.0), (10.0, 190.0), (331.5, 46.5)])
@pytest.mark.parametrize("latitude", [-55.0, 0.0, 55.0])
def test_all_regular_readings_recover_independent_local_angle(first, second, latitude):
    axis = _axis(first, second, gast=87.0)
    assert len(axis.loci) == 4
    for locus in axis.loci:
        position = midpoint_angle_point_at(locus, latitude)
        assert position.status == "regular"
        assert abs(position.residual_deg) <= 1e-8
        assert tuple(r.angle for r in locus.readings) in (("MC", "IC"), ("ASC", "DSC"))
        for reading in locus.readings:
            result = _local_ecliptic_angle(reading.angle, latitude, position.longitude_deg, 87.0, 24.0)
            assert math.remainder(result - reading.endpoint.signed_longitude_deg, 360.0) == pytest.approx(
                0.0, abs=1e-8, rel=0.0,
            )


def test_distinct_pairs_retain_their_identity_and_filter_readings():
    longitudes = {"A": 350.0, "B": 10.0, "C": 350.0, "D": 10.0}
    full = zodiacal_midpoint_to_angle_lines(longitudes, (("C", "D"), ("B", "A")), 20.0, obliquity_deg=24.0)
    filtered = zodiacal_midpoint_to_angle_lines(longitudes, (("A", "B"), ("D", "C")), 20.0,
                                                 obliquity_deg=24.0, angles=("DSC",))
    assert tuple(axis.pair for axis in filtered.axes) == (("A", "B"), ("C", "D"))
    assert tuple(locus.geometry for locus in full.axes[0].loci) == tuple(
        locus.geometry for locus in full.axes[1].loci
    )
    for axis in filtered.axes:
        assert len(axis.loci) == 2
        for locus in axis.loci:
            assert locus.pair == axis.pair
            reading, = locus.readings
            assert reading.angle == "DSC"
            point = midpoint_angle_point_at(locus, 20.0)
            assert math.remainder(_local_ecliptic_angle("DSC", 20.0, point.longitude_deg, 20.0, 24.0)
                                  - reading.endpoint.longitude_deg, 360.0) == pytest.approx(0.0, abs=1e-8)


def test_polar_geometry_and_bounded_unwrapped_sampling():
    axis = _axis(0.0, 180.0, gast=180.0, angles=("MC", "ASC"))
    meridian = axis.loci[0]
    horizon = axis.loci[2]
    assert midpoint_angle_point_at(meridian, 90.0).status == "geographic_pole"
    assert midpoint_angle_point_at(horizon, -66.0).status == "coincident_planes"
    assert midpoint_angle_point_at(horizon, 66.0).status == "coincident_planes"
    samples = sample_midpoint_angle_locus(horizon, latitude_step_deg=8.0, longitude_step_deg=6.0)
    assert samples.locus == horizon and samples.runs
    assert any(abs(p.longitude_deg) > 180.0 for run in samples.runs for p in run)
    for run in samples.runs:
        assert all(abs(b.longitude_deg - a.longitude_deg) <= 6.0 + 1e-10 for a, b in zip(run, run[1:]))
    bounded = sample_midpoint_angle_locus(horizon, max_evaluations=2)
    assert bounded.evaluations == 2 and not bounded.complete


@pytest.mark.parametrize(("pairs", "angles", "match"), [
    ((), ("MC",), "at least one"),
    ((("A", "A"),), ("MC",), "members must be distinct"),
    ((("A", "B"), ("B", "A")), ("MC",), "regardless of member order"),
    (("AB",), ("MC",), "two body"),
    ((("A", "missing"),), ("MC",), "finite ecliptic longitude"),
    ((("A", "B"),), ("IC", "IC"), "angles must select distinct"),
])
def test_selections_validate_without_altering_pair_identity(pairs, angles, match):
    with pytest.raises(ValueError, match=match):
        zodiacal_midpoint_to_angle_lines({"A": 9.0, "B": 17.0}, pairs, 0.0, obliquity_deg=24.0, angles=angles)

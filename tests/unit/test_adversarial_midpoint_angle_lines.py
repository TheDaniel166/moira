"""Adversarial spherical and precision checks for zodiacal midpoint axes."""
from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from moira.aspect_angle_lines import AspectAngleEpoch
from moira.midpoint_angle_lines import (
    midpoint_angle_point_at,
    zodiacal_midpoint_to_angle_lines,
    zodiacal_midpoint_to_angle_lines_at,
)


@pytest.mark.parametrize(("sign", "near_longitude"), [(1.0, 90.0), (-1.0, 270.0), (0.0, None)])
def test_epoch_opposition_preserves_side_lost_by_absolute_atan2(monkeypatch, sign, near_longitude):
    # atan2 at x=-1 rounds these two nonzero offsets to +/- pi.
    _fix_epoch(monkeypatch, (1.0, 0.0, 0.0), (-1.0, sign * 1e-16, 0.0))
    result = _epoch_axis()
    assert tuple(endpoint.longitude_deg for endpoint in result.endpoints) == (90.0, 270.0)
    assert len(result.loci) == 4
    if near_longitude is None:
        assert result.status == "exact_opposition"
        assert all(endpoint.role == "unoriented" for endpoint in result.endpoints)
    else:
        assert result.status == "oriented"
        near, = [endpoint for endpoint in result.endpoints if endpoint.role == "near"]
        assert near.longitude_deg == near_longitude
        assert math.copysign(1.0, near.longitude_terms_deg[1]) == -sign


@pytest.mark.parametrize("scale", (1.0, 3.0, 1234567.0))
def test_exact_epoch_opposition_is_invariant_under_range_scaling(monkeypatch, scale):
    # Independently rounding the obliquity rotation of y for each body
    # can turn a mathematically zero projected determinant into nonzero.
    _fix_epoch(monkeypatch, (1.0, 1.0, -2.0), (-scale, -scale, 2.0 * scale))
    one = _epoch_axis()
    assert one.status == "exact_opposition"
    assert tuple(endpoint.role for endpoint in one.endpoints) == ("unoriented", "unoriented")
    _fix_epoch(monkeypatch, (1.0, 1.0, -2.0), (-1.0, -1.0, 2.0))
    assert _epoch_axis() == one


@pytest.mark.parametrize(("step_to", "near_below_180"), [(0.0, True), (-math.inf, False)])
def test_oblique_epoch_determinant_preserves_adjacent_float_sides(monkeypatch, step_to, near_below_180):
    _fix_epoch(monkeypatch, (1.0, 1.0, 0.0), (-1.0, math.nextafter(-1.0, step_to), 0.0))
    result = _epoch_axis()
    assert result.status == "oriented"
    near, = [endpoint for endpoint in result.endpoints if endpoint.role == "near"]
    assert (near.longitude_deg < 180.0) is near_below_180


def _fix_epoch(monkeypatch, a, b):
    import moira.midpoint_angle_lines as lines
    import moira.planets as planets

    positions = {body: SimpleNamespace(x=x, y=y, z=z) for body, (x, y, z) in (("A", a), ("B", b))}
    monkeypatch.setattr(planets, "planet_at", lambda body, *args, **kwargs: positions[body])
    monkeypatch.setattr(lines, "_angle_epoch",
                        lambda *args: (object(), AspectAngleEpoch(0.0, 0.0, "synthetic", None), 0.0, 24.0))


def _epoch_axis():
    first = zodiacal_midpoint_to_angle_lines_at((("A", "B"),), 0.0).axes[0]
    second = zodiacal_midpoint_to_angle_lines_at((("B", "A"),), 0.0).axes[0]
    assert first == second
    return first


@pytest.mark.parametrize("sign", (1.0, -1.0))
@pytest.mark.parametrize(("angle", "gast"), [("MC", 180.0), ("ASC", 90.0)])
def test_antipodal_ray_keeps_sub_ulp_offset_at_geographic_greenwich(sign, angle, gast):
    epsilon = sign * math.ulp(1.0)
    result = zodiacal_midpoint_to_angle_lines({"A": 0.0, "B": epsilon}, (("A", "B"),), gast,
                                              obliquity_deg=24.0, angles=(angle,))
    far = next(locus for locus in result.axes[0].loci if locus.readings[0].endpoint.role == "far")
    endpoint = far.readings[0].endpoint
    assert endpoint.longitude_deg == 180.0 and endpoint.signed_longitude_deg == -180.0
    assert endpoint.longitude_terms_deg == (-180, epsilon / 2.0)
    point = midpoint_angle_point_at(far, 0.0)
    assert point.status == "regular"
    # At latitude zero the rising hour angle is -90°. Both queried map
    # longitudes therefore equal the RA shift from the cardinal axis.
    expected = (epsilon / 2.0) * math.cos(math.radians(24.0))
    assert point.longitude_deg == pytest.approx(expected, abs=1e-30, rel=0.0)


@pytest.mark.parametrize("sign", (1.0, -1.0))
@pytest.mark.parametrize("epsilon", (math.ulp(1.0), math.ulp(0.0)))
def test_solstice_rounding_cannot_invent_a_second_coincident_horizon(sign, epsilon):
    result = zodiacal_midpoint_to_angle_lines({"A": sign * epsilon, "B": 180.0}, (("A", "B"),), 0.0,
                                              obliquity_deg=24.0, angles=("ASC",))
    for locus in result.axes[0].loci:
        target = locus.readings[0].endpoint
        base, offset = target.longitude_terms_deg
        assert abs(base) == 90 and abs(offset) == epsilon / 2.0
        assert target.longitude_offset_sign == sign
        # At the northern ecliptic pole the east vector points to 0°
        # zodiacal longitude. At the southern pole it points to 180°.
        northern_east = target.longitude_offset_sign * (-1 if base == 90 else 1)
        same = math.copysign(66.0, northern_east)
        assert midpoint_angle_point_at(locus, same).status == "coincident_planes"
        assert midpoint_angle_point_at(locus, -same).status == "indeterminate_geometry"
        assert sum(boundary.status == "coincident_planes" for boundary in locus.geometry.boundaries) == 1
    exact = zodiacal_midpoint_to_angle_lines({"A": 0.0, "B": 180.0}, (("A", "B"),), 0.0,
                                             obliquity_deg=24.0, angles=("ASC",)).axes[0]
    assert exact.status == "exact_opposition"
    for locus in exact.loci:
        assert midpoint_angle_point_at(locus, -66.0).status == "coincident_planes"
        assert midpoint_angle_point_at(locus, 66.0).status == "coincident_planes"


@pytest.mark.parametrize("y", (1.0001, 1.384, 1.625))
def test_epoch_mirror_axis_stays_exactly_solstitial(monkeypatch, y):
    # Reflection across the ecliptic y-axis makes the doubled midpoint
    # exactly 180°, independent of the tilt and of the turn toward y.
    _fix_epoch(monkeypatch, (1.0, y, 0.0), (-1.0, y, 0.0))
    axis = _epoch_axis()
    assert axis.status == "oriented"
    assert [(end.longitude_deg, end.role, end.longitude_offset_sign) for end in axis.endpoints] == [
        (90.0, "near", 0), (270.0, "far", 0),
    ]


def test_epoch_opposition_uses_ecliptic_projection_of_different_latitudes(monkeypatch):
    tilt = math.radians(24.0)
    # The second direction has nonzero ecliptic latitude, but the two
    # planar projections are exact antipodes after the same rotation.
    _fix_epoch(monkeypatch, (1.0, 0.0, 0.0), (-7.0, -math.sin(tilt), math.cos(tilt)))
    axis = _epoch_axis()
    assert axis.status == "exact_opposition"
    assert [(end.longitude_deg, end.role) for end in axis.endpoints] == [(90.0, "unoriented"), (270.0, "unoriented")]

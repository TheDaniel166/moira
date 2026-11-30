"""Numerical boundary regressions for the fixed Geodetic angle loci."""
from __future__ import annotations

import math

import pytest

from moira.geodetic import geodetic_geometry
from moira.geodetic_angle_lines import geodetic_angle_point_at, geodetic_midpoint_to_angle_lines
from moira.geodetic_inputs import geodetic_snapshot_from_positions


def _rising(target, obliquity):
    snapshot = geodetic_snapshot_from_positions({"Sun": target, "Moon": target}, source_frame="fixture")
    axis, = geodetic_midpoint_to_angle_lines(
        snapshot, (("Moon", "Sun"),), obliquity=obliquity, angles=("ASC",),
    ).axes
    return next(locus for locus in axis.loci if locus.readings[0].midpoint_endpoint.role == "near")


def test_final_grid_round_trip_rejects_a_false_polar_match():
    # An 84-digit ecliptic-plane calculation gives 1.6157425437e-7°
    # residual at the nearest geographic float, although the legacy
    # forward witness's subtraction reports an error below 1e-7°.
    target, latitude, obliquity = 179.899, -65.999999, 24.0
    closest_float = 89.99999999604073
    witness = geodetic_geometry(closest_float, latitude, obliquity)
    assert witness.asc_deg is not None
    result = geodetic_angle_point_at(_rising(target, obliquity), latitude)
    assert result.status == "forward_branch_mismatch" and result.longitude_deg is None
    assert abs(result.residual_deg) == pytest.approx(1.6157425437e-7, rel=1e-5)


@pytest.mark.parametrize(("target", "expected", "independent_error"), [
    (181.0, 89.9999999567972, 8.657323996976116e-9),
    (224.0, 89.99999760983627, 8.644843304156073e-8),
])
def test_valid_grid_longitude_survives_conditioning_and_rounding(target, expected, independent_error):
    # The first root is lost by applying a celestial-domain residual
    # before mapping to the grid; the second needs an adjacent float.
    result = geodetic_angle_point_at(_rising(target, 22.0), -68.000001)
    assert result.status == "regular" and result.rising_rate > 0.0
    assert result.longitude_deg == expected
    assert abs(result.residual_deg) == pytest.approx(independent_error, abs=3e-14, rel=0.0)


@pytest.mark.parametrize("latitude", [-1e-16, 1e-16, -1e-300, 1e-300])
def test_solstitial_horizon_crosses_greenwich_on_the_correct_side(latitude):
    # At longitude zero, the linear slope in geographic degrees is
    # -sin(obliquity)/cos(obliquity)^2. Higher terms round away here.
    tilt = math.radians(24.0)
    expected = -latitude * math.sin(tilt) / math.cos(tilt)**2
    result = geodetic_angle_point_at(_rising(90.0, 24.0), latitude)
    assert result.status == "regular" and result.longitude_deg != 0.0
    assert result.longitude_deg / expected == pytest.approx(1.0, abs=1e-14, rel=0.0)

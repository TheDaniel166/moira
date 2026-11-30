"""Analytic and independent forward fixtures for angular line queries."""
from __future__ import annotations

import math

import erfa
import pytest

from moira.angular_line_queries import (
    AngularLinePoint,
    FixedDirectionAngularLine,
    local_space_angular_crossings,
    nearest_angular_line_point,
)


def spherical_direct(origin, azimuth, distance):
    """Independent spherical triangle solution, in geographic degrees."""
    phi, lam = map(math.radians, origin)
    bearing, arc = math.radians(azimuth), math.radians(distance)
    latitude = math.asin(math.sin(phi) * math.cos(arc) + math.cos(phi) * math.sin(arc) * math.cos(bearing))
    offset = math.atan2(
        math.sin(bearing) * math.sin(arc) * math.cos(phi),
        math.cos(arc) - math.sin(phi) * math.sin(latitude),
    )
    return math.degrees(latitude), math.remainder(math.degrees(lam + offset), 360.0)


def _forward(line, latitude, longitude):
    hour = math.remainder(line.gast_deg + longitude - line.right_ascension_deg, 360.0)
    az, alt = erfa.hd2ae(math.radians(hour), math.radians(line.declination_deg), math.radians(latitude))
    if line.angle == "MC":
        return hour
    if line.angle == "IC":
        return math.remainder(hour - 180.0, 360.0)
    if line.angle == "ASC":
        assert 0.0 < az < math.pi
    else:
        assert math.pi < az < math.tau
    return math.degrees(alt)


def _distance(site, candidate):
    phi1, phi2 = math.radians(site[0]), math.radians(candidate[0])
    lam = math.radians(math.remainder(site[1] - candidate[1], 360.0))
    haversine = math.sin((phi1 - phi2) / 2.0)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(lam / 2.0)**2
    return math.degrees(2.0 * math.asin(math.sqrt(min(1.0, haversine))))


def test_nearest_mc_closed_form_and_metric():
    line = FixedDirectionAngularLine("Sun", "MC", 17.0, 23.0, 17.0)
    out = nearest_angular_line_point(line, (30.0, 45.0), sphere_radius_km=6371.0)
    assert out.line is line and out.status == "nearest" and not out.limiting_points
    assert out.closest_point == AngularLinePoint(pytest.approx(39.231520483592256, abs=1e-12), 0.0)
    assert out.angular_distance_deg == pytest.approx(37.761243907035045, abs=1e-12)
    assert out.distance_km == pytest.approx(6371.0 * math.radians(37.761243907035045))


@pytest.mark.parametrize(("angle", "longitude"), [("MC", 179.0), ("IC", -1.0)])
def test_wrapped_meridian_halves(angle, longitude):
    line = FixedDirectionAngularLine("Mars", angle, 30.0, -16.0, -149.0)
    result = nearest_angular_line_point(line, (10.0, longitude + 360.0))
    assert result.status == "nearest" and result.angular_distance_deg == 0.0
    assert result.closest_point == AngularLinePoint(pytest.approx(10.0, abs=1e-12), longitude)


def test_open_meridian_and_constant_distance_ties():
    line = FixedDirectionAngularLine("Sun", "MC", 0.0, 0.0, 0.0)
    result = nearest_angular_line_point(line, (0.0, 180.0))
    assert result.status == "limiting_boundary"
    assert result.closest_point is None and result.angular_distance_deg == 90.0
    assert result.limiting_points == (AngularLinePoint(-90.0, None), AngularLinePoint(90.0, None))
    pole = nearest_angular_line_point(line, (90.0, 52.0))
    assert pole.status == "limiting_boundary" and pole.angular_distance_deg == 0.0
    assert pole.limiting_points == (AngularLinePoint(90.0, None),)
    flat = nearest_angular_line_point(line, (0.0, 90.0))
    assert flat.status == "all_points_tied" and flat.angular_distance_deg == 90.0
    assert flat.closest_point is None and not flat.limiting_points


@pytest.mark.parametrize(("angle", "site"), [("ASC", (14.0, -62.0)), ("DSC", (5.0, 120.0))])
def test_nearest_horizon_against_independent_latitude_minimizer(angle, site):
    line = FixedDirectionAngularLine("Venus", angle, 30.0, 25.0, 19.0)
    dec = math.radians(25.0)
    side = -1.0 if angle == "ASC" else 1.0

    def oracle(latitude):
        cosine = -math.tan(math.radians(latitude)) * math.tan(dec)
        hour = side * math.degrees(math.acos(max(-1.0, min(1.0, cosine))))
        return _distance(site, (latitude, math.remainder(11.0 + hour, 360.0)))

    left, right = -65.0, 65.0
    for _ in range(80):
        a, b = (2.0 * left + right) / 3.0, (left + 2.0 * right) / 3.0
        if oracle(a) < oracle(b):
            right = b
        else:
            left = a
    result = nearest_angular_line_point(line, site)
    assert result.status == "nearest"
    point = result.closest_point
    assert point.latitude_deg == pytest.approx((left + right) / 2.0, abs=5e-6, rel=0.0)
    assert result.angular_distance_deg == pytest.approx(oracle((left + right) / 2.0), abs=1e-10, rel=0.0)
    assert abs(_forward(line, point.latitude_deg, point.longitude_deg)) < 1e-11


@pytest.mark.parametrize("declination", [30.0, -30.0, 89.0, -89.0])
def test_horizon_normal_ties_and_grazing_limits(declination):
    line = FixedDirectionAngularLine("Mars", "ASC", 45.0, declination, 0.0)
    for site in ((declination, 45.0), (-declination, -135.0)):
        tied = nearest_angular_line_point(line, site)
        assert tied.status == "all_points_tied" and tied.angular_distance_deg == 90.0
    site = (math.copysign(90.0 - abs(declination), -declination), 45.0)
    limit = nearest_angular_line_point(line, site)
    assert limit.status == "limiting_boundary" and limit.angular_distance_deg == 0.0
    assert limit.limiting_points == (AngularLinePoint(*site),)


def test_near_grazing_query_distinguishes_both_sides():
    line = FixedDirectionAngularLine("Mars", "ASC", 0.0, 30.0, 0.0)
    inner = nearest_angular_line_point(line, (-60.0, -1e-12))
    outer = nearest_angular_line_point(line, (-60.0, 1e-12))
    assert inner.status == "nearest" and inner.closest_point.longitude_deg < 0.0
    assert outer.status == "limiting_boundary" and outer.closest_point is None
    assert outer.limiting_points == (AngularLinePoint(-60.0, 0.0),)


def test_compensated_hour_angle_preserves_foot_near_greenwich():
    ulp = math.ulp(1.0)
    line = FixedDirectionAngularLine("Moon", "ASC", 90.0, 0.0, ulp)
    result = nearest_angular_line_point(line, (3.0, 0.0))
    assert result.status == "nearest"
    assert result.closest_point.longitude_deg == pytest.approx(-ulp, abs=1e-29)
    assert result.angular_distance_deg == pytest.approx(ulp * math.cos(math.radians(3)), abs=1e-29)


@pytest.mark.parametrize(("angle", "longitude", "latitude", "direction", "distance"), [
    ("MC", 45.0, 35.264389682754654, "forward", 54.735610317245346),
    ("IC", -135.0, -35.264389682754654, "reverse", 125.26438968275465),
    ("ASC", -45.0, -35.264389682754654, "reverse", 54.735610317245346),
    ("DSC", 135.0, 35.264389682754654, "forward", 125.26438968275465),
])
def test_closed_form_crossings(angle, longitude, latitude, direction, distance):
    line = FixedDirectionAngularLine("Sun", angle, 45.0, 0.0, 0.0)
    origin = (0.0, 0.0)
    result = local_space_angular_crossings(line, origin, 45.0, path=direction, sphere_radius_km=6371.0)
    assert result.status == "resolved" and not result.boundary_contacts
    contact, = result.crossings
    assert contact.point == AngularLinePoint(pytest.approx(latitude, abs=1e-12), longitude)
    assert contact.path_position == direction
    assert contact.path_distance_deg == pytest.approx(distance, abs=1e-12)
    assert contact.path_distance_km == pytest.approx(6371.0 * math.radians(distance))
    assert abs(contact.angular_residual_deg) < 1e-12 and abs(contact.local_space_residual_deg) < 1e-12
    bearing = 45.0 if direction == "forward" else 225.0
    assert spherical_direct(origin, bearing, distance) == pytest.approx((latitude, longitude), abs=1e-12)
    assert abs(_forward(line, latitude, longitude)) < 1e-10
    other = "reverse" if direction == "forward" else "forward"
    assert not local_space_angular_crossings(line, origin, 45.0, path=other).crossings
    reversed_heading, = local_space_angular_crossings(line, origin, 225.0, path=other).crossings
    assert reversed_heading.point == contact.point
    assert reversed_heading.path_distance_deg == pytest.approx(distance, abs=1e-12)


def test_path_endpoints_are_included_once():
    line = FixedDirectionAngularLine("Sun", "ASC", 0.0, 17.0, 0.0)
    for path in ("forward", "reverse", "both"):
        start, = local_space_angular_crossings(line, (0.0, -90.0), 89.0, path=path).crossings
        far, = local_space_angular_crossings(line, (0.0, 90.0), 89.0, path=path).crossings
        assert start.point == far.point == AngularLinePoint(0.0, -90.0)
        assert (start.path_position, start.path_distance_deg) == ("origin", 0.0)
        assert (far.path_position, far.path_distance_deg) == ("antipode", 180.0)


def test_grazing_and_polar_crossings_are_excluded_boundaries():
    horizon = FixedDirectionAngularLine("Sun", "DSC", 0.0, 30.0, 0.0)
    result = local_space_angular_crossings(horizon, (0.0, 0.0), 0.0, path="forward")
    assert result.status == "resolved" and not result.crossings
    boundary, = result.boundary_contacts
    assert boundary.point == AngularLinePoint(60.0, -180.0)
    assert boundary.path_position == "forward"
    assert boundary.path_distance_deg == pytest.approx(120.0, abs=1e-12)
    assert abs(boundary.angular_residual_deg) < 1e-12
    meridian = FixedDirectionAngularLine("Sun", "MC", 0.0, 30.0, 0.0)
    result = local_space_angular_crossings(meridian, (0.0, 30.0), 0.0)
    assert result.status == "resolved" and not result.crossings
    assert {contact.point for contact in result.boundary_contacts} == {
        AngularLinePoint(-90.0, None), AngularLinePoint(90.0, None),
    }


def test_coincidence_and_overlap_are_explicit():
    line = FixedDirectionAngularLine("Sun", "MC", 0.0, 0.0, 0.0)
    origin = (90.0, 66.0)
    opts = {"path": "forward", "polar_reference_meridian_deg": 0.0}
    east = local_space_angular_crossings(line, origin, 180.0, **opts)
    west = local_space_angular_crossings(line, origin, 0.0, **opts)
    assert east.status == west.status == "coincident"
    assert east.has_overlap is True and west.has_overlap is False
    assert not east.crossings and not east.boundary_contacts
    horizon = FixedDirectionAngularLine("Mars", "DSC", 0.0, -17.0, 0.0)
    result = local_space_angular_crossings(horizon, (0.0, 90.0), -17.0)
    assert result.status == "coincident" and result.has_overlap is True


def test_nearly_coincident_heading_preserves_isolated_crossing():
    line = FixedDirectionAngularLine("Mars", "DSC", 0.0, 30.0, 0.0)
    for azimuth in (math.nextafter(30.0, 0.0), math.nextafter(30.0, 90.0)):
        result = local_space_angular_crossings(line, (0.0, 90.0), azimuth)
        assert result.status == "resolved"
        contact, = result.crossings
        assert contact.point == AngularLinePoint(0.0, 90.0)
        assert contact.path_position == "origin"


def test_nontrivial_cancellation_returns_unresolved_branch():
    line = FixedDirectionAngularLine("Sun", "ASC", 0.0, 45.0, 0.0)
    heading = math.degrees(math.atan(math.sin(math.radians(60.0))))
    result = local_space_angular_crossings(line, (0.0, 60.0), heading)
    assert result.status == "ill_conditioned"
    assert not result.crossings and not result.boundary_contacts


def test_polar_compass_and_celestial_poles():
    line = FixedDirectionAngularLine("Mars", "MC", 0.0, 0.0, 0.0)
    assert local_space_angular_crossings(line, (90.0, 0.0), 45.0).status == "undefined_origin_bearing"
    result = local_space_angular_crossings(line, (90.0, 0.0), 90.0, polar_reference_meridian_deg=0.0)
    assert result.status == "resolved"
    assert [item.path_position for item in result.boundary_contacts] == ["origin", "antipode"]
    for angle in ("MC", "IC", "ASC", "DSC"):
        pole = FixedDirectionAngularLine("Pole", angle, 15.0, 90.0, 0.0)
        assert nearest_angular_line_point(pole, (23.0, 0.0)).status == "undefined_line"
        assert local_space_angular_crossings(pole, (23.0, 0.0), 25.0).status == "undefined_line"


def test_nonfinite_inputs_and_unrepresentable_metric():
    line = FixedDirectionAngularLine("Sun", "MC", 0.0, 0.0, 0.0)
    with pytest.raises(ValueError, match="GAST"):
        FixedDirectionAngularLine("Sun", "MC", 0.0, 0.0, math.inf)
    with pytest.raises(ValueError, match="site latitude"):
        nearest_angular_line_point(line, (91.0, 0.0))
    with pytest.raises(ValueError, match="sphere_radius"):
        nearest_angular_line_point(line, (0.0, 180.0), sphere_radius_km=1.7e308)
    with pytest.raises(ValueError, match="planetary_azimuth"):
        local_space_angular_crossings(line, (10.0, 0.0), math.nan)
    with pytest.raises(ValueError, match="path"):
        local_space_angular_crossings(line, (10.0, 0.0), 0.0, path="around")
    with pytest.raises(ValueError, match="polar_reference"):
        local_space_angular_crossings(line, (10.0, 0.0), 0.0, polar_reference_meridian_deg=2.0)

def test_ulp_path_offset_remains_forward_instead_of_origin_contact():
    line = FixedDirectionAngularLine("Sun", "MC", 90.0, 0.0, 90.0)
    offset = math.ulp(1.0)
    result = local_space_angular_crossings(line, (0.0, -offset), 90.0, path="forward")
    assert result.status == "resolved"
    contact, = result.crossings
    assert contact.point == AngularLinePoint(0.0, 0.0)
    assert contact.path_position == "forward"
    assert contact.path_distance_deg == pytest.approx(offset, abs=1e-29)


def test_coincident_horizon_through_grazing_endpoint():
    line = FixedDirectionAngularLine("Sun", "ASC", 0.0, 45.0, 0.0)
    forward = local_space_angular_crossings(line, (-45.0, 0.0), 90.0, path="forward")
    reverse = local_space_angular_crossings(line, (-45.0, 0.0), 90.0, path="reverse")
    assert forward.status == reverse.status == "coincident"
    assert forward.has_overlap is False and reverse.has_overlap is True


def test_cancellation_cannot_turn_near_origin_root_into_endpoint():
    line = FixedDirectionAngularLine("Sun", "DSC", 0.0, 45.0, 0.0)
    latitude = math.degrees(math.atan(-0.5))
    result = local_space_angular_crossings(line, (latitude, 60.0), 90.0)
    assert result.status == "ill_conditioned"
    assert not result.crossings

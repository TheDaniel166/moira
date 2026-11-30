"""Adversarial regressions for spherical nearest points and crossings."""
from __future__ import annotations

import math

import pytest

from moira.angular_line_queries import (
    AngularLinePoint,
    FixedDirectionAngularLine,
    local_space_angular_crossings,
    nearest_angular_line_point,
)


def test_nearly_coincident_planes_cannot_claim_distant_false_contact():
    # Independent 90-digit Cartesian plane intersection for these exact
    # binary64 inputs: 46.12594416689081 N, 84.78728109720014 E.
    # The original point missed by 3.10 degrees, with both residuals
    # below 3e-15 degrees because the planes were almost parallel.
    line = FixedDirectionAngularLine("Fixture", "ASC", 179.0, -12.013323282435321, 17.0)
    result = local_space_angular_crossings(line, (-76.7973823631745, 6.893826011665396), -114.31287823747732)
    assert result.status == "ill_conditioned"
    assert not result.crossings and not result.boundary_contacts
    assert result.has_overlap is None


@pytest.mark.parametrize(("phi", "azimuth", "latitude", "longitude"), [
    (-76.7963823631745, -114.31087823747732, -57.88033955342564, 52.185671114380604),
    (-76.8073823631745, -114.30887823747732, 28.513299761733073, 78.63850615892456),
])
def test_smaller_plane_separations_can_still_produce_verified_crossings(phi, azimuth, latitude, longitude):
    # The expected roots use Decimal sine/cosine and an independent
    # Earth-fixed cross product of the angular plane and path plane poles.
    line = FixedDirectionAngularLine("Fixture", "ASC", 179.0, -12.013323282435321, 17.0)
    result = local_space_angular_crossings(line, (phi, 6.893826011665396), azimuth)
    assert result.status == "resolved"
    contact, = result.crossings
    assert contact.path_position == "reverse"
    assert contact.point.latitude_deg == pytest.approx(latitude, abs=1e-8, rel=0.0)
    assert contact.point.longitude_deg == pytest.approx(longitude, abs=1e-8, rel=0.0)


@pytest.mark.parametrize(("angle", "dec", "lat", "lon"), [
    ("ASC", -41.668349620156974, -8.8199183366943, 79.95938352692029),
    ("ASC", 65.27064175216918, -27.482411953969475, 103.86161542805199),
    ("ASC", -42.517269963880096, 25.047957827532965, 120.64314972982785),
    ("DSC", -70.13440764549875, 51.40920693281438, -116.92101522758898),
    ("ASC", 30.0, 25.311230053869327, 35.0),
])
def test_ambiguous_endpoint_score_does_not_invent_tie_or_pick_hemisphere(angle, dec, lat, lon):
    line = FixedDirectionAngularLine("Fixture", angle, 0.0, dec, 0.0)
    result = nearest_angular_line_point(line, (lat, lon))
    assert result.status == "ill_conditioned"
    assert result.closest_point is None and not result.limiting_points
    for direction in (-1.0, 1.0):
        resolved = nearest_angular_line_point(line, (lat + direction * 1e-9, lon))
        assert resolved.status == "limiting_boundary"
        endpoint, = resolved.limiting_points
        assert math.copysign(1.0, endpoint.latitude_deg) == direction


def test_exact_opposite_endpoint_tie_is_retained():
    line = FixedDirectionAngularLine("Fixture", "ASC", 10.0, 30.0, 7.0)
    result = nearest_angular_line_point(line, (0.0, 93.0))
    assert result.status == "limiting_boundary"
    assert result.angular_distance_deg == 90.0
    assert result.limiting_points == (AngularLinePoint(-60.0, 3.0), AngularLinePoint(60.0, -177.0))


@pytest.mark.parametrize(("angle", "dec", "latitude", "heading", "reference", "forward_overlap"), [
    ("MC", 20.0, 90.0, 30.0, 30.0, False),
    ("IC", -40.0, 90.0, 50.0, 50.0, True),
    ("MC", 20.0, -90.0, -30.0, 30.0, True),
    ("ASC", 0.0, 90.0, 20.0, 110.0, True),
    ("DSC", 0.0, 90.0, 20.0, 110.0, False),
    ("DSC", 0.0, -90.0, -20.0, 110.0, True),
])
def test_noncardinal_polar_compass_resolves_exact_overlapping_meridians(
    angle, dec, latitude, heading, reference, forward_overlap,
):
    line = FixedDirectionAngularLine("Fixture", angle, 0.0, dec, 0.0)
    for path, overlap in (("forward", forward_overlap), ("reverse", not forward_overlap), ("both", True)):
        result = local_space_angular_crossings(
            line, (latitude, -111.0), heading, path=path, polar_reference_meridian_deg=reference,
        )
        assert result.status == "coincident" and result.has_overlap is overlap


def test_one_ulp_from_polar_compass_coincidence_preserves_separate_planes():
    line = FixedDirectionAngularLine("Fixture", "MC", 0.0, 20.0, 0.0)
    for heading in (math.nextafter(30.0, 0.0), math.nextafter(30.0, 90.0)):
        result = local_space_angular_crossings(
            line, (90.0, 30.0), heading, polar_reference_meridian_deg=30.0,
        )
        assert result.status == "resolved" and not result.crossings
        assert [contact.path_position for contact in result.boundary_contacts] == ["origin", "antipode"]


@pytest.mark.parametrize("site", [(0.0, math.ulp(0.0)), (math.ulp(0.0), 0.0)])
def test_degree_to_radian_underflow_cannot_create_a_false_zero(site):
    line = FixedDirectionAngularLine("Fixture", "MC", 0.0, 0.0, 0.0)
    nearest = nearest_angular_line_point(line, site, sphere_radius_km=6371.0)
    crossing = local_space_angular_crossings(line, site, 90.0)
    assert nearest.status == "ill_conditioned" and nearest.angular_distance_deg is None
    assert crossing.status == "ill_conditioned" and not crossing.crossings

@pytest.mark.parametrize(("angle", "declination", "origin", "heading"), [
    ("ASC", 63.57472481762176, (17.832636833279498, 130.34058456427022), 430.2117770374614),
    ("DSC", 32.74404246042417, (47.433017668187894, 134.43885976671135), 413.093420139905),
])
def test_near_path_endpoints_cannot_be_assigned_to_wrong_semicircle(angle, declination, origin, heading):
    # Independent 90-digit forward results lie on the reverse semicircle,
    # a few trillionths of a degree from the antipode and the origin.
    line = FixedDirectionAngularLine("Fixture", angle, 0.0, declination, 0.0)
    for path in ("forward", "reverse", "both"):
        result = local_space_angular_crossings(line, origin, heading, path=path)
        assert result.status == "ill_conditioned"
        assert not result.crossings and not result.boundary_contacts


@pytest.mark.parametrize(("a", "b"), [(1e-321, 2e-321), (1e-320, 3e-320), (1e-315, 2e-315)])
def test_subnormal_component_ratio_cannot_claim_precise_position(a, b):
    # Here the meridian crossing latitude approaches -atan(a / b),
    # while the horizon foot approaches +atan(a / b). The first row
    # previously displaced the meridian contact by over three degrees.
    meridian = FixedDirectionAngularLine("Fixture", "MC", 0.0, 0.0, 0.0)
    crossing = local_space_angular_crossings(meridian, (0.0, a), b)
    assert crossing.status == "ill_conditioned" and not crossing.crossings

    horizon = FixedDirectionAngularLine("Fixture", "DSC", 0.0, 0.0, 0.0)
    nearest = nearest_angular_line_point(horizon, (a, b))
    assert nearest.status == "ill_conditioned" and nearest.closest_point is None

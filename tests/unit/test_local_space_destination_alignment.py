"""Constructed and frozen GeographicLib tests for spherical Local Space."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from moira.geoutils import EARTH_RADIUS_KM, offset_geographic_km
from moira.local_space import local_space_destination_alignment

_RADIUS_KM = 6371.0
_FIXTURE = json.loads((
    Path(__file__).resolve().parents[1] / "fixtures" / "local_space_destination_geographiclib.json"
).read_text(encoding="utf-8"))


def _circular_error(actual, expected):
    return abs(math.remainder(actual - expected, 360.0))


@pytest.mark.parametrize("case", _FIXTURE["cases"], ids=lambda row: row["id"])
def test_independent_spherical_covenant(case):
    # Offline GeographicLib 2.1 Geodesic.Inverse, flattening 0. Express
    # inverse-bearing agreement in degrees and distances in kilometres.
    # Close to either endpoint use the 80-digit inverse as the bearing
    # comparator, where the binary64 GeographicLib value loses digits.
    expected = case.get("high_precision", case)
    alignment = local_space_destination_alignment(
        tuple(case["origin"]), tuple(case["destination"]), case["planetary_azimuth_deg"],
        sphere_radius_km=_FIXTURE["sphere_radius_km"],
    )
    assert alignment.status == "resolved"
    assert alignment.central_angle_deg == pytest.approx(expected["central_angle_deg"], abs=1e-10, rel=0.0)
    assert _circular_error(alignment.destination_bearing_deg, expected["destination_bearing_deg"]) < 1e-9
    assert _circular_error(alignment.bearing_error_deg, expected["bearing_error_deg"]) < 1e-9
    assert alignment.alignment_error_deg == pytest.approx(expected["alignment_error_deg"], abs=1e-9, rel=0.0)
    assert alignment.cross_track_angle_deg == pytest.approx(expected["cross_track_angle_deg"], abs=1e-9, rel=0.0)
    assert alignment.cross_track_km == pytest.approx(expected["cross_track_km"], abs=1e-8, rel=0.0)
    assert alignment.direction == case["direction"]


@pytest.mark.parametrize(("destination", "heading", "bearing", "error", "direction"), [
    ((30, 0), 0, 0, 0, "toward"),
    ((-30, 0), 0, 180, 180, "away"),
    ((0, 90), 0, 90, 90, "tied"),
    ((0, -90), 0, 270, -90, "tied"),
    ((0, 20), 450, 90, 0, "toward"),
])
def test_cardinals_and_reverse_endpoint_of_signed_bearing_range(destination, heading, bearing, error, direction):
    result = local_space_destination_alignment((0, 0), destination, heading)
    assert result.destination_bearing_deg == pytest.approx(bearing, abs=1e-12)
    assert result.bearing_error_deg == pytest.approx(error, abs=1e-12)
    assert result.direction == direction
    assert result.alignment_error_deg == pytest.approx(min(abs(error), 180.0-abs(error)), abs=1e-12)
    assert result.cross_track_km is None
    assert result.sphere_radius_km is None


@pytest.mark.parametrize(("origin", "destination", "status", "central_angle"), [
    ((40.5, -73.5), (40.5, 286.5), "coincident", 0.0),
    ((40.5, -73.5), (-40.5, 106.5), "antipodal", 180.0),
    ((0, 180), (0, -180), "coincident", 0.0),
    ((0, 180), (0, 0), "antipodal", 180.0),
])
def test_endpoints_have_zero_cross_track_and_no_unique_bearing(origin, destination, status, central_angle):
    result = local_space_destination_alignment(origin, destination, 30.0, sphere_radius_km=_RADIUS_KM)
    assert result.status == status
    assert result.central_angle_deg == central_angle
    assert result.cross_track_angle_deg == result.cross_track_km == result.bearing_projection_norm == 0.0
    assert result.destination_bearing_deg is None
    assert result.bearing_error_deg is None
    assert result.alignment_error_deg is None
    assert result.direction is None


def test_antimeridian_is_eastbound_and_longitudes_wrap():
    base = local_space_destination_alignment((0, 179), (0, -179), 90)
    assert base == local_space_destination_alignment((0, -181), (0, 181), -270)
    assert base.central_angle_deg == pytest.approx(2.0, abs=1e-12)
    assert base.destination_bearing_deg == pytest.approx(90.0, abs=1e-12)
    assert base.alignment_error_deg == pytest.approx(0.0, abs=1e-12)


@pytest.mark.parametrize(("toward", "bearing"), [(math.inf, 270.0), (-math.inf, 90.0)])
def test_one_ulp_from_the_antipodal_meridian_keeps_a_bearing(toward, bearing):
    lon = math.nextafter(-1.0, toward)
    result = local_space_destination_alignment((0, 179), (0, lon), 0)
    assert result.status == "resolved"
    assert result.bearing_projection_norm > 0.0
    assert result.destination_bearing_deg == bearing


def test_near_antipode_discloses_small_projection_and_remains_directional():
    north = local_space_destination_alignment((0, 0), (1e-8, 179.99999999), 0)
    south = local_space_destination_alignment((0, 0), (-1e-8, 179.99999999), 0)
    assert north.status == south.status == "resolved"
    assert 0.0 < north.bearing_projection_norm < 3e-10
    assert north.direction == "toward" and south.direction == "away"
    assert south.destination_bearing_deg - north.destination_bearing_deg == pytest.approx(90.0, abs=1e-4)


def test_polar_origins_use_an_explicit_reference_meridian():
    origin = (90, 140)
    place = (22, 15)
    undefined = local_space_destination_alignment(origin, place, 180, sphere_radius_km=_RADIUS_KM)
    assert undefined.status == "undefined_origin_bearing"
    assert undefined.central_angle_deg == pytest.approx(68.0)
    assert undefined.destination_bearing_deg is None
    assert undefined.cross_track_km is None
    north = local_space_destination_alignment(origin, place, 180, polar_reference_meridian_deg=15)
    south = local_space_destination_alignment((-90, -140), place, 0, polar_reference_meridian_deg=15)
    assert north.destination_bearing_deg == pytest.approx(180.0, abs=1e-12)
    assert south.destination_bearing_deg == pytest.approx(0.0, abs=1e-12)
    assert north.direction == south.direction == "toward"
    assert north.alignment_error_deg == pytest.approx(0.0, abs=1e-12)
    assert south.alignment_error_deg == pytest.approx(0.0, abs=1e-12)


def test_polar_destination_longitude_does_not_affect_the_result():
    a = local_space_destination_alignment((52, 0), (90, -10), 0)
    b = local_space_destination_alignment((52, 0), (90, 145), 0)
    assert a == b
    assert a.destination_bearing_deg == 0.0


def test_opposite_poles_quietly_keep_undefined_geometry_explicit():
    polar = local_space_destination_alignment((90, 17), (-90, -179), 9, sphere_radius_km=_RADIUS_KM)
    defined = local_space_destination_alignment(
        (90, 17), (-90, -179), 9, sphere_radius_km=_RADIUS_KM, polar_reference_meridian_deg=0,
    )
    assert polar.status == defined.status == "antipodal"
    assert polar.cross_track_km is None
    assert defined.cross_track_km == 0.0
    assert polar.destination_bearing_deg is defined.destination_bearing_deg is None


def test_reverse_heading_swaps_side_and_sign_preserving_distances():
    origin, destination = (40.9, -73.9), (34.1, -118.2)
    first = local_space_destination_alignment(origin, destination, 225, sphere_radius_km=_RADIUS_KM)
    reverse = local_space_destination_alignment(origin, destination, 405, sphere_radius_km=_RADIUS_KM)
    assert first.direction == "toward" and reverse.direction == "away"
    assert first.alignment_error_deg == pytest.approx(reverse.alignment_error_deg, abs=1e-12)
    assert first.cross_track_km == pytest.approx(-reverse.cross_track_km, abs=1e-10)


@pytest.mark.parametrize(("distance_km", "expected_cross_track_km"), [
    (100.0, 6.975362341821),
    (1000.0, 69.471773419984),
    (math.pi * _RADIUS_KM - 1.0, 0.069756473459),
])
def test_equal_bearing_error_has_range_dependent_cross_track(distance_km, expected_cross_track_km):
    bearing = math.radians(4.0)
    origin = (40.9312, -73.8988)
    distance_on_helper_sphere = distance_km * EARTH_RADIUS_KM / _RADIUS_KM
    place = offset_geographic_km(
        *origin, distance_on_helper_sphere * math.cos(bearing), distance_on_helper_sphere * math.sin(bearing),
    )
    result = local_space_destination_alignment(origin, place, 0, sphere_radius_km=_RADIUS_KM)
    assert result.bearing_error_deg == pytest.approx(4.0, abs=1e-9)
    assert result.cross_track_km == pytest.approx(expected_cross_track_km, abs=1e-8)


def test_a_nonzero_input_whose_projection_rounds_to_zero_is_unresolved():
    result = local_space_destination_alignment((0, 0), (math.nextafter(0.0, 1.0), 0), 0)
    assert result.status == "unresolved_bearing"
    assert result.bearing_projection_norm == 0.0
    assert result.destination_bearing_deg is None
    assert result.cross_track_angle_deg is None


def test_radius_only_scales_the_metric_cross_track_result():
    inputs = (20, 30), (24, 49), 15
    a = local_space_destination_alignment(*inputs, sphere_radius_km=6000)
    b = local_space_destination_alignment(*inputs, sphere_radius_km=12000)
    assert a.destination_bearing_deg == b.destination_bearing_deg
    assert a.alignment_error_deg == b.alignment_error_deg
    assert a.cross_track_angle_deg == b.cross_track_angle_deg
    assert b.cross_track_km == 2.0 * a.cross_track_km


@pytest.mark.parametrize(("origin", "destination", "bearing", "options", "message"), [
    ((91, 0), (1, 1), 0, {}, "origin latitude"),
    ((0, math.inf), (1, 1), 0, {}, "origin longitude"),
    ((0, 0), (math.nan, 1), 0, {}, "destination latitude"),
    ((0, 0), (1, math.nan), 0, {}, "destination longitude"),
    ((0, 0), (1, 1), math.inf, {}, "planetary_azimuth_deg"),
    ((0, 0), (1, 1), 0, {"sphere_radius_km": 0}, "sphere_radius_km"),
    ((0, 0), (1, 1), 0, {"sphere_radius_km": -1}, "sphere_radius_km"),
    ((0, 0), (1, 1), 0, {"sphere_radius_km": math.inf}, "sphere_radius_km"),
    ((0, 0), (1, 1), 0, {"polar_reference_meridian_deg": 15}, "polar_reference_meridian_deg"),
    ((90, 0), (1, 1), 0, {"polar_reference_meridian_deg": math.inf}, "polar_reference_meridian_deg"),
])
def test_invalid_inputs(origin, destination, bearing, options, message):
    with pytest.raises(ValueError, match=message):
        local_space_destination_alignment(origin, destination, bearing, **options)

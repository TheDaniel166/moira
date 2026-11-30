"""Primary-source anchors and independent forward checks for Geodetic lines."""
from __future__ import annotations

import math
from dataclasses import replace

import erfa
import pytest

from moira.geodetic import geodetic_asc, geodetic_mc
from moira.geodetic_angle_lines import (
    geodetic_angle_point_at,
    geodetic_aspect_to_angle_lines,
    geodetic_midpoint_to_angle_lines,
)
from moira.geodetic_inputs import GeodeticBodyFailure, geodetic_snapshot_from_positions


def _snapshot(longitudes, **options):
    return geodetic_snapshot_from_positions(longitudes, source_frame="apparent_tropical_ecliptic", **options)


def _aspect(loci, angle, offset):
    return next(row for row in loci if any(
        reading.angle == angle and reading.signed_aspect_deg == offset for reading in row.readings
    ))


def _midpoint(loci, angle, role):
    return next(row for row in loci if any(
        reading.angle == angle and reading.midpoint_endpoint.role == role for reading in row.readings
    ))


def _delta(first, second):
    return math.remainder(first - second, 360.0)


def _forward(angle, latitude, longitude, eps):
    if angle in ("MC", "IC"):
        return (longitude + (180.0 if angle == "IC" else 0.0)) % 360.0

    # Independently intersect the horizon and ecliptic planes at the
    # candidate site. ERFA handles the longitude-to-ARMC rotation.
    tilt = math.radians(eps)
    rotation = erfa.rx(-tilt, erfa.ir())
    theta, _ = erfa.c2s(rotation @ erfa.s2c(math.radians(longitude), 0.0))
    normal = erfa.s2c(theta, math.radians(latitude))
    pole = rotation @ erfa.s2c(0.0, math.pi / 2.0)
    cross = (
        normal[1] * pole[2] - normal[2] * pole[1],
        normal[2] * pole[0] - normal[0] * pole[2],
        normal[0] * pole[1] - normal[1] * pole[0],
    )
    east_projection = -math.sin(theta) * cross[0] + math.cos(theta) * cross[1]
    if (east_projection > 0.0) != (angle == "ASC"):
        cross = tuple(-component for component in cross)
    forward, _ = erfa.c2s(erfa.rx(tilt, erfa.ir()) @ cross)
    return math.degrees(forward) % 360.0


def test_sepharial_equatorial_greenwich_gives_first_degree_of_cancer():
    # The Theory of Geodetic Equivalents opens with Aries 0 on the MC at
    # Greenwich and Cancer 0 on the ASC at the equator under that MC.
    raw = _snapshot({"Sun": 80.0, "Moon": 100.0})
    axis, = geodetic_midpoint_to_angle_lines(raw, (("Sun", "Moon"),), obliquity=23.44).axes
    near = _midpoint(axis.loci, "ASC", "near")
    point = geodetic_angle_point_at(near, 0.0)
    assert point.status == "regular"
    assert point.longitude_deg == pytest.approx(0.0, abs=1e-12)
    assert near.readings[0].tropical_target_deg == 90.0
    assert geodetic_mc(point.longitude_deg) == pytest.approx(0.0, abs=1e-12)
    assert geodetic_asc(point.longitude_deg, 0.0, 23.44) == pytest.approx(90.0)


def test_published_lisbon_mc_convention_and_wrapped_signed_aspects():
    # Sepharial's worked geographical MC for Lisbon is Pisces 20°50'.
    # Use a synthetic square to recover that degree as 9°10' west.
    lisbon = 350.0 + 50.0 / 60.0
    result = geodetic_aspect_to_angle_lines(_snapshot({"Target": lisbon - 90.0}), obliquity=23.44)
    square = _aspect(result.loci, "MC", 90)
    assert geodetic_angle_point_at(square, 38.7).longitude_deg == pytest.approx(-9.0 - 10.0 / 60.0, abs=1e-12)

    result = geodetic_aspect_to_angle_lines(_snapshot({"Target": 359.0}), obliquity=23.44)
    sextile = _aspect(result.loci, "MC", 60)
    assert sextile is _aspect(result.loci, "IC", -120)
    assert [(a.angle, a.tropical_target_deg) for a in sextile.readings] == [("MC", 59.0), ("IC", 239.0)]
    assert sextile.latitude_intervals_deg == ((-90.0, 90.0),)
    for latitude in (-90.0, 0.0, 90.0):
        point = geodetic_angle_point_at(sextile, latitude)
        assert point.status == "regular" and point.longitude_deg == 59.0
        assert point.residual_deg == 0.0 and point.rising_rate is None


@pytest.mark.parametrize("latitude", [-64.0, -25.0, 0.0, 25.0, 64.0])
def test_independent_forward_aspects_and_both_unoriented_midpoint_rays(latitude):
    eps = 24.0
    snapshot = _snapshot({"A": 10.0, "B": 190.0})
    aspect_loci = geodetic_aspect_to_angle_lines(snapshot, obliquity=eps).loci
    axis, = geodetic_midpoint_to_angle_lines(snapshot, (("B", "A"),), obliquity=eps).axes
    assert axis.pair == ("A", "B") and axis.status == "exact_opposition"
    assert [(p.longitude_deg, p.role) for p in axis.endpoints] == [(100.0, "unoriented"), (280.0, "unoriented")]
    assert len(axis.loci) == 4
    for locus in (*aspect_loci, *axis.loci):
        point = geodetic_angle_point_at(locus, latitude)
        assert point.status == "regular" and abs(point.residual_deg) <= 1e-7
        if locus.ray.canonical_angle == "ASC":
            assert point.rising_rate > 0.0
        for reading in locus.readings:
            actual = _forward(reading.angle, latitude, point.longitude_deg, eps)
            assert abs(_delta(actual, reading.tropical_target_deg)) < 1e-9
            if reading.angle in ("ASC", "DSC"):
                engine = geodetic_asc(point.longitude_deg, latitude, eps)
                if reading.angle == "DSC":
                    engine += 180.0
                assert abs(_delta(engine, reading.tropical_target_deg)) < 1e-7


def test_selected_zodiac_changes_only_labels_for_both_families():
    tropical = _snapshot({"One": 359.0, "Two": 1.0})
    sidereal = _snapshot({"One": 359.0, "Two": 1.0}, zodiac="sidereal", ayanamsa_deg=24.0)
    for build in (lambda s: geodetic_aspect_to_angle_lines(s, obliquity=23.44).loci,
                  lambda s: geodetic_midpoint_to_angle_lines(s, (("One", "Two"),), obliquity=23.44).axes[0].loci):
        for left, right in zip(build(tropical), build(sidereal), strict=True):
            assert left.ray == right.ray and left.body_ids == right.body_ids
            assert geodetic_angle_point_at(left, 42.0) == geodetic_angle_point_at(right, 42.0)
            for a, b in zip(left.readings, right.readings, strict=True):
                assert a.tropical_target_deg == b.tropical_target_deg
                assert abs(_delta(a.selected_target_deg - 24.0, b.selected_target_deg)) < 1e-12


def test_horizon_plane_coincidence_polar_refusal_and_circumpolar_branch():
    zero, = geodetic_midpoint_to_angle_lines(_snapshot({"A": 350.0, "B": 10.0}), (("A", "B"),),
                                           obliquity=24.0, angles=("ASC", "DSC")).axes
    rising = _midpoint(zero.loci, "ASC", "near")
    assert len(rising.latitude_intervals_deg) == 2
    assert rising.latitude_intervals_deg[0][1] == rising.latitude_intervals_deg[1][0] == 66.0
    assert geodetic_angle_point_at(rising, 66.0).status == "coincident_planes"
    assert geodetic_angle_point_at(rising, 65.0).longitude_deg == -90.0
    assert geodetic_angle_point_at(rising, 90.0).status == "polar_refusal"
    assert geodetic_angle_point_at(rising, 90.0 - 1e-6).longitude_deg is None

    solstice, = geodetic_midpoint_to_angle_lines(_snapshot({"A": 80.0, "B": 100.0}), (("A", "B"),),
                                               obliquity=24.0, angles=("ASC",)).axes
    rising = _midpoint(solstice.loci, "ASC", "near")
    assert geodetic_angle_point_at(rising, 80.0).status == "always_above"
    assert geodetic_angle_point_at(rising, -80.0).status == "always_below"


def test_explicit_pair_failures_and_unrequested_angles():
    snapshot = replace(_snapshot({"A": 350.0, "B": 10.0}),
                       failures=(GeodeticBodyFailure("C", "C", "ValueError", "fixture missing"),))
    result = geodetic_midpoint_to_angle_lines(snapshot, (("C", "A"), ("B", "A")), obliquity=24.0, angles=("IC",))
    good, missing = result.axes
    assert result.snapshot is snapshot and not result.snapshot.complete
    assert good.pair == ("A", "B") and good.status == "oriented" and len(good.loci) == 2
    assert all(tuple(reading.angle for reading in locus.readings) == ("IC",) for locus in good.loci)
    assert missing.pair == ("A", "C") and missing.status == "unavailable" and not missing.loci
    with pytest.raises(ValueError, match="absent from snapshot"):
        geodetic_midpoint_to_angle_lines(snapshot, (("A", "wrong"),), obliquity=24.0)
    with pytest.raises(ValueError, match="obliquity"):
        geodetic_aspect_to_angle_lines(snapshot, obliquity=21.0)

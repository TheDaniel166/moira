"""DE441 source fixtures with independent ERFA frame and horizontal checks."""

import math

import erfa
import pytest

from moira._ephemeris_time import _ut1_to_ephemeris_tt
from moira.astrocartography import subplanetary_points, zenith_nadir_points
from moira.geodetic_curves import geodetic_birth_time_loci, geodetic_birth_time_membership
from moira.julian import julian_day
from moira.locational_forecasting import relocated_angle_arrivals
from moira.planets import planet_at


def _moon_in_anchor(jd_ut1, anchor_tt, reader):
    jd_tt = _ut1_to_ephemeris_tt(jd_ut1, reader)
    p = planet_at("Moon", jd_ut1, reader=reader, jd_tt=jd_tt, frame="cartesian")
    return erfa.pnm06a(2451545.0, anchor_tt - 2451545.0) @ (
        erfa.pnm06a(2451545.0, jd_tt - 2451545.0).T @ (p.x, p.y, p.z)
    )


def test_solar_zenith_and_radial_wgs84_at_solstice(moira_engine):
    reader = moira_engine._reader
    jd = julian_day(2026, 6, 21, 12)
    tt = _ut1_to_ephemeris_tt(jd, reader)
    p = planet_at("Sun", jd, reader=reader, jd_tt=tt, frame="cartesian")
    ra, dec = map(math.degrees, erfa.c2s((p.x, p.y, p.z)))
    gast = math.degrees(erfa.gst06a(jd, 0.0, tt, 0.0))
    direction = {"Sun": (ra, dec)}
    actual, _ = zenith_nadir_points(direction, gast)
    legacy, _ = subplanetary_points(direction, gast)
    assert actual.latitude == pytest.approx(23.437851161, abs=1e-8)
    assert legacy.latitude == pytest.approx(23.578618981, abs=1e-8)
    assert math.degrees(erfa.hd2ae(0.0, math.radians(dec), math.radians(actual.latitude))[1]) == 90
    assert math.degrees(erfa.hd2ae(0.0, math.radians(dec), math.radians(legacy.latitude))[1]) == pytest.approx(
        89.85923218, abs=1e-8,
    )


@pytest.mark.parametrize("angle", ["MC", "IC", "ASC", "DSC"])
def test_de441_moon_arrives_at_independently_placed_frozen_angle(moira_engine, angle):
    reader = moira_engine._reader
    expected = julian_day(2026, 6, 21, 12)
    anchor, lat = expected - 30.0, 35.0
    anchor_tt = _ut1_to_ephemeris_tt(anchor, reader)
    ra, dec = erfa.c2s(_moon_in_anchor(expected, anchor_tt, reader))
    gast = erfa.gst06a(anchor, 0.0, anchor_tt, 0.0)
    horizon_hour_angle = math.acos(-math.tan(math.radians(lat)) * math.tan(dec))
    hour_angle = {"MC": 0.0, "IC": math.pi, "ASC": -horizon_hour_angle, "DSC": horizon_hour_angle}[angle]
    site_lon = math.degrees(ra + hour_angle - gast)
    result = relocated_angle_arrivals("Moon", anchor, lat, site_lon, expected - .2, expected + .2,
                                      angles=(angle,), reader=reader)
    assert result.complete
    assert result.evidence.spk_source_sha256
    event, = result.arrivals
    assert event.angle == angle
    assert abs((event.jd_ut1 - expected) * 86400.0) < 0.05
    assert event.lower_jd_ut1 < expected < event.upper_jd_ut1
    assert abs(event.residual_deg) < 1e-7
    vector = _moon_in_anchor(event.jd_ut1, anchor_tt, reader)
    found_ra, found_dec = erfa.c2s(vector)
    found_h = gast + math.radians(site_lon) - found_ra
    if angle in ("MC", "IC"):
        assert math.degrees(math.remainder(found_h - hour_angle, math.tau)) == pytest.approx(0.0, abs=3e-6)
    else:
        azimuth, altitude = erfa.hd2ae(found_h, found_dec, math.radians(lat))
        assert math.degrees(altitude) == pytest.approx(0.0, abs=3e-6)
        assert (math.sin(azimuth) > 0.0) == (angle == "ASC")


def test_de441_moon_zodiacal_projection_changes_frozen_arrival_time(moira_engine):
    reader = moira_engine._reader
    j = julian_day(2026, 6, 21, 12)
    anchor = j - 30
    site = (35.0, 114.67737561177745)
    results = [relocated_angle_arrivals("Moon", anchor, *site, j - .25, j + .25,
                                       projection=projection, reader=reader)
               for projection in ("in_mundo", "in_zodiaco")]
    assert all(result.complete for result in results)
    (bodily,), (zodiacal,) = [result.arrivals for result in results]
    assert bodily.angle == zodiacal.angle == "MC"
    assert (bodily.jd_ut1 - zodiacal.jd_ut1) * 24 == pytest.approx(1.61244, abs=1e-5)
    axes = results[1].axes
    direction = _moon_in_anchor(zodiacal.jd_ut1, axes.jd_tt, reader)
    epsilon = erfa.obl06(axes.jd_tt, 0.0) + erfa.nut06a(axes.jd_tt, 0.0)[1]
    ecliptic = erfa.rx(epsilon, erfa.ir()) @ direction
    ecliptic[2] = 0.0
    projected = erfa.rx(-epsilon, erfa.ir()) @ ecliptic
    ra, _ = erfa.c2s(projected)
    assert math.degrees(ra) == pytest.approx(axes.local_sidereal_deg, abs=3e-6)

    clipped = relocated_angle_arrivals("Moon", anchor, *site, anchor - .2, anchor + .2, reader=reader)
    assert clipped.searched_jd_ut1 == (anchor, anchor + .2)
    assert not clipped.complete


def test_de441_mercury_interior_station_changes_possible_geodetic_meridian(moira_engine):
    reader = moira_engine._reader
    start = julian_day(2026, 11, 13)
    result = geodetic_birth_time_loci("Mercury", start, start + 1.0, obliquity=23.44, reader=reader)
    assert result.complete
    assert result.evidence.spk_source_sha256
    assert any(c.rate_bounds_deg_per_day[0] < 0 < c.rate_bounds_deg_per_day[1] for c in result.cells)

    def longitude(jd):
        return planet_at("Mercury", jd, reader=reader).longitude

    assert longitude(start) == pytest.approx(215.07477581, abs=1e-8)
    assert longitude(start + 1.0) == pytest.approx(215.04404296, abs=1e-8)
    assert longitude(start + .66) < 215.034
    assert min(c.outer_arc_deg[0] for c in result.cells) <= 215.03348995
    assert geodetic_birth_time_membership(result, 35.0, -144.966, "MC").status == "possible"
    assert geodetic_birth_time_membership(result, 35.0, -144.969, "MC").status == "outside"


def test_arrival_accepts_first_ut1_clock_instant_and_clips_internal_padding(moira_engine):
    first = julian_day(1900, 1, 1)
    result = relocated_angle_arrivals("Sun", first, 30.0, 0.0, first, first + .01,
                                      angles=("MC",), reader=moira_engine._reader)
    assert result.searched_jd_ut1 == result.requested_jd_ut1
    # The serving clock has negative Delta T at this UTC-era boundary.
    # A short admitted UT1 interval still maps before the TT frame domain.
    tt_deficit_seconds = (first - _ut1_to_ephemeris_tt(first, moira_engine._reader)) * 86400.0
    assert 1.0 < tt_deficit_seconds < 3.0
    assert not result.complete
    assert result.meridian_gaps[0].lower_jd_ut1 == first
    assert all(row.reason in {"tt_frame_outside_1900_2100", "tt_frame_boundary_requires_subdivision"}
               for row in result.meridian_gaps)
    last_gap = max(row.upper_jd_ut1 for row in result.meridian_gaps)
    assert (last_gap - first) * 86400.0 == pytest.approx(tt_deficit_seconds, abs=.25)


def test_arrival_search_keeps_the_anchor_as_a_closed_singleton(moira_engine):
    anchor = julian_day(2026, 6, 21, 12)
    reader = moira_engine._reader
    tt = _ut1_to_ephemeris_tt(anchor, reader)
    moon = planet_at("Moon", anchor, reader=reader, jd_tt=tt, frame="cartesian")
    ra, _ = erfa.c2s((moon.x, moon.y, moon.z))
    longitude = math.degrees(ra - erfa.gst06a(anchor, 0.0, tt, 0.0))
    result = relocated_angle_arrivals("Moon", anchor, 30.0, longitude, anchor - .02, anchor,
                                      angles=("MC",), reader=reader)
    assert result.searched_jd_ut1 == (anchor, anchor)
    assert result.evidence.spk_source_sha256
    assert all(event.jd_ut1 == anchor for event in result.arrivals)
    assert not result.complete


def test_zodiacal_horizon_coincidence_does_not_invent_ascent_or_descent(moira_engine):
    from moira.julian import apparent_sidereal_time
    from moira.obliquity import nutation, true_obliquity

    anchor = julian_day(2026, 6, 21, 12)
    reader = moira_engine._reader
    tt = _ut1_to_ephemeris_tt(anchor, reader)
    eps = true_obliquity(tt)
    gast = apparent_sidereal_time(anchor, nutation(tt)[0], eps, tt)
    # With LST 270°, the geodetic up direction and true ecliptic pole coincide.
    result = relocated_angle_arrivals("Moon", anchor, 90.0 - eps, 270.0 - gast, anchor + .2, anchor + .4,
                                      projection="in_zodiaco", angles=("ASC", "DSC"), reader=reader)
    assert not result.arrivals and not result.complete
    gap, = result.horizon_gaps
    assert (gap.lower_jd_ut1, gap.upper_jd_ut1) == result.requested_jd_ut1
    assert gap.reason == "angle_plane_coincides_with_projection"

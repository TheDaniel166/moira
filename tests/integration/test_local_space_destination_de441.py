"""ERFA and DE441 fixture for handing off a published Local Space bearing.

The birth instant is 1941-06-05 13:30 UT at Yonkers (40.9312 N, 73.8988 W,
zero elevation). Apparent topocentric coordinates are true equator and
equinox of date, with the same UT1/TT-derived local apparent sidereal time.
The geographic results use the independently checked sphere of radius
6371 km. The test composes the two existing entry points explicitly.
"""
from datetime import datetime, timezone
import math

import erfa
import pytest

from moira.julian import jd_from_datetime, local_sidereal_time, utc_to_tt, utc_to_ut1
from moira.local_space import local_space_destination_alignment, local_space_positions
from moira.obliquity import nutation, true_obliquity
from moira.planets import sky_position_at


def test_jim_lewis_yonkers_to_los_angeles_handoff(moira_engine):
    origin = 40.9312, -73.8988
    destination = 34.0522, -118.2437
    expected = {
        "Moon": ("away", 86.87680780711035, -3936.5011719792124),
        "Sun": ("away", 3.817937454982561, 246.18105259079923),
        "Mars": ("toward", 50.80149956228007, 2970.966009519442),
    }
    utc = jd_from_datetime(datetime(1941, 6, 5, 13, 30, tzinfo=timezone.utc))
    ut1, tt = utc_to_ut1(utc), utc_to_tt(utc)
    lst = local_sidereal_time(ut1, origin[1], nutation(tt)[0], true_obliquity(tt), tt)
    directions = {}
    for body in expected:
        sky = sky_position_at(body, ut1, *origin, reader=moira_engine._reader, refraction=False)
        directions[body] = sky.right_ascension, sky.declination

    positions = local_space_positions(directions, origin[0], lst)
    assert {row.body for row in positions} == expected.keys()
    for row in positions:
        ra, dec = directions[row.body]
        az, alt = erfa.hd2ae(math.radians(lst-ra), math.radians(dec), math.radians(origin[0]))
        assert math.remainder(row.azimuth - math.degrees(az), 360) == pytest.approx(0.0, abs=1e-10, rel=0.0)
        assert row.altitude == pytest.approx(math.degrees(alt), abs=1e-10, rel=0.0)
        result = local_space_destination_alignment(origin, destination, row.azimuth, sphere_radius_km=6371)
        direction, angular_error, cross_track = expected[row.body]
        assert result.destination_bearing_deg == pytest.approx(273.4437197000575, abs=1e-9, rel=0.0)
        assert result.direction == direction
        assert result.alignment_error_deg == pytest.approx(angular_error, abs=1e-8, rel=0.0)
        assert result.cross_track_km == pytest.approx(cross_track, abs=1e-6, rel=0.0)

"""DE441 directions and independent forward ERFA roots for angular queries."""
from __future__ import annotations

import math

import erfa
import pytest

from moira._ephemeris_time import _ut1_to_ephemeris_tt
from moira.angular_line_queries import (
    FixedDirectionAngularLine,
    local_space_angular_crossings,
    nearest_angular_line_point,
)
from moira.julian import julian_day
from moira.planets import planet_at


@pytest.mark.parametrize(("body", "angle"), [("Sun", "MC"), ("Sun", "IC"), ("Moon", "ASC"), ("Moon", "DSC")])
def test_de441_angular_point_and_local_space_root(moira_engine, body, angle):
    reader = moira_engine._reader
    ut1 = julian_day(2026, 6, 21, 12)
    tt = _ut1_to_ephemeris_tt(ut1, reader)
    position = planet_at(body, ut1, reader=reader, jd_tt=tt, frame="cartesian")
    ra, dec = erfa.c2s((position.x, position.y, position.z))
    gast = erfa.gst06a(2451545.0, ut1 - 2451545.0, 2451545.0, tt - 2451545.0)
    line = FixedDirectionAngularLine(body, angle, *map(math.degrees, (ra, dec, gast)))
    origin = (23.0, 177.0)
    heading = 61.0
    phi, longitude, azimuth = map(math.radians, (*origin, heading))

    def forward(arc):
        # Spherical triangle direct navigation. Forward ERFA altitude
        # and azimuth identify the crossing without using the plane solve.
        lat = math.asin(math.sin(phi) * math.cos(arc) + math.cos(phi) * math.sin(arc) * math.cos(azimuth))
        lon = longitude + math.atan2(
            math.sin(azimuth) * math.sin(arc) * math.cos(phi),
            math.cos(arc) - math.sin(phi) * math.sin(lat),
        )
        hour = math.remainder(gast + lon - ra, math.tau)
        body_azimuth, altitude = erfa.hd2ae(hour, dec, lat)
        if angle in ("MC", "IC"):
            return (lat, lon), math.sin(hour), math.cos(hour) > 0.0
        return (lat, lon), altitude, 0.0 < body_azimuth < math.pi

    expected = []
    for step in range(360):
        left, right = math.radians(step), math.radians(step + 1)
        f_left, f_right = forward(left)[1], forward(right)[1]
        if f_left * f_right >= 0.0:
            continue
        for _ in range(45):
            mid = (left + right) / 2.0
            if f_left * forward(mid)[1] > 0.0:
                left = mid
            else:
                right = mid
        arc = (left + right) / 2.0
        (lat, lon), _, positive = forward(arc)
        if positive == (angle in ("MC", "ASC")):
            expected.append((math.degrees(lat), math.degrees(math.remainder(lon, math.tau)), math.degrees(arc)))

    (latitude, longitude, arc), = expected
    result = local_space_angular_crossings(line, origin, heading)
    assert result.status == "resolved" and not result.boundary_contacts
    contact, = result.crossings
    assert contact.point.latitude_deg == pytest.approx(latitude, abs=1e-10, rel=0.0)
    assert math.remainder(contact.point.longitude_deg - longitude, 360.0) == pytest.approx(0, abs=1e-10)
    path = "forward" if arc < 180.0 else "reverse"
    assert contact.path_position == path
    assert contact.path_distance_deg == pytest.approx(min(arc, 360.0 - arc), abs=1e-10, rel=0.0)

    nearest = nearest_angular_line_point(line, (latitude, longitude))
    assert nearest.status == "nearest"
    assert nearest.angular_distance_deg == pytest.approx(0.0, abs=1e-10)

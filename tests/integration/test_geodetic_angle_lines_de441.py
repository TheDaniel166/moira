"""Fixed-epoch DE441 snapshot validation against ERFA forward geometry."""
from __future__ import annotations

import math

import erfa
import pytest

from moira.geodetic_angle_lines import (
    geodetic_angle_point_at,
    geodetic_aspect_to_angle_lines,
    geodetic_midpoint_to_angle_lines,
)
from moira._ephemeris_time import _ut1_to_ephemeris_tt
from moira.geodetic_curves import (
    geodetic_aspect_birth_time_loci,
    geodetic_aspect_birth_time_membership,
    geodetic_midpoint_birth_time_loci,
    geodetic_midpoint_birth_time_membership,
)
from moira.geodetic_inputs import geodetic_snapshot_at
from moira.julian import julian_day
from moira.obliquity import true_obliquity
from moira.planets import planet_at


def _erfa_tropical_longitudes(ut1, reader):
    tt = _ut1_to_ephemeris_tt(ut1, reader)
    eps = erfa.obl06(tt, 0.0) + erfa.nut06a(tt, 0.0)[1]
    rotate = erfa.rx(eps, erfa.ir())
    values = []
    for body in ("Moon", "Sun"):
        vector = planet_at(body, ut1, reader=reader, jd_tt=tt, frame="cartesian")
        longitude, _ = erfa.c2s(rotate @ (vector.x, vector.y, vector.z))
        values.append(longitude)
    return values


def _covered_at(rays, ut1, target_deg):
    for ray in rays:
        if ray.lower_jd_ut1 <= ut1 <= ray.upper_jd_ut1:
            low, high = ray.outer_arc_deg
            center = (low + high) / 2
            lifted = center + math.remainder(target_deg - center, 360.0)
            if low <= lifted <= high:
                return True
    return False


def _independent_geodetic_asc_site(target, latitude, obliquity):
    eps = math.radians(obliquity)
    vector = erfa.rx(-eps, erfa.ir()) @ erfa.s2c(target, 0.0)
    ra, dec = erfa.c2s(vector)
    rising_hour = -math.acos(-math.tan(math.radians(latitude)) * math.tan(dec))
    armc = ra + rising_hour
    return math.degrees(math.atan2(math.sin(armc), math.cos(armc) * math.cos(eps)))


def test_de441_geodetic_birth_time_arcs_cross_a_real_lunar_opposition(moira_engine):
    reader = moira_engine._reader
    start = julian_day(2026, 6, 29, 22)
    end = start + 4 / 24
    obliquity, latitude = 23.44, 32.0
    aspects = geodetic_aspect_birth_time_loci("Moon", start, end, obliquity=obliquity,
                                             aspects=(60, 90), reader=reader)
    midpoints = geodetic_midpoint_birth_time_loci(("Sun", "Moon"), start, end,
                                                 obliquity=obliquity, reader=reader)
    assert aspects.complete and midpoints.complete
    assert aspects.source.evidence.spk_source_sha256 == midpoints.evidence.spk_source_sha256
    assert midpoints.evidence.spk_source_sha256
    assert any(cell.first_ray_role == "indeterminate" for cell in midpoints.cells)

    phases = []
    for i in range(9):
        ut1 = start + (end - start) * i / 8
        moon, sun = _erfa_tropical_longitudes(ut1, reader)
        phases.append(math.sin(moon - sun))
        left, right = erfa.s2c(moon, 0.0), erfa.s2c(sun, 0.0)
        near, _ = erfa.c2s(left + right)
        for branch in aspects.branches:
            expected = math.degrees(moon) + branch.signed_aspect_deg
            assert _covered_at(branch.cells, ut1, expected)
        rays = [ray for cell in midpoints.cells for ray in cell.rays]
        assert all(_covered_at(rays, ut1, math.degrees(near) + offset) for offset in (0.0, 180.0))
        if i in (1, 7):
            for endpoint, angle in (("near", near), ("far", near + math.pi)):
                longitude = _independent_geodetic_asc_site(angle, latitude, obliquity)
                result = geodetic_midpoint_birth_time_membership(midpoints, latitude, longitude, "ASC", endpoint=endpoint)
                assert result.status == "possible"
            longitude = _independent_geodetic_asc_site(moon + math.pi / 3, latitude, obliquity)
            assert geodetic_aspect_birth_time_membership(aspects, latitude, longitude, "ASC", signed_aspect_deg=60).status == "possible"
    assert phases[0] * phases[-1] < 0.0


def test_de441_snapshot_geodetic_aspects_and_midpoint_horizons(moira_engine):
    reader = moira_engine._reader
    ut1 = julian_day(2026, 6, 21, 12)
    snapshot = geodetic_snapshot_at(ut1, ("Sun", "Moon"), reader=reader)
    assert snapshot.complete and snapshot.source_kind == "engine"
    assert snapshot.jd_ut1 == 2461213.0 and snapshot.jd_tt > snapshot.jd_ut1
    tilt = true_obliquity(snapshot.jd_tt)
    eps = erfa.obl06(snapshot.jd_tt, 0.0) + erfa.nut06a(snapshot.jd_tt, 0.0)[1]
    to_ecliptic, to_equatorial = erfa.rx(eps, erfa.ir()), erfa.rx(-eps, erfa.ir())
    directions = {}
    for name in ("Sun", "Moon"):
        raw = planet_at(name, ut1, reader=reader, jd_tt=snapshot.jd_tt, frame="cartesian")
        longitude, _ = erfa.c2s(to_ecliptic @ (raw.x, raw.y, raw.z))
        directions[name] = longitude

    aspects = geodetic_aspect_to_angle_lines(snapshot, obliquity=tilt)
    moon_sextile = next(row for row in aspects.loci if row.body_ids == ("Moon",) and any(
        reading.angle == "MC" and reading.signed_aspect_deg == 60 for reading in row.readings
    ))
    expected = math.degrees(directions["Moon"]) + 60.0
    point = geodetic_angle_point_at(moon_sextile, 44.0)
    assert math.remainder(point.longitude_deg - expected, 360.0) == pytest.approx(0.0, abs=3e-6)

    midpoints = geodetic_midpoint_to_angle_lines(snapshot, (("Sun", "Moon"),), obliquity=tilt)
    assert midpoints.snapshot is aspects.snapshot is snapshot
    a, b = (erfa.s2c(directions[name], 0.0) for name in ("Sun", "Moon"))
    midpoint, _ = erfa.c2s(a + b)
    for locus in midpoints.axes[0].loci:
        latitude = -44.0
        point = geodetic_angle_point_at(locus, latitude)
        assert point.status == "regular"
        local_meridian, _ = erfa.c2s(to_equatorial @ erfa.s2c(math.radians(point.longitude_deg), 0.0))
        for reading in locus.readings:
            endpoint = midpoint + (math.pi if reading.midpoint_endpoint.role == "far" else 0.0)
            if reading.angle in ("MC", "IC"):
                geo = math.radians(point.longitude_deg) + (math.pi if reading.angle == "IC" else 0.0)
                assert abs(math.degrees(math.remainder(geo - endpoint, math.tau))) < 3e-6
            else:
                ra, dec = erfa.c2s(to_equatorial @ erfa.s2c(endpoint, 0.0))
                az, alt = erfa.hd2ae(local_meridian - ra, dec, math.radians(latitude))
                assert abs(math.degrees(alt)) < 3e-6
                assert (0.0 < az < math.pi) == (reading.angle == "ASC")

"""End-to-end DE441 midpoint axes with independent ERFA forward checks."""
from __future__ import annotations

import math
from collections import Counter
from types import SimpleNamespace

import erfa
import pytest

import moira.planets as planets
from moira._ephemeris_time import _ut1_to_ephemeris_tt
from moira.julian import julian_day
from moira.midpoint_angle_lines import midpoint_angle_point_at, zodiacal_midpoint_to_angle_lines_at
from moira.obliquity import true_obliquity


def test_de441_midpoint_snapshot_and_forward_geometry(moira_engine, monkeypatch):
    reader = moira_engine._reader
    ut1 = julian_day(2026, 6, 21, 12)
    captured = {}
    calls = Counter()
    planet_at = planets.planet_at

    def record(body, jd_ut1, *, reader, jd_tt, frame):
        calls[body] += 1
        assert jd_ut1 == ut1 and reader is moira_engine._reader and frame == "cartesian"
        position = planet_at(body, jd_ut1, reader=reader, jd_tt=jd_tt, frame=frame)
        captured[body] = (jd_tt, (position.x, position.y, position.z))
        return position

    monkeypatch.setattr(planets, "planet_at", record)
    result = zodiacal_midpoint_to_angle_lines_at((("Sun", "Moon"), ("Venus", "Moon")), ut1, reader=reader)
    assert calls == {"Sun": 1, "Moon": 1, "Venus": 1}
    assert result.epoch.jd_ut1 == 2461213.0
    assert (result.epoch.ephemeris, result.epoch.lunar_ephemeris) == ("DE441", "LE441")
    assert not result.unavailable_bodies
    tt = result.epoch.jd_tt
    assert all(jd_tt == tt for jd_tt, _ in captured.values())
    eps = erfa.obl06(tt, 0.0) + erfa.nut06a(tt, 0.0)[1]
    gast = erfa.gst06a(ut1, 0.0, tt, 0.0)
    to_ecliptic = erfa.rx(eps, erfa.ir())
    to_equatorial = erfa.rx(-eps, erfa.ir())
    for axis in result.axes:
        components = []
        for body in axis.pair:
            longitude, _ = erfa.c2s(to_ecliptic @ captured[body][1])
            components.append(erfa.s2c(longitude, 0.0))
        expected, _ = erfa.c2s(components[0] + components[1])
        assert axis.status == "oriented"
        for locus in axis.loci:
            latitude = 42.0
            point = midpoint_angle_point_at(locus, latitude)
            assert point.status == "regular"
            for reading in locus.readings:
                endpoint = expected + (math.pi if reading.endpoint.role == "far" else 0.0)
                ray = to_equatorial @ erfa.s2c(endpoint, 0.0)
                ra, dec = erfa.c2s(ray)
                hour = math.remainder(gast + math.radians(point.longitude_deg) - ra, math.tau)
                if reading.angle in ("MC", "IC"):
                    anchor = 0.0 if reading.angle == "MC" else math.pi
                    assert abs(math.degrees(math.remainder(hour - anchor, math.tau))) < 3e-6
                else:
                    azimuth, altitude = erfa.hd2ae(hour, dec, math.radians(latitude))
                    assert abs(math.degrees(altitude)) < 3e-6
                    assert (0.0 < azimuth < math.pi) == (reading.angle == "ASC")


@pytest.mark.parametrize(("horizontal", "reason"), [(0.0, "ecliptic_pole"), (1e-15, "indeterminate_geometry")])
def test_undefined_source_longitude_marks_only_affected_axis(moira_engine, monkeypatch, horizontal, reason):
    reader = moira_engine._reader
    ut1 = julian_day(2026, 6, 21, 12)
    tt = _ut1_to_ephemeris_tt(ut1, reader)
    eps = math.radians(true_obliquity(tt))

    def fixed_ray(body, jd_ut1, **options):
        assert (jd_ut1, options["jd_tt"], options["frame"], options["reader"]) == (ut1, tt, "cartesian", reader)
        if body == "Moon":
            return SimpleNamespace(x=horizontal, y=-math.sin(eps), z=math.cos(eps))
        return SimpleNamespace(x=1.0, y=1.0 if body == "Sun" else 0.0, z=0.0)

    monkeypatch.setattr(planets, "planet_at", fixed_ray)
    result = zodiacal_midpoint_to_angle_lines_at((("Sun", "Moon"), ("Venus", "Sun")), ut1, reader=reader)
    unavailable, regular = result.axes
    assert unavailable.pair == ("Moon", "Sun")
    assert unavailable.status == "unavailable" and unavailable.endpoints == unavailable.loci == ()
    assert regular.pair == ("Sun", "Venus") and regular.status == "oriented"
    assert len(regular.loci) == 4
    assert result.unavailable_bodies == (("Moon", reason),)

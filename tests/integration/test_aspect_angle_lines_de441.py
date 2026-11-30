"""End-to-end DE441 fixtures for both celestial aspect-to-angle geometries."""

import math

import erfa
import pytest

from moira.aspect_angle_lines import aspect_angle_point_at, aspect_to_angle_lines_at
from moira.julian import julian_day
from moira.planets import planet_at


def _selected(result, angle, offset):
    return next(locus for locus in result.loci if any(
        (reading.angle, reading.signed_offset_deg) == (angle, offset) for reading in locus.readings
    ))


@pytest.mark.parametrize(
    ("geometry", "offset", "reference_longitude"),
    [
        ("zodiacal", -60, 153.42059721013067),
        ("zodiacal", 60, -85.0567056509457),
        ("placidian_mundane", -60, -97.99613357294112),
        ("placidian_mundane", 60, 175.6221253653747),
    ],
)
def test_de441_pluto_mc_sextile_discriminates_the_two_models(moira_engine, geometry, offset, reference_longitude):
    # Fixed DE441 body direction for 2026-06-21 12:00 UT1. The independent
    # reference used ERFA apparent sidereal time and obliquity. In mundo
    # numerically bracketed the zero of ERFA altitude at 45° N and placed
    # the body two-thirds through the upper quadrant.
    jd = julian_day(2026, 6, 21, 12)
    result = aspect_to_angle_lines_at("Pluto", jd, geometry=geometry, reader=moira_engine._reader,
                                      aspects=(60,), angles=("MC",))
    assert result.epoch.jd_ut1 == 2461213.0
    assert result.epoch.jd_tt > result.epoch.jd_ut1
    assert (result.epoch.ephemeris, result.epoch.lunar_ephemeris) == ("DE441", "LE441")
    p = aspect_angle_point_at(_selected(result, "MC", offset), 45.0)
    assert p.status == "regular"
    assert p.longitude_deg == pytest.approx(reference_longitude, abs=3e-6)


@pytest.mark.parametrize(("angle", "latitude", "offset"), [("ASC", 35.0, 60), ("DSC", -37.0, -120)])
def test_de441_zodiacal_moon_uses_the_horizon_of_the_ecliptic_ray(moira_engine, angle, latitude, offset):
    jd = julian_day(2026, 6, 21, 12)
    reader = moira_engine._reader
    result = aspect_to_angle_lines_at("Moon", jd, geometry="zodiacal", reader=reader)
    p = aspect_angle_point_at(_selected(result, angle, offset), latitude)
    assert p.status == "regular"
    tt = result.epoch.jd_tt
    direction = planet_at("Moon", jd, reader=reader, frame="cartesian", jd_tt=tt)
    eps = erfa.obl06(tt, 0.0) + erfa.nut06a(tt, 0.0)[1]
    gast = erfa.gst06a(jd, 0.0, tt, 0.0)
    ecliptic = erfa.rx(eps, erfa.ir()) @ (direction.x, direction.y, direction.z)
    lon, beta = erfa.c2s(ecliptic)
    assert abs(math.degrees(beta)) > 0.1
    ray = erfa.rx(-eps, erfa.ir()) @ erfa.s2c(lon + math.radians(offset), 0.0)
    target_ra, target_dec = erfa.c2s(ray)
    azimuth, altitude = erfa.hd2ae(gast + math.radians(p.longitude_deg) - target_ra, target_dec,
                                   math.radians(latitude))
    assert math.degrees(altitude) == pytest.approx(0.0, abs=3e-6)
    assert (math.sin(azimuth) > 0.0) == (angle == "ASC")


def test_de441_mundane_moon_square_to_asc_is_the_actual_upper_meridian(moira_engine):
    jd = julian_day(2026, 6, 21, 12)
    reader = moira_engine._reader
    result = aspect_to_angle_lines_at("Moon", jd, geometry="placidian_mundane", reader=reader,
                                      aspects=(90,), angles=("ASC",))
    tt = result.epoch.jd_tt
    moon = planet_at("Moon", jd, reader=reader, frame="cartesian", jd_tt=tt)
    ra, _ = erfa.c2s((moon.x, moon.y, moon.z))
    expected = math.degrees(math.remainder(ra - erfa.gst06a(jd, 0.0, tt, 0.0), math.tau))
    locus = _selected(result, "ASC", -90)
    assert locus.target_mundane_phase_deg == 0.0
    for latitude in (-40.0, 40.0):
        p = aspect_angle_point_at(locus, latitude)
        assert p.longitude_deg == pytest.approx(expected, abs=3e-6)


@pytest.mark.parametrize(("horizontal", "status"), [(0.0, "ecliptic_pole"), (1e-15, "indeterminate_geometry")])
def test_zodiacal_epoch_capture_discloses_undefined_longitude(moira_engine, monkeypatch, horizontal, status):
    from types import SimpleNamespace

    from moira._ephemeris_time import _ut1_to_ephemeris_tt
    from moira.obliquity import true_obliquity

    jd = julian_day(2026, 6, 21, 12)
    reader = moira_engine._reader
    eps = math.radians(true_obliquity(_ut1_to_ephemeris_tt(jd, reader)))
    ray = SimpleNamespace(x=horizontal, y=-math.sin(eps), z=math.cos(eps))

    def fixed_ray(body, epoch, **kwargs):
        assert (body, epoch, kwargs["frame"]) == ("Moon", jd, "cartesian")
        return ray

    monkeypatch.setattr("moira.planets.planet_at", fixed_ray)
    result = aspect_to_angle_lines_at("Moon", jd, geometry="zodiacal", reader=reader)
    assert result.body == "Moon" and result.epoch.ephemeris == "DE441"
    assert result.loci == () and result.source_status == status

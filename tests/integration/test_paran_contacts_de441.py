"""Fixed-instant ACG contact covenant on the Jim Lewis DE441 chart.

Birth instant 1941-06-05 13:30 UT, reference observer at Yonkers
(40.9312 N, 73.8988 W, zero elevation). The source directions are
Moira's apparent reference-site RA/Dec in the true equator/equinox of
date, frozen to match the fixed-direction map path. ERFA is the
independent forward horizon transform, with a 1e-10 degree numerical
threshold distinct from any external ephemeris accuracy claim.
"""
from collections import Counter
from datetime import datetime, timezone
import json
import math
from pathlib import Path

import erfa
import pytest

from moira.astrocartography import acg_lines
from moira.julian import apparent_sidereal_time, jd_from_datetime, utc_to_tt, utc_to_ut1
from moira.obliquity import nutation, true_obliquity
from moira.paran_contacts import finite_distance_moon_paran_contacts, fixed_direction_paran_contacts
from moira.planets import planet_at, sky_position_at


@pytest.mark.parametrize("horizon", [0.0, -0.5667])
def test_jim_lewis_contact_is_recomputed_forward_at_the_chart_epoch(moira_engine, horizon):
    jd = jd_from_datetime(datetime(1941, 6, 5, 13, 30, tzinfo=timezone.utc))
    ut1, tt = utc_to_ut1(jd), utc_to_tt(jd)
    gast = apparent_sidereal_time(ut1, nutation(tt)[0], true_obliquity(tt), tt)
    directions = {}
    for body in ("Mars", "Mercury", "Sun"):
        sky = sky_position_at(
            body, ut1, 40.9312, -73.8988, reader=moira_engine._reader, refraction=False
        )
        directions[body] = (sky.right_ascension, sky.declination)
    result = fixed_direction_paran_contacts(
        directions, jd_ut1=ut1, gast_deg=gast, horizon_altitude_deg=horizon
    )
    assert result.jd_ut1 == ut1
    contacts = {(r.body1, r.angle1, r.body2, r.angle2): r for r in result.contacts}
    mars_mercury = contacts["Mars", "MC", "Mercury", "ASC"]
    expected_latitude = {0.0: 40.575802611, -0.5667: 39.547628659}[horizon]
    assert mars_mercury.latitude_deg == pytest.approx(expected_latitude, abs=1e-6)
    assert mars_mercury.longitude_deg == pytest.approx(-110.307597767, abs=1e-6)
    assert math.remainder(gast + mars_mercury.longitude_deg - directions["Mars"][0], 360) == pytest.approx(
        0.0, abs=1e-10
    )

    mercury_sun = contacts["Mercury", "DSC", "Sun", "ASC"]
    for row, bodies in ((mars_mercury, ("Mercury",)), (mercury_sun, ("Mercury", "Sun"))):
        for body in bodies:
            ra, dec = directions[body]
            _, altitude = erfa.hd2ae(
                math.radians(gast + row.longitude_deg - ra),
                math.radians(dec), math.radians(row.latitude_deg),
            )
            assert math.degrees(altitude) == pytest.approx(horizon, abs=1e-10)

    if horizon == 0.0:
        # This crossing is inside the actual horizon domain, just beyond
        # the last geometric-horizon vertex used by the 1-degree map.
        mercury_dsc = next(
            line for line in acg_lines(directions, gast, lat_step=1)
            if line.planet == "Mercury" and line.line_type == "DSC"
        )
        assert mercury_dsc.points[-1][0] == 65.0
        assert mercury_sun.latitude_deg == pytest.approx(65.250243065, abs=1e-6)
        assert mercury_sun.latitude_deg > mercury_dsc.points[-1][0]




@pytest.mark.parametrize("day", [16, 21, 29])
@pytest.mark.parametrize("horizon", [0.0, -0.5667])
def test_finite_moon_de441_is_checked_at_each_returned_contact(moira_engine, day, horizon):
    jd = jd_from_datetime(datetime(2026, 6, day, 12, tzinfo=timezone.utc))
    ut1, tt = utc_to_ut1(jd), utc_to_tt(jd)
    gast = apparent_sidereal_time(ut1, nutation(tt)[0], true_obliquity(tt), tt)
    reader = moira_engine._reader
    directions = {}
    for body in ("Moon", "Sun"):
        body_vector = planet_at(body, ut1, reader=reader, frame="cartesian")
        ra, dec = erfa.c2s((body_vector.x, body_vector.y, body_vector.z))
        directions[body] = (math.degrees(ra) % 360, math.degrees(dec))
    result = finite_distance_moon_paran_contacts(
        directions, jd_ut1=ut1, gast_deg=gast, horizon_altitude_deg=horizon, reader=reader,
    )
    assert result.coverage_complete
    lunar = [row for row in result.contacts if row.angle1 in ("ASC", "DSC")]
    assert len(lunar) == 4
    assert {row.angle2 for row in lunar if row.angle2 in ("ASC", "DSC")} == {"ASC", "DSC"}
    # The finite Moon breaks antipodal symmetry. Two crossings lie on
    # the MC half in the June 21 fixture. Independently trace each solar
    # meridian half with the forward sky evaluator and count sign changes.
    for angle, offset in (("MC", 0.0), ("IC", 180.0)):
        longitude = directions["Sun"][0] - gast + offset
        elevations = [
            sky_position_at("Moon", ut1, latitude, longitude, reader=reader, refraction=False).altitude - horizon
            for latitude in range(-90, 91, 5)
        ]
        count = sum(a * b < 0.0 for a, b in zip(elevations[:-1], elevations[1:], strict=True))
        assert Counter(row.angle2 for row in lunar)[angle] == count
    for row in lunar:
        sky = sky_position_at(
            "Moon", ut1, row.latitude_deg, row.longitude_deg, reader=reader, refraction=False,
        )
        _, altitude = erfa.hd2ae(
            math.radians(gast + row.longitude_deg - sky.right_ascension),
            math.radians(sky.declination), math.radians(row.latitude_deg),
        )
        assert math.degrees(altitude) == pytest.approx(horizon, abs=1e-8)
        if row.angle2 in ("ASC", "DSC"):
            ra, dec = directions["Sun"]
            _, sun_altitude = erfa.hd2ae(
                math.radians(gast + row.longitude_deg - ra),
                math.radians(dec), math.radians(row.latitude_deg),
            )
            assert math.degrees(sun_altitude) == pytest.approx(horizon, abs=1e-10)

    if day == 21 and horizon == -0.5667:
        receipt = json.loads((
            Path(__file__).resolve().parents[1] / "fixtures" / "paran_contact_horizons.json"
        ).read_text(encoding="utf-8"))
        longitude, latitude, height = receipt["observer_geodetic_deg_km"]
        assert height == 0.0
        dsc = next(row for row in lunar if row.angle1 == row.angle2 == "DSC")
        assert dsc.latitude_deg == pytest.approx(latitude, abs=1e-7)
        assert dsc.longitude_deg == pytest.approx(longitude, abs=1e-7)
        skyline = sky_position_at("Moon", ut1, latitude, longitude, reader=reader, refraction=False)
        # 0.1 arcsec allows Earth-orientation/reduction differences in this
        # one archived observer-table value, independently of solver error.
        assert skyline.altitude == pytest.approx(receipt["altitude_deg"], abs=0.1 / 3600.0)

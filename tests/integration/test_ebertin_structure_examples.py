"""Check Ebertin's Coppi and Goethe examples against DE441 geometry."""

from math import atan2, cos, degrees, radians, remainder, sin

import pytest

from moira import Body, ebertin_structural_picture, julian_day
from moira._ephemeris_time import _ut1_to_ephemeris_tt
from moira.julian import apparent_sidereal_time_at
from moira.obliquity import true_obliquity
from moira.planets import planet_at


@pytest.mark.parametrize("minute, expected_moon_mc, extra", [
    (26, 0.10498285, ()), (30, 0.38566451, (("Saturn", "MC"),)),
])
def test_coppi_mars_structural_element(planetary_reader, minute, expected_moon_mc, extra):
    # Combination of Stellar Influences, pp. 230–231, E/2–E/4. The 21:30
    # civil time is a separately sourced input. A secondary transcription
    # gives 21:26. Both scenarios use the September 1919 +02:00 offset.
    jd = julian_day(1919, 9, 15, 19 + minute / 60)
    positions = {body: planet_at(body, jd, reader=planetary_reader).longitude for body in Body.ALL_PLANETS}
    meridian_ra = radians(apparent_sidereal_time_at(jd, 8 + 38 / 60))
    obliquity = radians(true_obliquity(_ut1_to_ephemeris_tt(jd, planetary_reader)))
    positions["MC"] = degrees(atan2(sin(meridian_ra), cos(meridian_ra) * cos(obliquity))) % 360
    picture = ebertin_structural_picture(positions)
    mars = next(row for row in picture.elements if row.focus.name == "Mars")
    branches = {(row.contact.midpoint.body1, row.contact.midpoint.body2): row.contact for row in mars.midpoint_contacts}
    assert set(branches) == {("Sun", "Pluto"), ("Moon", "MC"), *extra}
    direct, indirect = branches["Sun", "Pluto"], branches["Moon", "MC"]
    assert direct.is_direct and direct.angle_deg == 0
    assert not indirect.is_direct and indirect.angle_deg == 135
    assert indirect.orb_deg == pytest.approx(expected_moon_mc, abs=1e-8)
    for (first, second), hit in branches.items():
        axis = positions[first] + remainder(positions[second] - positions[first], 360) / 2
        assert hit.orb_deg == pytest.approx(abs(remainder(positions["Mars"] - axis, 45)), abs=1e-12)


def test_goethe_structural_aspects_include_venus_neptune_sextile(planetary_reader):
    # Combination of Stellar Influences, pp. 14–15. Goethe gives local
    # noon in his autobiography. Treat it as mean solar time in Frankfurt.
    jd = julian_day(1749, 8, 28, 12 - (8 + 41 / 60) / 15)
    positions = {b: planet_at(b, jd, reader=planetary_reader).longitude for b in ("Venus", "Jupiter", "Neptune")}
    venus, jupiter, neptune = ebertin_structural_picture(positions).elements
    assert [(r.aspect.body2, r.aspect.angle_deg) for r in venus.aspects] == [("Neptune", 60), ("Jupiter", 180)]
    assert [(r.aspect.body2, r.aspect.angle_deg) for r in jupiter.aspects] == [("Venus", 180), ("Neptune", 120)]
    assert [(r.aspect.body2, r.aspect.angle_deg) for r in neptune.aspects] == [("Venus", 60), ("Jupiter", 120)]
    for row in (venus, jupiter, neptune):
        for hit in row.aspects:
            first, second = hit.aspect.body1, hit.aspect.body2
            difference = abs(remainder(positions[first] - positions[second], 360))
            assert hit.aspect.orb_deg == pytest.approx(abs(difference - hit.aspect.angle_deg), abs=1e-12)

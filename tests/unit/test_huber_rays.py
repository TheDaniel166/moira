"""Huber Seven Rays rules, boundary cases, and published chart replays."""

from dataclasses import is_dataclass
from datetime import datetime, timezone
from math import inf, nan, nextafter

import pytest

from moira import Body, HouseSystem, HuberSevenRays, huber_seven_rays
from moira.facade import huber_seven_rays as facade_seven_rays
from moira.houses import HousePolicy


_POINTS = {
    Body.SUN: 5, Body.MOON: 195, Body.SATURN: 100,
    Body.URANUS: 274, Body.NEPTUNE: 66, Body.PLUTO: 138, Body.TRUE_NODE: 44,
}


@pytest.mark.parametrize(("ascendant", "midheaven", "ray", "basis"), [
    (15, 105, 1, "shared_modality"), (75, 165, 2, "shared_modality"),
    (45, 135, 3, "shared_modality"), (15, 45, 4, "mixed_modalities"),
    (45, 75, 5, "mixed_modalities"), (75, 15, 6, "mixed_modalities"),
])
def test_personality_modalities(ascendant, midheaven, ray, basis):
    result = huber_seven_rays(ascendant, midheaven, _POINTS).personality
    swapped = huber_seven_rays(midheaven, ascendant, _POINTS).personality
    assert (result.ray, result.basis) == (ray, basis)
    assert (swapped.ray, swapped.basis) == (ray, basis)


@pytest.mark.parametrize(("angle", "ray"), [
    (nextafter(1.0, -inf), 7), (1.0, 1), (nextafter(1.0, inf), 1),
    (nextafter(29.0, -inf), 1), (29.0, 1), (nextafter(29.0, inf), 7),
    (nextafter(-1.0, -inf), 6), (-1.0, 6), (nextafter(-1.0, inf), 7),
    (359.0, 6), (nextafter(359.0, inf), 7), (0.0, 7), (360.0, 7), (361.0, 1),
])
def test_personality_seventh_ray_applies_strictly_on_either_axis(angle, ray):
    assert huber_seven_rays(angle, 105, _POINTS).personality.ray == ray
    assert huber_seven_rays(105, angle, _POINTS).personality.ray == ray


def test_every_angular_sign_can_admit_a_planet_and_node_uses_its_modality():
    result = huber_seven_rays(15, 285, _POINTS)
    assert is_dataclass(result) and isinstance(result, HuberSevenRays)
    assert facade_seven_rays is huber_seven_rays
    for assignment, body, angle in (
        (result.mental, Body.SUN, "Ascendant"),
        (result.emotional, Body.MOON, "Descendant"),
        (result.physical, Body.SATURN, "Imum Coeli"),
        (result.uranus, Body.URANUS, "Midheaven"),
    ):
        assert (assignment.point, assignment.ray, assignment.basis, assignment.matched_angles) == (
            body, 1, "angular_sign_modality", (angle,),
        )
    assert (result.neptune.ray, result.neptune.quality, result.neptune.basis) == (5, "air", "sign_element")
    assert (result.pluto.ray, result.pluto.quality) == (6, "fire")
    assert (result.north_node.ray, result.north_node.quality, result.north_node.basis) == (
        3, "fixed", "nodal_sign_modality",
    )
    assert result.north_node.matched_angles == ()


def test_boundary_override_keeps_each_angles_actual_sign():
    result = huber_seven_rays(0, 285, {**_POINTS, Body.SUN: nextafter(0, -inf), Body.TRUE_NODE: 29})
    assert result.personality.ray == 7
    assert result.personality.ascendant.sign == "Aries"
    assert (result.mental.sign, result.mental.quality, result.mental.ray) == ("Pisces", "water", 4)
    assert 330 <= result.mental.longitude_deg < 360
    assert (result.north_node.sign, result.north_node.ray) == ("Aries", 1)


def test_ecliptic_input_validation_requires_all_seven_named_points():
    points = dict(_POINTS)
    del points[Body.TRUE_NODE]
    points[Body.MEAN_NODE] = 44
    with pytest.raises(ValueError, match="requires longitudes for True Node"):
        huber_seven_rays(15, 285, points)
    assert huber_seven_rays(15, 285, _POINTS) == huber_seven_rays(15, 285, {**_POINTS, Body.MEAN_NODE: 2})


@pytest.mark.parametrize("value", [True, False, nan, inf, -inf, "29"])
def test_rays_reject_non_numeric_and_non_finite_longitudes(value):
    with pytest.raises(ValueError, match="Ascendant longitude must be a finite number"):
        huber_seven_rays(value, 285, _POINTS)
    with pytest.raises(ValueError, match="True Node longitude must be a finite number"):
        huber_seven_rays(15, 285, {**_POINTS, Body.TRUE_NODE: value})


@pytest.mark.requires_ephemeris(content_identity="DE441")
@pytest.mark.parametrize(("birth_ut", "latitude", "longitude", "expected", "asc_sign", "mc_sign"), [
    # Spanish edition p. 78, 12:55 CET in Zurich.
    pytest.param(datetime(1930, 11, 29, 11, 55, tzinfo=timezone.utc), 47.3769, 8.5417,
                 "7 227 (624) 1", "Pisces", "Sagittarius", id="bruno-huber"),
    # P. 90 prints 14:30. The Ulm birth register gives 11:30 LMT, which
    # produces the stated Cancer Ascendant and Pisces Midheaven.
    pytest.param(datetime(1879, 3, 14, 10, 50, tzinfo=timezone.utc), 48.4011, 10.0,
                 "6 266 (277) 3", "Cancer", "Pisces", id="albert-einstein"),
    # P. 112, 19:32 interpreted as Kesswil local mean time (9°20′ E).
    pytest.param(datetime(1875, 7, 26, 18, 54, 40, tzinfo=timezone.utc), 47.6, 9 + 20 / 60,
                 "7 333 (333) 1", "Aquarius", "Scorpio", id="carl-jung"),
])
def test_published_seven_rays_profiles_with_moira_ephemeris(
    moira_engine, birth_ut, latitude, longitude, expected, asc_sign, mc_sign,
):
    cusps = moira_engine.houses(birth_ut, latitude, longitude, HouseSystem.KOCH, policy=HousePolicy.strict())
    longitudes = moira_engine.chart(birth_ut).longitudes()
    profile = moira_engine.huber_seven_rays(cusps.asc, cusps.mc, longitudes)
    assert (profile.notation, profile.personality.ascendant.sign, profile.personality.midheaven.sign) == (
        expected, asc_sign, mc_sign,
    )
    assert profile == huber_seven_rays(cusps.asc, cusps.mc, longitudes)

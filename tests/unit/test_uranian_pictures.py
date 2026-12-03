"""Source examples and exact dial geometry for the Hamburg picture workflow."""

from datetime import datetime, timezone
from math import inf, nextafter

import pytest

from moira import UranianFactor, uranian_picture_profile, uranian_sensitive_point


def test_witte_verlag_example_replays_at_zero_orb():
    # The publisher's introduction illustrates (125° + 55°) / 2 = Sun at 90°.
    sun = UranianFactor("Sun", 90)
    moon = UranianFactor("Moon", 125)
    mars = UranianFactor("Mars", 55)
    profile = uranian_picture_profile(sun, [moon, mars], dial_deg=360, orb_deg=0)
    picture, = profile.pictures
    assert picture.factor_count == 3
    assert (picture.left.factors, picture.right.factors) == ((sun,), (moon, mars))
    assert (picture.right.geometry.longitude_deg, picture.orb_deg) == (90, 0)


def test_four_factor_picture_can_have_an_empty_center():
    a, b, c, d = (UranianFactor(name, lon) for name, lon in zip("ABCD", (20, 100, 45, 75), strict=True))
    profile = uranian_picture_profile(60, [a, b, c, d], dial_deg=360, orb_deg=0)
    picture, = profile.pictures
    assert picture.factor_count == 4
    assert (picture.left.factors, picture.right.factors) == ((a, b), (c, d))
    assert (picture.full_circle_offset_deg, picture.dial_offset_deg) == (0, 0)


def test_full_wheel_midpoint_wrap_and_opposite_end_are_both_traceable():
    mc = UranianFactor("MC", 188)
    sun = UranianFactor("Sun", 358)
    moon = UranianFactor("Moon", 18)
    picture, = uranian_picture_profile(mc, [sun, moon], dial_deg=360, orb_deg=0).pictures
    assert picture.right.factors == (sun, moon)
    geometry = picture.right.geometry
    assert (geometry.longitude_deg, geometry.matched_longitude_deg) == (8, 188)
    assert (geometry.full_circle_offset_deg, geometry.dial_offset_deg) == (-180, 0)


@pytest.mark.parametrize(("dial", "expected"), [(360, 0), (90, 1), (45, 1), (22.5, 1)])
def test_two_factor_dial_matches_keep_unfolded_separation(dial, expected):
    aries = UranianFactor("Aries Point", 0)
    cupido = UranianFactor("Cupido", 90)
    profile = uranian_picture_profile(aries, [aries, cupido], dial_deg=dial, orb_deg=0)
    assert len(profile.pictures) == expected
    if expected:
        picture, = profile.pictures
        assert picture.factor_count == 2
        assert (picture.full_circle_offset_deg, picture.dial_offset_deg) == (90, 0)


def test_mixed_layers_and_a_sensitive_formula_preserve_the_operands():
    sun = UranianFactor("Sun", 10)
    moon = UranianFactor("Moon", 50)
    directed_moon = UranianFactor("Moon", 120.25, "directed")
    cupido = UranianFactor("Cupido", 300.25, "transiting")
    subtract = UranianFactor("Mercury", 30)
    sensitive = uranian_sensitive_point(sun, moon, subtract)
    profile = uranian_picture_profile(directed_moon, [sun, moon, cupido], orb_deg=0.25, sensitive_points=[sensitive])
    assert profile.axis_factor == directed_moon
    pair = next(p for p in profile.pictures if p.left.factors == (cupido,) and p.right.factors == (sun, moon))
    assert pair.factor_count == 3
    assert (pair.full_circle_offset_deg, pair.dial_offset_deg, pair.orb_deg) == (89.75, -0.25, 0.25)
    assert any(p.left.factors == (directed_moon,) and p.right.factors == (sun, moon) for p in profile.pictures)
    hit, = profile.sensitive_hits
    assert hit.point == sensitive and hit.point.longitude_deg == 30
    assert (hit.geometry.full_circle_offset_deg, hit.geometry.dial_offset_deg) == (-90.25, -0.25)


def test_next_float_outside_an_inclusive_axis_orb_is_excluded():
    precise = UranianFactor("MC", 31.5)
    beyond = UranianFactor("Venus", nextafter(31.5, inf))
    profile = uranian_picture_profile(30, [precise, beyond], orb_deg=1.5)
    assert [term.factors for term in profile.terms if len(term.factors) == 1] == [(precise,)]


def test_terms_at_opposite_orb_limits_must_also_match_each_other():
    left, right = UranianFactor("Sun", 359), UranianFactor("Moon", 1)
    profile = uranian_picture_profile(0, [left, right], orb_deg=1)
    assert {term.factors for term in profile.terms} == {(left,), (right,), (left, right)}
    assert profile.pictures == ()


def test_sensitive_point_wraps_and_has_only_one_full_circle_longitude():
    a, b, c = (UranianFactor(name, lon) for name, lon in zip("ABC", (350, 20, 30), strict=True))
    point = uranian_sensitive_point(a, b, c)
    assert point.longitude_deg == 340
    assert len(uranian_picture_profile(340, [], dial_deg=360, orb_deg=0, sensitive_points=[point]).sensitive_hits) == 1
    assert not uranian_picture_profile(160, [], dial_deg=360, orb_deg=0, sensitive_points=[point]).sensitive_hits


def test_invalid_axis_options_and_ambiguous_factor_identities_are_rejected():
    with pytest.raises(ValueError, match="finite number"):
        UranianFactor("MC", True)
    with pytest.raises(ValueError, match="nonempty"):
        UranianFactor(" ", 30)
    with pytest.raises(ValueError, match="dial must"):
        uranian_picture_profile(0, [], dial_deg=60)
    with pytest.raises(ValueError, match="nonnegative"):
        uranian_picture_profile(0, [], orb_deg=-1)
    mc = UranianFactor("MC", 30)
    with pytest.raises(ValueError, match="Duplicate Uranian factor"):
        uranian_picture_profile(30, [mc, UranianFactor(" mc ", 30)])
    with pytest.raises(ValueError, match="axis conflicts"):
        uranian_picture_profile(mc, [UranianFactor("mc", 31)])


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_einstein_sun_venus_uranus_example_through_the_moira_facade(moira_engine):
    # The public Hamburg School guide gives 11:30 local mean time in Ulm.
    points = moira_engine.chart(datetime(1879, 3, 14, 10, 50, tzinfo=timezone.utc)).longitudes()
    sun, venus, uranus = (UranianFactor(name, points[name]) for name in ("Sun", "Venus", "Uranus"))
    profile = moira_engine.uranian_picture_profile(sun, [venus, uranus], orb_deg=1)
    picture, = profile.pictures
    assert (picture.left.factors, picture.right.factors) == ((sun,), (venus, uranus))
    assert picture.orb_deg == pytest.approx(38 / 60, abs=0.012)

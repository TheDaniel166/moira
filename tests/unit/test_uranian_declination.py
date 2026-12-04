"""Witte's 1879 radix replay, inverse arcs, and declination contact boundaries."""

from fractions import Fraction
from math import inf, nextafter

import pytest

from moira import (
    UranianDeclinationFactor,
    uranian_declination_parallels_from_geometry,
    uranian_solar_arc_declination_parallels,
    uranian_solve_declination_arcs,
)
from moira import uranian_declination
from moira.declination_aspects import DeclinationAspectKind
from moira.houses import _local_angles_at
from moira.julian import calendar_from_jd, julian_day
from moira.uranian import uranian_at


_WITTE_OBLIQUITY = 23 + 27 / 60
_HAMBURG_BIRTH = julian_day(1879, 5, 14, 22 + 20 / 60)
_WITTE_EVENT = julian_day(1912, 8, 3, 12)


def _neptune_contacts(profile):
    return tuple(
        hit for hit in profile.contacts
        if hit.directed.natal.name == "Neptune" and hit.radix.natal.name == "Mean Node"
    )


def test_wittes_printed_neptune_and_node_declination_contact(moira_engine):
    # Leichte Berechnung der Deklinationen ..., p. 58. The Node's printed
    # declination supplies the comparison target directly.
    natal_sun = 53 + 42 / 60
    progressed_sun = 85 + 33 / 60
    neptune = UranianDeclinationFactor("Neptune", 40 + 1 / 60, -(1 + 43 / 60), 13 + 12 / 60)
    node = UranianDeclinationFactor("Mean Node", 295 + 35 / 60, 46 / 60, -(20 + 31 / 60))
    result = moira_engine.uranian_declination_parallels_from_geometry(
        (neptune, node), solar_arc_deg=progressed_sun - natal_sun, obliquity_deg=_WITTE_OBLIQUITY, orb_deg=1 / 60,
    )
    directed, radix = result.positions
    assert directed.natal is neptune
    assert directed.natal.latitude_deg == -(1 + 43 / 60)
    assert directed.directed_longitude_deg == pytest.approx(71 + 52 / 60, abs=1e-12, rel=0)
    assert directed.directed_declination_deg == pytest.approx(20 + 32 / 60, abs=1 / 60, rel=0)
    assert radix.natal_declination_deg == -(20 + 31 / 60)
    (contact,) = _neptune_contacts(result)
    assert contact.directed is directed and contact.radix is radix
    assert contact.kind is DeclinationAspectKind.CONTRA_PARALLEL
    assert contact.signed_offset_deg * 60 == pytest.approx(0.1912, abs=0.001, rel=0)


def test_hamburg_printed_directed_south_node_matches_the_1919_radix():
    # Sensitive Punkte, p. 26, and Leichte Berechnung der Deklinationen, p. 58,
    # give different north Node longitudes for the same Hamburg radix.
    node_1919 = UranianDeclinationFactor("1919 South Node", 298 + 15 / 60 - 180, 0)
    node_1920 = UranianDeclinationFactor("1920 South Node", 295 + 35 / 60 - 180, 0)
    profile = uranian_declination_parallels_from_geometry(
        (node_1919, node_1920), solar_arc_deg=Fraction(31 * 60 + 51, 60), obliquity_deg=_WITTE_OBLIQUITY,
    )
    directed_1919, directed_1920 = (row.directed_longitude_deg for row in profile.positions)
    assert directed_1919 == pytest.approx(150 + 6 / 60, abs=1e-12, rel=0)
    assert directed_1920 == pytest.approx(147 + 26 / 60, abs=1e-12, rel=0)
    assert directed_1919 - directed_1920 == pytest.approx(2 + 40 / 60, abs=1e-12, rel=0)


def test_wittes_reverse_neptune_example_returns_both_longitude_branches(moira_engine):
    # The reverse calculation on p. 58 uses a latitude magnitude of 1°42′.
    factor = UranianDeclinationFactor("Neptune", 40 + 1 / 60, -(1 + 42 / 60))
    target = 20 + 31 / 60
    result = moira_engine.uranian_solve_declination_arcs(factor, target, obliquity_deg=_WITTE_OBLIQUITY)
    first, second = result.arcs
    assert not result.all_arcs
    assert first.solar_arc_deg == pytest.approx(31 + 42 / 60 + 5.4 / 3600, abs=0.1 / 3600, rel=0)
    assert second.solar_arc_deg == pytest.approx(68 + 15 / 60 + 54.6 / 3600, abs=0.1 / 3600, rel=0)
    assert 5 < (first.solar_arc_deg - (31 + 37 / 60)) * 60 < 6
    assert first.directed_longitude_deg + second.directed_longitude_deg == pytest.approx(180)
    for arc in result.arcs:
        profile = uranian_declination_parallels_from_geometry(
            (factor,), solar_arc_deg=arc.solar_arc_deg, obliquity_deg=_WITTE_OBLIQUITY,
        )
        assert profile.positions[0].directed_declination_deg == pytest.approx(target, abs=1e-12, rel=0)


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_wittes_1879_natal_and_1912_date_with_de441(moira_engine):
    # The radix was 23:00 Hamburg local mean time. Witte gives a date
    # for the 1912 event, so the replay uses Greenwich noon UT1.
    chart = moira_engine.uranian_solar_arc_declination_parallels(
        _HAMBURG_BIRTH, _WITTE_EVENT, factors=("Neptune", "Mean Node", "Sun"), orb_deg=1 / 60,
    )
    assert chart.natal_jd_ut1 == _HAMBURG_BIRTH and chart.target_jd_ut1 == _WITTE_EVENT
    assert calendar_from_jd(chart.progressed_jd_ut1)[:3] == (1879, 6, 17)
    assert chart.natal_sun_deg == pytest.approx(53 + 42 / 60, abs=1 / 60, rel=0)
    assert chart.progressed_sun_deg == pytest.approx(85 + 33 / 60, abs=1 / 60, rel=0)
    assert chart.solar_arc_deg == pytest.approx(31 + 51 / 60, abs=1 / 60, rel=0)
    neptune, node, _ = chart.positions
    assert neptune.natal.latitude_deg == pytest.approx(-(1 + 43 / 60), abs=1 / 60, rel=0)
    assert neptune.directed_declination_deg == pytest.approx(20 + 32 / 60, abs=1 / 60, rel=0)
    assert node.natal_declination_deg == pytest.approx(-(20 + 31 / 60), abs=1 / 60, rel=0)
    (contact,) = _neptune_contacts(chart)
    assert contact.kind is DeclinationAspectKind.CONTRA_PARALLEL
    assert contact.orb_deg < 1 / 60


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_dated_chart_preserves_hamburg_latitude_and_ecliptic_angles(moira_engine):
    chart = moira_engine.uranian_solar_arc_declination_parallels(
        _HAMBURG_BIRTH, _HAMBURG_BIRTH, factors=("Admetos", "ASC", "MC", "Aries Point"),
        natal_location=(53.55, 10),
    )
    assert chart.solar_arc_deg == 0
    assert chart.progressed_jd_ut1 == _HAMBURG_BIRTH
    assert chart.natal_location == (53.55, 10)
    admetos, ascendant, meridian, aries = chart.positions
    observed = uranian_at("Admetos", _HAMBURG_BIRTH, reader=moira_engine._reader)
    assert admetos.natal.latitude_deg == observed.latitude
    angles = _local_angles_at(_HAMBURG_BIRTH, 53.55, 10)
    assert (ascendant.directed_longitude_deg, meridian.directed_longitude_deg) == pytest.approx((angles.asc, angles.mc))
    assert ascendant.natal.latitude_deg == meridian.natal.latitude_deg == 0
    assert aries.directed_declination_deg == 0
    direct_names = {hit.directed.natal.name for hit in chart.contacts if hit.directed is hit.radix}
    assert direct_names == {"Admetos", "ASC", "MC", "Aries Point"}


@pytest.mark.parametrize(("longitude", "sign"), [(90, 1), (270, -1)])
@pytest.mark.parametrize("radix_sign", [1, -1])
def test_solstice_orb_cutoffs_include_both_exact_edges(longitude, sign, radix_sign):
    mover = UranianDeclinationFactor("Moving", longitude, 0)
    radices = (
        ("Lower outside", nextafter(29.0, -inf)),
        ("Lower exact", 29),
        ("Lower inside", nextafter(29.0, inf)),
        ("Exact", 30),
        ("Upper inside", nextafter(31.0, -inf)),
        ("Upper exact", 31),
        ("Upper outside", nextafter(31.0, inf)),
    )
    receivers = tuple(UranianDeclinationFactor(name, 0, 0, radix_sign * mag) for name, mag in radices)
    equator = UranianDeclinationFactor("Equator", 0, 0)
    profile = uranian_declination_parallels_from_geometry(
        (mover, *receivers, equator), solar_arc_deg=0, obliquity_deg=30, orb_deg=1,
    )
    assert profile.positions[0].directed_declination_deg == sign * 30
    hits = {
        hit.radix.natal.name: hit for hit in profile.contacts
        if hit.directed.natal is mover and hit.radix.natal is not mover
    }
    assert set(hits) == {"Lower exact", "Lower inside", "Exact", "Upper inside", "Upper exact"}
    expected_kind = DeclinationAspectKind.PARALLEL if sign == radix_sign else DeclinationAspectKind.CONTRA_PARALLEL
    assert all(hit.kind is expected_kind for hit in hits.values())
    assert hits["Lower exact"].orb_deg == hits["Upper exact"].orb_deg == 1
    zero_orb = uranian_declination_parallels_from_geometry(
        (mover, *receivers), solar_arc_deg=0, obliquity_deg=30, orb_deg=0,
    )
    assert {
        hit.radix.natal.name for hit in zero_orb.contacts
        if hit.directed.natal is mover and hit.radix.natal is not mover
    } == {"Exact"}


@pytest.mark.parametrize("sign", [1, -1])
def test_fractional_radix_preserves_exact_arcminute_cutoff(sign):
    cutoff = Fraction(1, 60)
    radius = Fraction(59, 60)
    step = Fraction(1, 2**60)
    mover = UranianDeclinationFactor("Moving", 0, 1)
    receivers = (
        UranianDeclinationFactor("Inside", 0, 0, sign * (radius + step)),
        UranianDeclinationFactor("On", 0, 0, sign * radius),
        UranianDeclinationFactor("Outside", 0, 0, sign * (radius - step)),
    )
    profile = uranian_declination_parallels_from_geometry(
        (mover, *receivers), solar_arc_deg=0, obliquity_deg=0, orb_deg=cutoff,
    )
    hits = {
        hit.radix.natal.name: hit for hit in profile.contacts
        if hit.directed.natal is mover and hit.radix.natal is not mover
    }
    assert set(hits) == {"Inside", "On"}
    assert hits["On"].orb_deg == float(cutoff)
    assert hits["On"].radix.natal_declination_deg == float(sign * radius)


@pytest.mark.parametrize(("longitude", "sign"), [(90, 1), (270, -1)])
def test_inverse_solstice_has_two_inside_one_tangent_and_zero_outside(longitude, sign):
    factor = UranianDeclinationFactor("Point", longitude - 10, 0)
    inside = sign * nextafter(30.0, 0.0)
    tangent = uranian_solve_declination_arcs(factor, sign * 30, obliquity_deg=30)
    assert tuple(arc.directed_longitude_deg for arc in tangent.arcs) == (longitude,)
    assert tuple(arc.solar_arc_deg for arc in tangent.arcs) == (10,)
    outside = uranian_solve_declination_arcs(factor, sign * nextafter(30.0, inf), obliquity_deg=30)
    assert outside.arcs == () and not outside.all_arcs

    result = uranian_solve_declination_arcs(factor, inside, obliquity_deg=30)
    earlier, later = result.arcs
    # Independent high-precision evaluation of sin(inside) / sin(30°).
    delta = 0.00000083972432
    assert earlier.directed_longitude_deg == pytest.approx(longitude - delta, abs=1e-11, rel=0)
    assert later.directed_longitude_deg == pytest.approx(longitude + delta, abs=1e-11, rel=0)
    for arc in result.arcs:
        replay = uranian_declination_parallels_from_geometry(
            (factor,), solar_arc_deg=arc.solar_arc_deg, obliquity_deg=30,
        )
        assert replay.positions[0].directed_declination_deg == pytest.approx(inside, abs=1e-14, rel=0)


@pytest.mark.parametrize(("latitude", "obliquity", "expected"), [
    (45, 1e-20, 5e-21),
    (45, 1e-320, 5e-321),
    # Half the tilt lies below the smallest float. The tangent of 60°
    # rescales the eastern root back into the representable range.
    (60, nextafter(0, inf), nextafter(0, inf)),
])
def test_very_small_positive_obliquity_has_two_roots_at_the_natal_latitude(latitude, obliquity, expected):
    factor = UranianDeclinationFactor("Point", 0, latitude)
    result = uranian_solve_declination_arcs(factor, latitude, obliquity_deg=obliquity)
    assert not result.all_arcs
    first, second = result.arcs
    assert first.directed_longitude_deg == pytest.approx(expected, rel=1e-12, abs=0)
    assert second.directed_longitude_deg == 180
    for target in (nextafter(latitude, -inf), nextafter(latitude, inf)):
        assert uranian_solve_declination_arcs(factor, target, obliquity_deg=obliquity).arcs == ()


def test_inverse_uses_exact_equator_at_right_angle_obliquity():
    factor = UranianDeclinationFactor("Point", 0, 30)
    result = uranian_solve_declination_arcs(factor, 0, obliquity_deg=90)
    assert tuple(arc.directed_longitude_deg for arc in result.arcs) == (0, 180)


def test_inverse_wrap_tangent_and_constant_declination():
    factor = UranianDeclinationFactor("Point", 180, 0)
    zeros = uranian_solve_declination_arcs(factor, 0, obliquity_deg=30)
    assert tuple(arc.solar_arc_deg for arc in zeros.arcs) == (0, 180)
    assert tuple(arc.directed_longitude_deg for arc in zeros.arcs) == (180, 0)
    extreme = uranian_declination_parallels_from_geometry(
        (factor,), solar_arc_deg=270, obliquity_deg=30,
    ).positions[0].directed_declination_deg
    tangent = uranian_solve_declination_arcs(factor, extreme, obliquity_deg=30)
    assert len(tangent.arcs) == 1 and tangent.arcs[0].solar_arc_deg == 270
    assert uranian_solve_declination_arcs(factor, nextafter(extreme, inf), obliquity_deg=30).arcs == ()
    flat = uranian_solve_declination_arcs(factor, 0, obliquity_deg=0)
    assert flat.all_arcs and flat.arcs == ()
    assert not uranian_solve_declination_arcs(factor, 1, obliquity_deg=0).all_arcs
    pole = UranianDeclinationFactor("South ecliptic pole", 120, -90)
    assert uranian_solve_declination_arcs(pole, -60, obliquity_deg=30).all_arcs
    assert uranian_solve_declination_arcs(pole, 0, obliquity_deg=90).all_arcs


@pytest.mark.parametrize("field", ["longitude_deg", "latitude_deg", "natal_declination_deg"])
def test_factor_rejects_boolean_coordinates(field):
    values = {"longitude_deg": 0, "latitude_deg": 0, field: True}
    with pytest.raises(ValueError):
        UranianDeclinationFactor("Invalid factor", **values)


def test_invalid_dated_inputs_are_rejected_before_loading_a_reader(monkeypatch):
    def unexpected_reader():
        pytest.fail("Invalid input requested a planetary reader")

    monkeypatch.setattr(uranian_declination, "get_reader", unexpected_reader)
    with pytest.raises(ValueError, match="at or after"):
        uranian_solar_arc_declination_parallels(_WITTE_EVENT, _HAMBURG_BIRTH)
    with pytest.raises(ValueError, match="location"):
        uranian_solar_arc_declination_parallels(_HAMBURG_BIRTH, _WITTE_EVENT, factors=("ASC",))
    with pytest.raises(ValueError, match="orb"):
        uranian_solar_arc_declination_parallels(_HAMBURG_BIRTH, _WITTE_EVENT, orb_deg=True)

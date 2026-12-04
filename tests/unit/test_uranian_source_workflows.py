"""Primary-source fixtures and boundary cases for the five Witte workflows."""

from dataclasses import replace
from fractions import Fraction
from math import inf, nextafter, remainder

import pytest

from moira import (
    UranianBirthChart,
    UranianComparisonRadix,
    UranianDeclinationEquation,
    UranianDeclinationExpression,
    UranianDeclinationFactor,
    UranianDeclinationOperand,
    UranianDeclinationValue,
    UranianFactor,
    UranianLongitudeEquation,
    UranianLongitudeExpression,
    UranianRectificationOperand,
    uranian_activation_search,
    uranian_comparison_from_geometry,
    uranian_declination_parallels_from_geometry,
    uranian_declination_picture_profile,
    uranian_differentiation_from_geometry,
    uranian_equation_search,
)
from moira import uranian_equations, uranian_timing
from moira.coordinates import ecliptic_to_equatorial
from moira.houses import _local_angles_at
from moira.julian import calendar_from_jd, julian_day
from moira.planets import planet_at
from moira.uranian_earth_year import _direct_returns


def deg(sign, degrees, minutes=0):
    return sign * 30 + degrees + Fraction(minutes, 60)


def test_witte_printed_differentiations(moira_engine):
    # Witte 1924, pp. 14-15 and 17, Wilhelm II.
    natal = (
        UranianFactor("Sun", deg(10, 6, 58)),
        UranianFactor("Moon", deg(7, 24, 22)),
        UranianFactor("Mars", deg(11, 26, 40)),
    )
    result = moira_engine.uranian_differentiation_from_geometry(
        natal, progressed_sun_deg=deg(0, 9, 21), progressed_ic_deg=deg(7, 23, 30),
        progressed_moon_deg=deg(10, 25, 12),
    )
    assert result.solar_arc_deg == pytest.approx(deg(2, 2, 23), abs=1e-12, rel=0)
    assert result.reverse.positions[0].longitude_deg == pytest.approx(deg(8, 4, 35), abs=1e-12, rel=0)
    assert result.progressed_ic.positions[0].longitude_deg == pytest.approx(deg(2, 22, 49), abs=1e-12, rel=0)
    assert result.lunar_reflection_deg == pytest.approx(deg(1, 23, 30), abs=1e-12, rel=0)
    for original, shifted in zip(natal, result.forward.positions, strict=True):
        assert shifted.name == original.name
        assert (shifted.longitude_deg + result.reverse.rotation_deg) % 360 == pytest.approx(original.longitude_deg, abs=1e-12, rel=0)
    assert result.progression_clock == result.meridian_method == "supplied"


def test_differentiations_with_zero_arc_and_zodiac_wrap():
    natal = (UranianFactor("Sun", 359), UranianFactor("Moon", 10))
    zero = uranian_differentiation_from_geometry(natal, progressed_sun_deg=359, progressed_ic_deg=359)
    assert zero.forward.positions == zero.reverse.positions == zero.progressed_ic.positions == natal
    assert zero.lunar_reflection_deg is None
    crossing = uranian_differentiation_from_geometry(natal, progressed_sun_deg=1, progressed_ic_deg=3)
    assert crossing.forward.positions[0].longitude_deg == 1
    assert crossing.reverse.positions[0].longitude_deg == 357
    assert crossing.progressed_ic.positions[0].longitude_deg == 357


def test_fractional_rotations_feed_exact_equations():
    exact = Fraction(1, 10)
    natal = (UranianFactor("Sun", exact), UranianFactor("Mars", Fraction(59, 60)))
    profile = uranian_differentiation_from_geometry(natal, progressed_sun_deg=exact, progressed_ic_deg=exact)
    assert profile.forward.positions == profile.reverse.positions == profile.progressed_ic.positions == natal
    nonzero = uranian_differentiation_from_geometry(
        natal, progressed_sun_deg=Fraction(2, 10), progressed_ic_deg=exact,
    )
    assert nonzero.forward.positions[1].longitude_deg == Fraction(13, 12)
    first = UranianComparisonRadix("A", natal)
    second = UranianComparisonRadix("B", (UranianFactor("Sun", 270),))
    comparison = uranian_comparison_from_geometry(first, second)
    assert comparison.first_in_second.positions == natal
    eq = UranianLongitudeEquation(
        "equal at zero rotation", linear((("Sun", "directed"),)), linear((("Sun", "natal"),)), orb_deg=0,
    )
    for positions in (profile.forward.positions, comparison.first_in_second.positions):
        directed = replace(positions[0], layer="directed")
        result = uranian_equations.uranian_evaluate_longitude_equation(eq, (natal[0], directed))
        assert result.within_orb and result.signed_residual_deg == 0


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_dated_differentiation_records_witte_ic_method_and_clock(moira_engine):
    # Source pp. 13-17: Wilhelm II, 27 January 1859, 10:07 local
    # mean time. Use Berlin 13°24′ east and event-day noon UT1.
    birth = julian_day(1859, 1, 27, 10 + 7 / 60 - 13.4 / 15)
    event = julian_day(1921, 4, 11, 12)
    result = moira_engine.uranian_differentiated_chart_profile(birth, event, 52.5, 13.4, factors=("Sun", "Moon"))
    assert calendar_from_jd(result.progressed_jd_ut1)[:3] == (1859, 3, 30)
    assert result.meridian_method == "solar_shortcut"
    assert result.progression_clock == "birthday_interpolation"
    assert result.progressed_sun_deg == pytest.approx(
        planet_at("Sun", result.progressed_jd_ut1, reader=moira_engine._reader).longitude, abs=1e-12, rel=0,
    )
    assert result.progressed_sun_deg == pytest.approx(float(deg(0, 9, 21)), abs=5 / 3600)
    assert result.progressed_ic_deg == pytest.approx(233.703053, abs=1 / 3600)
    natal_sun = result.natal[0].longitude_deg
    assert result.progressed_ic_deg == pytest.approx(
        (result.natal_ic_deg + result.solar_arc_deg + result.transiting_sun_deg - natal_sun) % 360, abs=1e-12, rel=0,
    )
    sidereal = moira_engine.uranian_differentiated_chart_profile(
        birth, event, 52.5, 13.4, factors=("Sun",), meridian_method="sidereal",
        progressed_jd_ut1=result.progressed_jd_ut1,
    )
    assert sidereal.meridian_method == "sidereal" and sidereal.progression_clock == "supplied_epoch"
    assert sidereal.progressed_ic_deg == pytest.approx(
        (_local_angles_at(result.progressed_jd_ut1, 52.5, 13.4).mc + 180) % 360, abs=1e-12, rel=0,
    )
    assert sidereal.progressed_ic_deg != result.progressed_ic_deg


def test_witte_reciprocal_comparison_and_solar_midpoint(moira_engine):
    # Witte 1921, pp. 181-182. Both radices intentionally use the same names.
    first = UranianComparisonRadix("Wilhelm II", (
        UranianFactor("Sun", deg(10, 6, 58)), UranianFactor("Moon", deg(7, 24, 24)),
    ))
    second = UranianComparisonRadix("Friedrich III", (
        UranianFactor("Sun", deg(6, 24, 3)), UranianFactor("Moon", deg(11, 15, 18)),
    ))
    result = moira_engine.uranian_comparison_from_geometry(first, second)
    assert result.first_in_second.reference_subject == second.subject
    assert result.second_in_first.reference_subject == first.subject
    assert result.first_in_second.positions[0].longitude_deg == pytest.approx(deg(0, 12, 55), abs=1e-12, rel=0)
    assert result.second_in_first.positions[0].longitude_deg == pytest.approx(deg(5, 17, 5), abs=1e-12, rel=0)
    assert result.sun_sum_deg == pytest.approx(deg(5, 1, 1), abs=1e-12, rel=0)
    assert result.sun_midpoint_ends_deg == pytest.approx((75.5083333333333, 255.5083333333333), abs=1e-12, rel=0)
    swapped = uranian_comparison_from_geometry(second, first)
    assert swapped.second_in_first == result.first_in_second
    assert swapped.first_in_second == result.second_in_first


def test_comparison_classical_aspects_include_exact_cutoff():
    first = UranianComparisonRadix("A", (UranianFactor("Sun", 0),))
    second = UranianComparisonRadix("B", (UranianFactor("Sun", 270),))
    transits = (
        UranianFactor("At", 121, "transiting"),
        UranianFactor("Outside", nextafter(121, inf), "transiting"),
    )
    result = uranian_comparison_from_geometry(first, second, transits=transits, aspect_degrees=(120,), orb_deg=1)
    (match,) = result.first_in_second.contacts
    assert match.transit is transits[0] and match.natal_subject == "A"
    assert match.signed_residual_deg == 1


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_dated_comparison_uses_one_event_for_two_radices(moira_engine):
    a = UranianBirthChart("A", julian_day(1970, 1, 1), 20, 10)
    b = UranianBirthChart("B", julian_day(1971, 2, 2), -20, -10)
    event = julian_day(2024, 1, 1)
    result = moira_engine.uranian_comparison_profile(
        a, b, factors=("Sun",), event_jd_ut1=event, transit_factors=("Sun",),
    )
    assert result.births == (a, b) and result.event_jd_ut1 == event
    for radix, birth in zip((result.first, result.second), (a, b), strict=True):
        assert radix.factors[0].longitude_deg == planet_at("Sun", birth.jd_ut1, reader=moira_engine._reader).longitude
    assert result.transits[0].longitude_deg == planet_at("Sun", event, reader=moira_engine._reader).longitude


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_earth_year_fixed_targets_and_all_berlin_returns(moira_engine):
    chart = moira_engine.uranian_earth_year_chart(1922, 13.4, factors=("Neptune",))
    historical = replace(chart, greenwich_sidereal_deg=float(deg(7, 20, 2)), obliquity_deg=23.45).at_longitude(13.4)
    assert historical.local_mc_deg == pytest.approx(float(deg(8, 5, 21)), abs=1 / 60)
    assert chart.local_mc_deg == pytest.approx(float(deg(8, 2, 41)), abs=1 / 60)
    result = moira_engine.uranian_earth_year_local_returns(chart, factors=("Neptune",))
    assert result.chart is chart
    assert result.solar.target_longitude_deg == chart.local_ic_deg
    assert result.solar.solar_wheel.anchor_longitude_deg == chart.local_ic_deg
    assert result.solar.solar_wheel.anchor_house == 4
    assert tuple(sorted(row.jd_ut1 for row in result.lunar)) == tuple(row.jd_ut1 for row in result.lunar)

    def sample(body, jd):
        return planet_at(body, jd, reader=moira_engine._reader).longitude

    # Independent five-day scan counts the Moon crossings before checking
    # the representable brackets returned by the production calculation.
    count, left = 0, chart.start_jd_ut1
    previous = (sample("Moon", left) - chart.local_mc_deg) % 360
    while left < chart.end_jd_ut1:
        left = min(left + 5, chart.end_jd_ut1)
        current = (sample("Moon", left) - chart.local_mc_deg) % 360
        count += current < previous
        previous = current
    assert len(result.lunar) == count == 14
    for row in (result.solar, *result.lunar):
        target = chart.local_ic_deg if row.body == "Sun" else chart.local_mc_deg
        assert row.target_longitude_deg == target
        assert chart.start_jd_ut1 <= row.jd_ut1 < chart.end_jd_ut1
        assert abs(row.residual_deg) < 1e-7
        assert remainder(sample(row.body, row.lower_jd_ut1) - target, 360) <= 0
        assert remainder(sample(row.body, row.upper_jd_ut1) - target, 360) >= 0


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_earth_year_witte_neptune_shift_and_ingress_identity(moira_engine):
    # Witte's 1922 printed Earth-year Neptune and event Sun, p. 52.
    modern = moira_engine.uranian_earth_year_chart(1922, 13.4, factors=("Neptune",))
    chart = replace(modern, factors=(UranianFactor("Neptune", deg(4, 15, 40)), UranianFactor("Sun", 270)))
    may = julian_day(1922, 5, 24)
    result = moira_engine.uranian_earth_year_activation_from_geometry(chart, may, deg(2, 2, 20))
    assert result.shifted_factors[0].longitude_deg == pytest.approx(deg(11, 13, 20), abs=1e-12, rel=0)
    opening = moira_engine.uranian_earth_year_activation(modern, modern.start_jd_ut1)
    assert opening.shifted_factors == modern.factors and opening.solar_displacement_deg == 0
    with pytest.raises(ValueError, match="half-open"):
        moira_engine.uranian_earth_year_activation(modern, modern.end_jd_ut1)


def test_return_boundaries_belong_to_the_opening_year():
    assert tuple(_direct_returns(lambda jd: 90 * jd % 360, 0, 0, 4)) == ((0, 0),)
    assert tuple(_direct_returns(lambda jd: 90 * jd % 360, 0, 4, 8)) == ((4, 4),)
    near_end = nextafter(4, 0)
    assert tuple(_direct_returns(lambda jd: (jd - near_end) * 10, 0, 0, 4)) == ((near_end, near_end),)


@pytest.mark.requires_ephemeris(content_identity="DE441")
@pytest.mark.parametrize(("year", "target", "edge", "shares_ingress_bracket"), [
    (2026, 270.0000002421531, "opening", False),
    (1922, 269.99999992830044, "closing", False),
    (1922, None, "closing", True),
    (1922, 270.0, "opening", True),
    (1922, None, "opening", True),
])
def test_earth_year_targets_next_to_capricorn_use_physical_brackets(
    moira_engine, year, target, edge, shares_ingress_bracket,
):
    chart = moira_engine.uranian_earth_year_chart(year, factors=())

    def sun(epoch):
        return planet_at("Sun", epoch, reader=moira_engine._reader).longitude

    for ingress in (chart.start_jd_ut1, chart.end_jd_ut1):
        assert sun(nextafter(ingress, -inf)) < 270 <= sun(ingress)
    boundary = chart.start_jd_ut1 if edge == "opening" else chart.end_jd_ut1
    if target is None:
        # The last few bits of the longitude differ between numerical
        # backends. Place the target inside that backend's ingress bracket.
        sample = boundary if edge == "opening" else nextafter(boundary, -inf)
        target = (sun(sample) + 270) / 2

    right_ascension = ecliptic_to_equatorial((target + 180) % 360, 0, chart.obliquity_deg)[0]
    chart = chart.at_longitude(remainder(right_ascension - chart.greenwich_sidereal_deg, 360))
    result = moira_engine.uranian_earth_year_local_returns(chart, factors=()).solar

    assert result.target_longitude_deg == pytest.approx(target, abs=1e-12, rel=0)
    assert sun(result.lower_jd_ut1) <= result.target_longitude_deg <= sun(result.upper_jd_ut1)
    assert chart.start_jd_ut1 <= result.jd_ut1 < chart.end_jd_ut1
    assert abs(result.jd_ut1 - boundary) * 86400 < .1
    if shares_ingress_bracket:
        assert result.upper_jd_ut1 == boundary
        assert result.lower_jd_ut1 == nextafter(boundary, -inf)
    expected_epoch = result.lower_jd_ut1 if shares_ingress_bracket and edge == "closing" else result.upper_jd_ut1
    assert result.activation.target_jd_ut1 == result.jd_ut1 == expected_epoch


def test_witte_leipzig_declination_equation_keeps_the_signed_discrepancy(moira_engine):
    op, expr = UranianDeclinationOperand, UranianDeclinationExpression
    mars, sun = (op(body, "transiting") for body in ("Mars", "Sun"))
    south, zenith = (op(name, "reference") for name in ("South Pole", "Zenith"))
    equation = UranianDeclinationEquation("Leipzig", expr((mars,), (sun, south)), expr((zenith,)))
    result = moira_engine.uranian_declination_picture_profile(
        (UranianDeclinationValue(mars, -deg(0, 18, 54)), UranianDeclinationValue(sun, deg(0, 19, 31))),
        (equation,), latitude_deg=deg(0, 51, 20), orb_deg=Fraction(15, 60),
    )
    (row,) = result.equations
    assert row.left_deg == pytest.approx(deg(0, 51, 35), abs=1e-12, rel=0)
    assert row.right_deg == pytest.approx(deg(0, 51, 20), abs=1e-12, rel=0)
    assert row.signed_residual_deg == .25 and row.within_orb


def test_declination_equations_preserve_linear_totals_and_fractional_orbs():
    op, expr = UranianDeclinationOperand, UranianDeclinationExpression
    a, b = op("A"), op("B")
    north, equator, nadir = (op(name, "reference") for name in ("North Pole", "Equator", "Nadir"))
    equations = (
        UranianDeclinationEquation("outside physical range", expr((a, north, north)), expr((equator,))),
        UranianDeclinationEquation("midpoint and negative latitude", expr((a, b), midpoint=True), expr((nadir,))),
    )
    values = (UranianDeclinationValue(a, -1), UranianDeclinationValue(b, -Fraction(29, 30)))
    result = uranian_declination_picture_profile(values, equations, latitude_deg=1, orb_deg=Fraction(1, 60))
    assert result.equations[0].left_deg == 179
    assert result.equations[1].signed_residual_deg == float(Fraction(1, 60))
    assert result.equations[1].within_orb
    outside = uranian_declination_picture_profile(
        values, equations, latitude_deg=1, orb_deg=Fraction(1, 60) - Fraction(1, 2**60),
    )
    assert not outside.equations[1].within_orb
    with pytest.raises(ValueError, match="missing declination"):
        uranian_declination_picture_profile(values, equations)


def test_declination_pictures_consume_existing_solar_arc_profile():
    profile = uranian_declination_parallels_from_geometry((
        UranianDeclinationFactor("Mars", 90, 0, Fraction(1799, 60)),
    ), solar_arc_deg=0, obliquity_deg=30)
    op, expr = UranianDeclinationOperand, UranianDeclinationExpression
    formula = UranianDeclinationEquation("Solar direction", expr((op("Mars", "directed"),)), expr((op("Mars"),)))
    result = uranian_declination_picture_profile(profile, (formula,), orb_deg=Fraction(1, 60))
    assert result.solar_arc_profile is profile and result.equations[0].within_orb
    assert result.equations[0].signed_residual_deg == float(Fraction(1, 60))


def test_declination_pictures_preserve_exact_computed_quadrature_values():
    exact = 30 + Fraction(.1)
    source = uranian_declination_parallels_from_geometry((
        UranianDeclinationFactor("Moon", 90, .1),
        UranianDeclinationFactor("Sun", 0, 0, exact),
    ), solar_arc_deg=0, obliquity_deg=30, orb_deg=0)
    assert any(c.directed.natal.name == "Moon" and c.radix.natal.name == "Sun" for c in source.contacts)
    op, expr = UranianDeclinationOperand, UranianDeclinationExpression
    reference = expr((op("Sun"),))
    equations = tuple(
        UranianDeclinationEquation(layer, expr((op("Moon", layer),)), reference)
        for layer in ("natal", "directed")
    )
    result = uranian_declination_picture_profile(source, equations, orb_deg=0)
    assert all(row.within_orb and row.signed_residual_deg == 0 for row in result.equations)
    assert source.positions[0].directed_declination_deg == float(exact)
    assert Fraction(source.positions[0].directed_declination_deg) != exact


def linear(add, subtract=(), *, midpoint=False):
    return UranianLongitudeExpression(
        tuple(UranianRectificationOperand(*pair) for pair in add),
        tuple(UranianRectificationOperand(*pair) for pair in subtract), midpoint,
    )


def test_wittes_printed_mixed_layer_difference_residual(moira_engine):
    equation = UranianLongitudeEquation(
        "1925, p. 54", linear((("Jupiter", "natal"),), (("Venus", "natal"),)),
        linear((("Uranus", "transiting"),), (("Mean Node", "transiting"),)), dial_deg=90, orb_deg=.5,
    )
    result = moira_engine.uranian_evaluate_longitude_equation(equation, (
        UranianFactor("Jupiter", deg(2, 11, 41)), UranianFactor("Venus", deg(8, 23, 52)),
        UranianFactor("Uranus", deg(8, 11, 51), "transiting"),
        UranianFactor("Mean Node", deg(8, 23, 33), "transiting"),
    ))
    assert result.signed_residual_deg == pytest.approx(-Fraction(29, 60), abs=1e-12, rel=0)
    assert result.within_orb
    assert result.period_deg == 90


def test_event_search_tracks_two_transit_terms_through_a_wrap(monkeypatch):
    birth, start = 2450000.0, 2450100.0

    def observed(jd, location, names, reader):
        time = jd - start
        return {"Jupiter": 2, "Venus": 1, "Uranus": (358 + 6*time) % 360, "Mean Node": (359 + 2*time) % 360}

    monkeypatch.setattr(uranian_equations, "_observed", observed)
    formula = UranianLongitudeEquation(
        "moving difference", linear((("Jupiter", "natal"),), (("Venus", "natal"),)),
        linear((("Uranus", "transiting"),), (("Mean Node", "transiting"),)), orb_deg=.5,
    )
    result = uranian_equation_search(formula, start, start + 1, natal_jd_ut1=birth,
                                     latitude_deg=0, longitude_deg=0, reader=object())
    assert result.complete and not result.reasons
    (hit,) = result.passes
    assert hit.jd_ut1 == start + .5 and hit.result.signed_residual_deg == 0
    (window,) = result.windows
    assert (window.start_jd_ut1, window.end_jd_ut1) == (start + .375, start + .625)
    assert hit.progressed_jd_ut1 is None
    capped = uranian_equation_search(formula, start, start + 1, natal_jd_ut1=birth,
                                     latitude_deg=0, longitude_deg=0, max_evaluations=1, reader=object())
    assert not capped.complete and capped.reasons and capped.evaluations <= 1


def test_equation_midpoint_search_finds_both_ends(monkeypatch):
    start = 2450100.0

    def observed(jd, location, names, reader):
        return {"Jupiter": 350, "Venus": 10, "Sun": (315 + 45*(jd-start)) % 360}

    monkeypatch.setattr(uranian_equations, "_observed", observed)
    equation = UranianLongitudeEquation(
        "both ends", linear((("Sun", "transiting"),)),
        linear((("Jupiter", "natal"), ("Venus", "natal")), midpoint=True), orb_deg=0,
    )
    result = uranian_equation_search(equation, start, start + 8, natal_jd_ut1=start - 100,
                                     latitude_deg=0, longitude_deg=0, reader=object())
    assert result.complete
    assert tuple(hit.jd_ut1 for hit in result.passes) == (start + 1, start + 5)
    assert tuple(hit.result.left_longitudes_deg for hit in result.passes) == ((0,), (180,))
    assert all(hit.result.right_longitudes_deg == (0, 180) for hit in result.passes)


def test_equation_detects_algebraic_cancellation_without_isolated_roots(monkeypatch):
    def observed(jd, location, names, reader):
        return {"Sun": 29, "Mars": 70, "Saturn": 130}

    monkeypatch.setattr(uranian_equations, "_observed", observed)
    equation = UranianLongitudeEquation(
        "arc cancels", linear((("Mars", "directed"), ("Mars", "directed")), (("Saturn", "directed"), ("Saturn", "directed"))),
        linear((("Mars", "natal"), ("Mars", "natal")), (("Saturn", "natal"), ("Saturn", "natal"))),
        orb_deg=0,
    )
    result = uranian_equation_search(equation, 2450100, 2450101, natal_jd_ut1=2450000,
                                     latitude_deg=0, longitude_deg=0, reader=object())
    assert result.complete and not result.passes and result.evaluations == 1
    assert result.constant_result is not None and result.constant_result.signed_residual_deg == 0
    assert result.constant_result.equation.left.add[0] == result.constant_result.equation.left.add[1]
    (window,) = result.windows
    assert (window.start_jd_ut1, window.end_jd_ut1) == (2450100, 2450101)


@pytest.mark.parametrize("tangent", [False, True])
def test_equation_tangent_and_start_endpoint(monkeypatch, tangent):
    start = 2450100.0

    def observed(jd, location, names, reader):
        time = jd - start
        return {"Sun": 8 * (time - .5)**2 if tangent else 8 * time}

    monkeypatch.setattr(uranian_equations, "_observed", observed)
    formula = UranianLongitudeEquation("endpoint and tangent", linear((("Sun", "transiting"),)), orb_deg=0)
    result = uranian_equation_search(formula, start, start + 1, natal_jd_ut1=start - 1,
                                     latitude_deg=0, longitude_deg=0, reader=object())
    assert result.complete
    (hit,) = result.passes
    assert hit.jd_ut1 == start + (.5 if tangent else 0)
    assert hit.motion == ("stationary" if tangent else "direct")


@pytest.mark.parametrize("orb", [0.0, 0.1])
def test_stationary_near_miss_is_not_an_exact_pass(monkeypatch, orb):
    start = 2450100.0

    def observed(jd, location, names, reader):
        return {"Sun": 8 * (jd - start - .5)**2 + 1e-6}

    monkeypatch.setattr(uranian_equations, "_observed", observed)
    formula = UranianLongitudeEquation("near tangency", linear((("Sun", "transiting"),)), orb_deg=orb)
    result = uranian_equation_search(formula, start, start + 1, natal_jd_ut1=start - 1,
                                     latitude_deg=0, longitude_deg=0, reader=object())
    assert result.passes == ()
    assert bool(result.windows) is (orb > 0)


@pytest.mark.parametrize("endpoint", ["start", "end"])
def test_exact_search_does_not_import_roots_outside_its_interval(monkeypatch, endpoint):
    start = 2450100.0

    def observed(jd, location, names, reader):
        time = jd - start
        phase = time + 1e-7 if endpoint == "start" else 1.0000001 - time
        return {"Sun": phase}

    monkeypatch.setattr(uranian_equations, "_observed", observed)
    formula = UranianLongitudeEquation("outside interval", linear((("Sun", "transiting"),)), orb_deg=0)
    result = uranian_equation_search(formula, start, start + 1, natal_jd_ut1=start - 1,
                                     latitude_deg=0, longitude_deg=0, reader=object())
    assert result.complete and result.passes == result.windows == ()


@pytest.mark.parametrize("use_midpoint", [False, True])
def test_equation_scan_agrees_with_activation_under_same_clock(monkeypatch, use_midpoint):
    birth = julian_day(2000, 1, 1, 12)
    start = julian_day(2010, 1, 1, 12)
    event_place = (-10.0, 25.0)

    def observed(jd, location, names, reader):
        assert location == event_place
        # Magnify the variation without altering either progression clock.
        days = jd - birth
        positions = {"Sun": (100 * days) % 360, "Mars": (110 * days) % 360}
        return {name: positions[name] for name in names}

    monkeypatch.setattr(uranian_equations, "_observed", observed)
    monkeypatch.setattr(uranian_timing, "_observed", observed)
    symbolic = uranian_timing._index_epoch(birth, uranian_timing._midnight(start),
                                           uranian_timing.greenwich_mean_sidereal_time(uranian_timing._midnight(birth)))
    names = ("Sun", "Mars") if use_midpoint else ("Sun",)
    target = sum(observed(symbolic, event_place, names, None).values()) / len(names)
    formula = UranianLongitudeEquation(
        "one mover or midpoint", linear(tuple((name, "progressed") for name in names), midpoint=use_midpoint),
        angle_deg=target, dial_deg=90, orb_deg=.25,
    )
    options = dict(natal_jd_ut1=birth, latitude_deg=5, longitude_deg=0, event_location=event_place, reader=object())
    previous = uranian_activation_search(target, names, start - 1, start + 1, **options,
                                         layer="progressed", dial_deg=90, orb_deg=.25)
    result = uranian_equation_search(formula, start - 1, start + 1, **options, progression_clock="kroncke_index")
    assert previous.complete and result.complete
    assert len(previous.passes) == len(result.passes) == 1
    assert result.passes[0].jd_ut1 == pytest.approx(previous.passes[0].jd_ut1, abs=.25 / 86400, rel=0)
    assert result.passes[0].progressed_jd_ut1 == pytest.approx(symbolic, abs=1e-8, rel=0)


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_dated_mixed_equation_matches_an_independent_de441_bracket(moira_engine):
    birth, event = julian_day(2000, 1, 1), julian_day(2024, 3, 20)

    def lon(body, jd):
        return Fraction(planet_at(body, jd, reader=moira_engine._reader).longitude)

    def moving(jd):
        return lon("Sun", jd) - lon("Mars", jd)

    natal = lon("Moon", birth)
    target = moving(event)
    assert moving(event - .01) < target < moving(event + .01)
    equation = UranianLongitudeEquation(
        "DE441 solar-minus-Martian transit", linear((("Sun", "transiting"),), (("Mars", "transiting"),)),
        linear((("Moon", "natal"),)), angle_deg=target - natal, orb_deg=.01,
    )
    result = moira_engine.uranian_equation_search(
        equation, event - .25, event + .25, natal_jd_ut1=birth, latitude_deg=0, longitude_deg=0,
    )
    assert result.complete
    (hit,) = result.passes
    assert abs(hit.jd_ut1 - event) <= .25 / 86400
    assert abs(hit.result.signed_residual_deg) <= 2e-5


@pytest.mark.parametrize("names", [("ASC",), ("MC",), ("MC", "Sun")])
def test_activation_and_equation_use_only_selected_angles(monkeypatch, names):
    start = 2450100.0

    def observed(jd, location, selected, reader):
        dt = jd - start
        positions = {"ASC": 160 + 20 * dt, "MC": 10 + 40 * dt, "Sun": 100 + 2 * dt}
        # The canonical position helper makes both local angles available
        # on any angle request.
        return {"ASC": positions["ASC"], "MC": positions["MC"], "Aries Point": 0,
                **{name: positions[name] for name in selected}}

    monkeypatch.setattr(uranian_equations, "_observed", observed)
    monkeypatch.setattr(uranian_timing, "_observed", observed)
    positions = observed(start + .5, (0, 0), names, None)
    target = sum(positions[name] for name in names) / len(names)
    formula = UranianLongitudeEquation(
        "selected angles", linear(tuple((name, "transiting") for name in names), midpoint=len(names) == 2),
        angle_deg=target,
    )
    options = dict(natal_jd_ut1=start - 1, latitude_deg=0, longitude_deg=0, reader=object())
    current = uranian_equation_search(formula, start, start + 1, **options)
    previous = uranian_activation_search(target, names, start, start + 1, **options, dial_deg=360)
    assert current.complete and previous.complete
    assert tuple(hit.jd_ut1 for hit in current.passes) == (start + .5,)
    assert tuple(hit.jd_ut1 for hit in previous.passes) == (start + .5,)


@pytest.mark.parametrize("invalid", [True, inf])
def test_numeric_fields_reject_boolean_and_nonfinite_inputs(invalid):
    with pytest.raises(ValueError):
        UranianBirthChart("Birth", invalid, 0, 0)
    with pytest.raises(ValueError):
        UranianLongitudeEquation("invalid", linear((("Sun", "natal"),)), orb_deg=invalid)
    with pytest.raises(ValueError):
        UranianDeclinationValue(UranianDeclinationOperand("Sun"), invalid)

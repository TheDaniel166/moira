"""Worked source and geometry checks for the Almagest annual revolution."""

from dataclasses import replace
from datetime import datetime, timezone
from math import atan2, cos, degrees, radians, sin

import pytest

from moira import Moira, abu_mashar_annual_revolution
from moira._almagest import EPOCH_JD_UT1, almagest_chart_data
from moira.constants import HouseSystem
from moira.houses import HouseCusps
from moira.julian import jd_from_datetime
from moira.western_revolutions import _chart_from_positions, _overlay, _profection


def _circular_error(actual, expected):
    return (actual - expected + 180) % 360 - 180


@pytest.mark.parametrize(
    ("year", "month", "day", "hour", "body", "expected"),
    [
        # Almagest, Toomer's Appendix A, examples 7, 9, and 14.
        (548, 6, 9, 13 + 1 / 3, "Sun", 356 + 15 / 60 + 49 / 3600),
        (466, 1, 7, 14, "Moon", 171 + 39 / 60),
        (886, 11, 15, 9, "Mars", 241 + 35 / 60),
    ],
)
def test_almagest_worked_table_examples(year, month, day, hour, body, expected):
    elapsed = (year - 1) * 365 + (month - 1) * 30 + (day - 1) + hour / 24
    _, _, positions = almagest_chart_data(EPOCH_JD_UT1 + elapsed, 30)
    assert abs(_circular_error(positions[body], expected)) < 1 / 60


@pytest.mark.parametrize(
    ("jd", "expected"),
    [
        # Independent Utrecht Almagest calculator, mean time, no equation
        # of time correction. Order is Sun through Saturn.
        (1448637.9044675925, (333.13598, 48.36354, 335.84546, 0.97011, 357.48485, 188.43742, 294.22938)),
        (1813383.1336342592, (194.66420, 64.76840, 177.29601, 170.60615, 333.80633, 249.18672, 262.30281)),
        (2451218.225300926, (311.46454, 222.75960, 312.03001, 331.52585, 204.54827, 353.71157, 21.12695)),
    ],
)
def test_every_classical_body_against_independent_reconstruction(jd, expected):
    _, _, positions = almagest_chart_data(jd, 30)
    assert tuple(positions) == ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn")
    for calculated, reference in zip(positions.values(), expected, strict=True):
        assert abs(_circular_error(calculated, reference)) < 0.5 / 60


def test_same_table_mean_year_and_birthplace_at_both_epochs(tmp_path):
    birth = datetime(2016, 12, 31, 23, 45, tzinfo=timezone.utc)
    expected = datetime(2018, 1, 1, 5, 40, 12, tzinfo=timezone.utc)
    jd = jd_from_datetime(birth)
    chart = abu_mashar_annual_revolution(jd, 1, 51, 4.5)
    assert chart.year_of_life == 2
    assert chart.revolution.jd_ut1 == pytest.approx(jd_from_datetime(expected), rel=0, abs=1e-9)
    assert abs(_circular_error(chart.revolution.mean_sun_longitude, chart.natal.mean_sun_longitude)) < 1e-8
    assert abs(_circular_error(chart.revolution.armc, chart.natal.armc + 88.8)) < 1e-6
    assert chart.natal.ascendant == chart.natal.house_cusps[0]
    assert chart.revolution.ascendant == chart.revolution.house_cusps[0]
    assert chart.revolution.midheaven == chart.revolution.house_cusps[9]

    other_site = abu_mashar_annual_revolution(jd, 1, 51, 19.5)
    for first, second in ((chart.natal, other_site.natal), (chart.revolution, other_site.revolution)):
        assert first.jd_ut1 == second.jd_ut1
        assert [planet.longitude for planet in first.planets] == [planet.longitude for planet in second.planets]
        assert _circular_error(second.armc, first.armc) == pytest.approx(15.0)
        assert second.house_cusps != first.house_cusps

    # The facade computation has no reader dependency.
    engine = Moira(kernel_path=str(tmp_path / "missing.bsp"))
    assert not engine.is_kernel_available()
    assert engine.abu_mashar_annual_revolution(jd, 1, 51, 4.5) == chart


def test_epoch_meridian_and_completed_cycle_wrap():
    chart = abu_mashar_annual_revolution(EPOCH_JD_UT1, 12, 31, 30)
    sun = chart.natal.planets[0]
    lam = radians(sun.longitude)
    equatorial_ra = degrees(atan2(cos(radians(23 + 51 / 60 + 20 / 3600)) * sin(lam), cos(lam))) % 360
    assert chart.natal.armc == pytest.approx(equatorial_ra, abs=1e-10)
    assert chart.natal.mean_sun_longitude == 330.75
    assert abs(_circular_error(chart.revolution.mean_sun_longitude, 330.75)) < 1e-8
    assert chart.profection.house_from_natal_rising_sign == 1
    assert chart.year_of_life == 13


@pytest.mark.parametrize(
    ("ordinal", "return_asc", "year_lord", "profected_sign", "natal_longitude", "return_longitude",
     "house", "angularity", "is_exalted"),
    [
        (34, 348.0, "Venus", "Libra", 46 + 32 / 60, 351.5, 3, "cadent", True),
        (35, 110.0, "Mars", "Scorpio", 57 + 8 / 60, 322 + 22 / 60, 8, "succedent", False),
    ],
)
def test_bate_printed_figures_replay_profile_testimony(
    ordinal, return_asc, year_lord, profected_sign, natal_longitude, return_longitude,
    house, angularity, is_exalted,
):
    # Bate, Nativitas, pp. 140–142, 238–239, 252. Replay his printed inputs.
    natal_cusps = (252 + 20 / 60, 289.0, 329.0, 12.0, 34.0, 54.0,
                   73.0, 109.0, 149.0, 191.5, 214.0, 234.0)
    cusps = HouseCusps(system=HouseSystem.ALCABITIUS, cusps=natal_cusps,
                       asc=natal_cusps[0], mc=natal_cusps[9], armc=0.0)
    natal = _chart_from_positions(0.0, 0.0, 0.0, {year_lord: natal_longitude}, cusps)
    revolution = _chart_from_positions(0.0, 0.0, 0.0, {year_lord: return_longitude}, None)
    evidence = _profection(ordinal, natal, replace(revolution, ascendant=return_asc))
    assert evidence.sign == profected_sign
    assert evidence.lord_of_year == year_lord
    assert evidence.return_placement.in_exaltation is is_exalted
    assert evidence.natal_placement.in_domicile is (year_lord == "Venus")
    overlay = _overlay(return_asc, cusps)
    assert overlay.natal_house == house
    assert overlay.angularity.value == angularity


def test_missing_house_geometry_retains_both_planet_sets():
    chart = abu_mashar_annual_revolution(EPOCH_JD_UT1, 1, 90, 30)
    for figure in (chart.natal, chart.revolution):
        assert figure.house_cusps is None
        assert figure.house_unavailable_reason
        assert len(figure.planets) == 7
        assert all(planet.house is None for planet in figure.planets)
    assert chart.profection is None
    assert chart.return_ascendant_ruler is None
    assert chart.return_ascendant_overlay is None


@pytest.mark.parametrize(
    "change",
    [
        {"ordinal": 0}, {"ordinal": True}, {"ordinal": 1.5},
        {"latitude": float("nan")}, {"latitude": 90.1}, {"longitude": float("inf")},
        {"birth_jd_ut1": EPOCH_JD_UT1 - 1}, {"ordinal": 10**100},
        {"birth_jd_ut1": 5_373_484.0, "ordinal": 1},
    ],
)
def test_rejects_invalid_or_unsupported_inputs(change):
    request = {"birth_jd_ut1": EPOCH_JD_UT1, "ordinal": 1, "latitude": 31, "longitude": 30}
    with pytest.raises(ValueError):
        abu_mashar_annual_revolution(**(request | change))

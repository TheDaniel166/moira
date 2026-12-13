"""Witness comparisons for the First Table and the Greek and Cairo replays."""

import json
from fractions import Fraction
from math import asin, degrees, radians, tan
from pathlib import Path

import pytest

from moira.coordinates import ecliptic_to_equatorial
from moira.historical_chart_reconstruction import (
    HistoricalEquatorialArc,
    HistoricalRisingTimeTable,
    HistoricalSeasonalHours,
    HistoricalSphericalGeometry,
    RisingTimeRow,
    reconstruct_ascendant_from_seasonal_hour,
    reconstruct_historical_ascendant,
    replay_cairo_table_of_life,
    replay_valens_l419,
    replay_valens_l431,
    valens_first_table_coefficient,
)

_FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "historical_chart_reconstruction"


def _minutes(degrees, minutes=0, seconds=0):
    return 60 * degrees + minutes + Fraction(seconds, 60)


@pytest.fixture
def fourth_climate():
    witness = json.loads((_FIXTURES / "fourth_climate.json").read_text(encoding="utf-8"))
    return {
        (sign, degree): RisingTimeRow(
            sign, degree, 60 * oa_deg + oa_min, 60 * hour_deg + hour_min, witness["witnesses"]["vatican"],
        )
        for sign, degree, oa_deg, oa_min, hour_deg, hour_min in witness["vatican_rows"]
    }


def test_first_table_matches_the_transcribed_coefficients_and_preserves_variants():
    columns = (_FIXTURES / "kroll-first-table-columns.txt").read_text(encoding="utf-8").splitlines()
    differences = []
    seen = set()
    for column in columns:
        if column.startswith("#"):
            continue
        sign, *values = column.replace("|", "").split()
        assert len(values) == 30
        for degree, value in enumerate(values, 1):
            assert (sign, degree) not in seen
            seen.add((sign, degree))
            computed = valens_first_table_coefficient(sign, degree)
            if computed != int(value):
                differences.append((sign, degree, int(value), computed))
    assert len(seen) == 360
    assert differences == [("Libra", 11, 9, 4), ("Aries", 15, 3, 6)]


def test_handy_tables_witnesses_agree_on_the_l419_and_l431_rows():
    witness = json.loads((_FIXTURES / "fourth_climate.json").read_text(encoding="utf-8"))
    vatican = {tuple(row[:2]): row[2:] for row in witness["vatican_rows"]}
    halma = {tuple(row[:2]): row[2:] for row in witness["halma_french_rows"]}
    assert set(vatican) == set(halma)
    assert {key for key in vatican if vatican[key] != halma[key]} == {("Cancer", 8)}
    assert vatican["Cancer", 8] == [80, 15, 18, 5]
    assert halma["Cancer", 8] == [80, 15, 14, 5]


def test_l419_keeps_the_printed_and_handy_tables_ascensions_distinct(fourth_climate):
    result = replay_valens_l419()
    literal = result.printed_anchor_replay
    correction = result.handy_tables_replay
    assert literal.anchor.oblique_ascension_arcminutes == _minutes(75, 7)
    assert correction.anchor == fourth_climate["Cancer", 7]
    assert literal.elapsed_seasonal_hours == correction.elapsed_seasonal_hours == Fraction(1, 2)
    assert literal.elapsed_arcminutes == correction.elapsed_arcminutes == _minutes(9, 2, 30)
    assert literal.oblique_ascension_arcminutes == _minutes(84, 9, 30)
    assert correction.oblique_ascension_arcminutes == _minutes(88, 9, 30)
    assert (literal.lower_row, literal.upper_row) == (fourth_climate["Cancer", 11], fourth_climate["Cancer", 12])
    assert (correction.lower_row, correction.upper_row) == (
        fourth_climate["Cancer", 14], fourth_climate["Cancer", 15],
    )
    assert result.reported_oblique_ascension_arcminutes == _minutes(88)
    assert result.reported_ascendant_row == fourth_climate["Cancer", 14]
    assert result.coefficient == 10
    assert result.local_diurnal_arcminutes == _minutes(216)
    assert result.historical_table_years == Fraction(36)


def test_l431_night_replays_use_the_opposite_solar_degree(fourth_climate):
    result = replay_valens_l431()
    printed = result.printed_hour_replay
    night = result.handy_tables_replay
    assert night.anchor == fourth_climate["Cancer", 19]
    assert (printed.anchor.sign, printed.anchor.degree) == ("Cancer", 19)
    assert printed.anchor.source == result.source
    assert printed.anchor.oblique_ascension_arcminutes == night.anchor.oblique_ascension_arcminutes == _minutes(93, 7)
    assert printed.anchor.seasonal_hour_arcminutes == _minutes(17, 53)
    assert night.anchor.seasonal_hour_arcminutes == _minutes(17, 55)
    assert printed.elapsed_seasonal_hours == night.elapsed_seasonal_hours == Fraction(7, 3)
    assert printed.elapsed_arcminutes == _minutes(41, 43, 40)
    assert printed.oblique_ascension_arcminutes == _minutes(134, 50, 40)
    assert (printed.lower_row, printed.upper_row) == (fourth_climate["Leo", 22], fourth_climate["Leo", 23])
    assert night.elapsed_arcminutes == _minutes(41, 48, 20)
    assert night.oblique_ascension_arcminutes == _minutes(134, 55, 20)
    assert (night.lower_row, night.upper_row) == (fourth_climate["Leo", 23], fourth_climate["Leo", 24])


def test_l431_keeps_the_reported_arithmetic_and_first_table_result(fourth_climate):
    result = replay_valens_l431()
    assert result.reported_initial_seasonal_hours == 3
    assert result.reported_night_arcminutes == _minutes(215)
    assert result.reported_elapsed_arcminutes == _minutes(41, 48)
    assert result.kroll_apparatus_elapsed_arcminutes == _minutes(41, 42)
    assert result.reported_oblique_ascension_arcminutes == _minutes(134, 55)
    assert result.reported_ascendant_row == fourth_climate["Leo", 23]
    assert result.reported_ascendant_row.oblique_ascension_arcminutes == result.reported_oblique_ascension_arcminutes
    assert result.reported_ascendant_row.seasonal_hour_arcminutes == _minutes(16, 45)
    assert result.coefficient == 22
    assert result.local_diurnal_arcminutes == _minutes(201)
    assert result.historical_table_years == Fraction(737, 10)


def test_cairo_preserves_the_documentary_chain_and_the_spherical_ascendant():
    case = replay_cairo_table_of_life()
    assert "mīqāt 1108, f. 20v" in case.source
    assert case.reported_date == "Wednesday, 29 Shawwāl 1006 AH"
    assert case.reported_sunrise_oblique_ascension_arcminutes == _minutes(57, 50)
    assert case.reported_elapsed_arcminutes == _minutes(63, 13)
    assert case.reported_birth_oblique_ascension_arcminutes == _minutes(121, 3)
    assert case.recomputed_birth_oblique_ascension_arcminutes == _minutes(121, 3)
    assert case.reported_ascendant_longitude_arcminutes == _minutes(129, 20)
    assert case.geographic_latitude_deg == 30.0
    assert case.obliquity_arcminutes == _minutes(23, 35)
    assert case.armc_deg == pytest.approx(31.05, rel=0, abs=1e-12)
    assert round(case.recomputed_ascendant_longitude_deg * 60) == _minutes(129, 24)
    assert case.ascendant_difference_arcminutes == pytest.approx(3.95, rel=0, abs=0.01)

    # Independent forward oblique ascension of the computed horizon point.
    ra, dec = ecliptic_to_equatorial(case.recomputed_ascendant_longitude_deg, 0.0, 23 + 35 / 60)
    ascensional_difference = degrees(asin(tan(radians(30)) * tan(radians(dec))))
    assert (ra - ascensional_difference) % 360 == pytest.approx(121.05, rel=0, abs=1e-10)


def test_cairo_uses_the_arabic_table_row_and_reported_diurnal_arc():
    case = replay_cairo_table_of_life()
    assert (case.table_sign, case.table_degree) == ("Leo", 9)
    assert case.coefficient == 30
    assert case.reported_diurnal_arcminutes == _minutes(201, 44)
    assert case.historical_table_years == Fraction(1513, 15)


def test_inverse_lookup_wraps_and_requires_adjacent_rows():
    last = RisingTimeRow("Pisces", 30, 21600, 900, "test seam")
    first = RisingTimeRow("Aries", 1, 37, 903, "test seam")
    third = RisingTimeRow("Aries", 3, 111, 909, "test seam")
    exact = reconstruct_ascendant_from_seasonal_hour(last, 0, (last, first))
    assert exact.oblique_ascension_arcminutes == 0
    assert exact.lower_row == exact.upper_row == last
    wrapped = reconstruct_ascendant_from_seasonal_hour(last, Fraction(1, 60), (first, last))
    assert wrapped.oblique_ascension_arcminutes == 15
    assert (wrapped.lower_row, wrapped.upper_row) == (last, first)
    missing = reconstruct_ascendant_from_seasonal_hour(last, Fraction(1, 60), (last, third))
    assert missing.lower_row is missing.upper_row is None


def test_rhetorius_l428_replays_from_the_source_time_in_two_models():
    source = "Rhetorius, CCAG VIII.1, p. 221 (L428)"
    pisces_source = "BAV, Vat. gr. 1291, f. 33v, fifth climate"
    taurus_source = "BAV, Vat. gr. 1291, f. 32r, fifth climate"
    anchor = RisingTimeRow("Pisces", 14, 350 * 60 + 53, 14 * 60 + 5, pisces_source)
    lower = RisingTimeRow("Taurus", 22, 32 * 60 + 37, 17 * 60 + 49, taurus_source)
    upper = RisingTimeRow("Taurus", 23, 33 * 60 + 23, 17 * 60 + 51, taurus_source)
    table = HistoricalRisingTimeTable("Handy Tables, fifth climate", taurus_source, (lower, upper))
    sphere = HistoricalSphericalGeometry(
        "Ptolemy, Almagest II.6 (fifth climate) and I.12 (obliquity)",
        40 + 56 / 60,
        23 + 51 / 60 + 20 / 3600,
    )
    observation = HistoricalSeasonalHours(
        source, "night", 3, anchor_row=anchor, solar_longitude_deg=Fraction(164 * 60 + 19, 60),
    )
    recorded = _minutes(55, 16)

    tabular = reconstruct_historical_ascendant(observation, table, recorded_ascendant_longitude_arcminutes=recorded)
    assert tabular.observation is observation
    assert tabular.model is table
    assert tabular.recorded_ascendant_longitude_arcminutes == recorded
    assert tabular.anchor_oblique_ascension_arcminutes == _minutes(350, 53)
    assert tabular.seasonal_hour_arcminutes == _minutes(14, 5)
    assert tabular.elapsed_arcminutes == _minutes(42, 15)
    assert tabular.oblique_ascension_arcminutes == _minutes(33, 8)
    assert tabular.status == "bracketed"
    assert (tabular.lower_row, tabular.upper_row) == (lower, upper)
    assert tabular.recomputed_ascendant_longitude_deg is None

    spherical = reconstruct_historical_ascendant(observation, sphere, recorded_ascendant_longitude_arcminutes=recorded)
    assert spherical.observation is observation
    assert spherical.model is sphere
    assert spherical.recorded_ascendant_longitude_arcminutes == recorded
    assert spherical.status == "spherical"
    assert spherical.lower_row is spherical.upper_row is None
    assert spherical.recomputed_ascendant_longitude_deg is not None
    assert round(spherical.recomputed_ascendant_longitude_deg * 60) == _minutes(53, 3)

    # The anti-Sun is rising at sunset. The returned Ascendant must be rising
    # at the sidereal angle a quarter of its diurnal arc later.
    ra, dec = ecliptic_to_equatorial(344 + 19 / 60, 0.0, sphere.obliquity_deg)
    horizon_hour_angle = 90 + degrees(asin(tan(radians(sphere.latitude_deg)) * tan(radians(dec))))
    sunset_armc = ra - horizon_hour_angle
    assert spherical.armc_deg == pytest.approx((sunset_armc + horizon_hour_angle / 2) % 360, abs=1e-10, rel=0)
    ra, dec = ecliptic_to_equatorial(spherical.recomputed_ascendant_longitude_deg, 0.0, sphere.obliquity_deg)
    ascensional_difference = degrees(asin(tan(radians(sphere.latitude_deg)) * tan(radians(dec))))
    assert spherical.oblique_ascension_arcminutes / 60 == pytest.approx(
        (ra - ascensional_difference) % 360, abs=1e-10, rel=0,
    )


def test_historical_equatorial_arc_preserves_exact_rows_and_table_gaps():
    last = RisingTimeRow("Pisces", 30, 21600, 900, "equinox row")
    third = RisingTimeRow("Aries", 3, 111, 909, "third degree row")
    table = HistoricalRisingTimeTable("Sparse table", "test witness", (last, third))
    observation = HistoricalEquatorialArc("recorded sunset", "night", Fraction(43199, 2), Fraction(1, 2))

    exact = reconstruct_historical_ascendant(observation, table)
    assert exact.status == "exact_row"
    assert exact.recomputed_ascendant_longitude_deg == 0
    assert exact.oblique_ascension_arcminutes == 0
    assert exact.lower_row is exact.upper_row is last
    assert exact.seasonal_hour_arcminutes is None
    assert exact.armc_deg is None

    across_gap = HistoricalEquatorialArc("recorded sunset", "night", 21600, Fraction(1, 2))
    missing = reconstruct_historical_ascendant(across_gap, table)
    assert missing.status == "outside_table_coverage"
    assert missing.oblique_ascension_arcminutes == Fraction(1, 2)
    assert missing.lower_row is missing.upper_row is None
    assert missing.recomputed_ascendant_longitude_deg is None


def test_spherical_seasonal_day_starts_at_the_sun_and_ends_at_the_night_anchor():
    model = HistoricalSphericalGeometry("test geometry", 44, 23.5)
    sunrise = HistoricalSeasonalHours("test sunrise", "day", 0, solar_longitude_deg=90)
    sunset = HistoricalSeasonalHours("test sunset", "night", 0, solar_longitude_deg=90)
    last_day_hour = HistoricalSeasonalHours("test day interval", "day", 12, solar_longitude_deg=90)

    day_start = reconstruct_historical_ascendant(sunrise, model)
    night_start = reconstruct_historical_ascendant(sunset, model)
    day_end = reconstruct_historical_ascendant(last_day_hour, model)

    assert day_start.recomputed_ascendant_longitude_deg == pytest.approx(90, abs=1e-10, rel=0)
    assert night_start.recomputed_ascendant_longitude_deg == pytest.approx(270, abs=1e-10, rel=0)
    assert day_end.recomputed_ascendant_longitude_deg == pytest.approx(270, abs=1e-10, rel=0)
    assert day_start.seasonal_hour_arcminutes + night_start.seasonal_hour_arcminutes == pytest.approx(1800)


@pytest.mark.parametrize("value", [True, False])
def test_boolean_inputs_cannot_stand_for_historical_angles(value):
    with pytest.raises(TypeError, match="latitude"):
        HistoricalSphericalGeometry("test geometry", value, 24)
    with pytest.raises(TypeError, match="obliquity"):
        HistoricalSphericalGeometry("test geometry", 30, value)
    with pytest.raises(TypeError, match="solar longitude"):
        HistoricalSeasonalHours("test time", "night", 3, solar_longitude_deg=value)


def test_historical_models_require_sourced_rows():
    with pytest.raises(TypeError, match="RisingTimeRow"):
        HistoricalRisingTimeTable("test table", "folio", (None,))
    with pytest.raises(TypeError, match="RisingTimeRow"):
        HistoricalSeasonalHours("test time", "day", 2, anchor_row=42)
    with pytest.raises(ValueError, match="source locator"):
        HistoricalEquatorialArc(None, "day", 0, 0)


def test_spherical_replay_refuses_missing_horizon_crossings_and_coincident_planes():
    polar_day = HistoricalSeasonalHours("test summer solstice", "day", 1, solar_longitude_deg=90)
    with pytest.raises(ValueError, match="require sunrise and sunset"):
        reconstruct_historical_ascendant(polar_day, HistoricalSphericalGeometry("test geometry", 70, 24))

    coincident = HistoricalEquatorialArc("test horizon", "day", 0, 0)
    with pytest.raises(ValueError, match="unique rising ecliptic intersection"):
        reconstruct_historical_ascendant(coincident, HistoricalSphericalGeometry("test geometry", 66, 24))


@pytest.mark.parametrize("degree", [0, 31, 14.5, True])
def test_first_table_requires_an_explicit_integral_source_row(degree):
    with pytest.raises(ValueError, match="degrees must be integers"):
        valens_first_table_coefficient("Cancer", degree)

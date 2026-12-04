"""Original-paper replays and calendar checks for Witte's progressive year."""

from math import inf, nextafter, remainder
from types import SimpleNamespace

import pytest

from moira import UranianProgressiveYearChart, uranian_progressive_year_horoscope
from moira import uranian_progressive_year as progressive_year
from moira.julian import calendar_from_jd, julian_day
from moira.planets import planet_at

_STOCKHOLM = (59 + 20 / 60, 18 + 4 / 60)
_STRINDBERG = julian_day(1849, 1, 22, 8 - _STOCKHOLM[1] / 15)


def _longitude(factors, name):
    return next(item.longitude_deg for item in factors if item.name == name)


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_wittes_strindberg_progressive_year_and_event(moira_engine):
    # Das Erdhoroskop, p. 205, gives 08:00 in Stockholm. The year paper
    # uses the death date without an hour, so sample its transits at noon.
    target = julian_day(1912, 5, 14, 12)
    result = moira_engine.uranian_progressive_year_horoscope(
        _STRINDBERG, 1912, *_STOCKHOLM, target_jd_ut1=target, factors=("Mars", "Saturn"),
    )
    assert isinstance(result, UranianProgressiveYearChart)
    assert calendar_from_jd(result.start_jd_ut1)[:3] == (1911, 12, 22)
    assert calendar_from_jd(result.end_jd_ut1)[:3] == (1912, 12, 22)
    assert result.natal_sun_deg == pytest.approx(302 + 13 / 60, abs=0.01, rel=0)

    opening = result.opening
    assert opening.target_jd_ut1 == result.start_jd_ut1
    assert _longitude(opening.transiting, "Sun") == 270
    assert _longitude(opening.progressed, "Sun") == pytest.approx(5 + 26 / 60, abs=0.012, rel=0)
    assert opening.solar_arc_deg == pytest.approx(63 + 13 / 60, abs=0.012, rel=0)

    # The printed natal MC differs from the modern 08:00 local-mean-time MC.
    printed_natal_mc = 242 + 50 / 60
    printed_shortcut = 273 + 50 / 60
    assert result.natal_mc_deg - printed_natal_mc == pytest.approx(0.697, abs=0.015, rel=0)
    assert opening.solar_shortcut_mc_deg - printed_shortcut == pytest.approx(0.704, abs=0.02, rel=0)
    assert opening.progressed_mc_deg == pytest.approx(273.2103, abs=0.015, rel=0)

    reference = result.greenwich_noon
    assert reference is not None
    assert reference.target_jd_ut1 == julian_day(1912, 4, 11, 12)
    assert reference.progressed_jd_ut1 == julian_day(1849, 3, 26, 12)
    assert _longitude(reference.progressed, "Sun") == pytest.approx(5 + 44 / 60, abs=0.02, rel=0)
    assert _longitude(reference.progressed, "Moon") == pytest.approx(31 + 22 / 60, abs=0.025, rel=0)

    event = result.event
    assert event is not None
    assert event.target_jd_ut1 == target
    assert (event.progressed_jd_ut1 - julian_day(1849, 3, 26, 14 + 8 / 60)) * 1440 == pytest.approx(0, abs=5)
    assert _longitude(event.progressed, "Sun") == pytest.approx(5 + 50 / 60, abs=0.02, rel=0)
    assert _longitude(event.progressed, "Moon") == pytest.approx(32 + 40 / 60, abs=0.04, rel=0)
    assert _longitude(event.transiting, "Sun") == pytest.approx(53 + 18 / 60, abs=0.01, rel=0)
    assert event.progressed_mc_deg == pytest.approx(57 + 22 / 60, abs=0.025, rel=0)
    assert event.transit_meridian_wheel.cusps_deg[9] == event.progressed_mc_deg
    assert event.transit_meridian_wheel.cusps_deg[3] == (event.progressed_mc_deg + 180) % 360
    assert event.earth_wheel.cusps_deg[3] == 270
    assert event.solar_wheel.cusps_deg[3] == _longitude(event.progressed, "Sun")
    assert {factor.name for factor in event.progressed} == {"Mars", "Saturn", "Sun", "Moon"}
    assert {p.factor: p.longitude_deg for p in event.transit_meridian_wheel.placements} == {
        factor.name: factor.longitude_deg for factor in event.transiting
    }

    to_capricorn, to_sun = event.solar_projections
    for to_earth, to_solar in zip(to_capricorn.points, to_sun.points, strict=True):
        assert to_earth.factor == to_solar.factor
        assert remainder(to_capricorn.rotation_deg + to_sun.rotation_deg, 360) == pytest.approx(0, abs=1e-12)
        assert (to_earth.projected_longitude_deg + to_earth.mirror_longitude_deg) % 360 == pytest.approx(180)
        assert (to_solar.projected_longitude_deg + to_solar.mirror_longitude_deg) % 360 == pytest.approx(180)
    assert next(point for point in to_capricorn.points if point.factor == "Sun").projected_longitude_deg == 270


def test_wittes_printed_annual_solar_shortcut_and_sidereal_constant():
    # The original page 39 arithmetic with Witte's own radix.
    mc = progressive_year._solar_shortcut_mc(242 + 50 / 60, 302 + 13 / 60, 63 + 13 / 60, 270)
    assert mc == pytest.approx(273 + 50 / 60, abs=1e-12, rel=0)
    # Berechnung einer Konstante, pp. 183–184. 14h34 on the
    # astronomical Jan 13 starts at noon, so this is civil Jan 14.
    birth = julian_day(1870, 1, 14, 2 + 34 / 60)
    printed_seconds = 4 * 3600 + 58 * 60 + 34
    assert progressive_year._progressive_year_constant(birth) * 240 == pytest.approx(printed_seconds, abs=5, rel=0)


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_wittes_1870_source_replays_the_ephemeris_date_and_clock(moira_engine):
    # Pp. 183–184 name astronomical January 13 at 14h34m Greenwich.
    birth_noon = julian_day(1870, 1, 13, 12)
    birth = birth_noon + (14 + 34 / 60) / 24
    chart = moira_engine.uranian_progressive_year_horoscope(
        birth, 1895, 53.55, 10, target_jd_ut1=julian_day(1895, 12, 18, 12), factors=(),
        birth_table_noon_jd_ut1=birth_noon,
    )
    assert chart.event is not None
    worked_noon = birth_noon + 25
    expected = worked_noon + (12 + 49 / 60 + 1 / 3600) / 24
    assert calendar_from_jd(expected)[:3] == (1870, 2, 8)
    assert (chart.event.progressed_jd_ut1 - expected) * 86400 == pytest.approx(0, abs=5)
    # The entries in Witte's sidereal sum give 10h40m44s after reduction.
    assert chart.event.progressed_armc_deg * 240 == pytest.approx(10 * 3600 + 40 * 60 + 44, abs=5, rel=0)


@pytest.mark.parametrize("hour", [0, 12])
def test_sidereal_constant_has_no_jump_across_civil_midnight_or_greenwich_noon(hour):
    boundary = julian_day(1900, 6, 1, hour)
    before, at, after = (
        progressive_year._progressive_year_constant(epoch)
        for epoch in (nextafter(boundary, -inf), boundary, nextafter(boundary, inf))
    )
    assert remainder(before - at, 360) == pytest.approx(0, abs=1e-6, rel=0)
    assert remainder(after - at, 360) == pytest.approx(0, abs=1e-6, rel=0)


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_event_epoch_and_meridian_are_continuous_at_natal_noon(moira_engine):
    noon = julian_day(1900, 6, 1, 12)
    target = julian_day(1926, 5, 14, 12)
    first, middle, last = (
        moira_engine.uranian_progressive_year_horoscope(
            birth, 1926, 53.55, 10, target_jd_ut1=target, factors=(),
        ).event
        for birth in (nextafter(noon, -inf), noon, nextafter(noon, inf))
    )
    assert first is not None and middle is not None and last is not None
    for side in (first, last):
        assert (side.progressed_jd_ut1 - middle.progressed_jd_ut1) * 86400 == pytest.approx(0, abs=0.001)
        assert remainder(side.progressed_mc_deg - middle.progressed_mc_deg, 360) == pytest.approx(0, abs=1e-5)


def test_leap_day_uses_a_sidereal_interpolation_on_a_common_reference_year():
    constant = 257.0
    dates = (julian_day(1912, 2, 28), julian_day(1912, 2, 29), julian_day(1912, 3, 1))
    a, b, c = (progressive_year._noon_clock(date, 1849, constant) for date in dates)
    assert (b - a) % 1 == pytest.approx((c - b) % 1, abs=1e-12, rel=0)
    assert 0 < (b - a) % 1 < 0.003


@pytest.mark.requires_ephemeris(content_identity="DE441")
@pytest.mark.parametrize("year", [1912, 2025])
def test_ingress_owns_first_crossed_sample_and_excludes_next_ingress(moira_engine, year):
    reader = moira_engine._reader
    chart = uranian_progressive_year_horoscope(_STRINDBERG, year, *_STOCKHOLM, factors=(), reader=reader)
    assert chart.event is None
    for boundary in (chart.start_jd_ut1, chart.end_jd_ut1):
        assert planet_at("Sun", nextafter(boundary, -inf), reader=reader).longitude < 270
        assert planet_at("Sun", boundary, reader=reader).longitude >= 270
    next_chart = moira_engine.uranian_progressive_year_horoscope(_STRINDBERG, year + 1, *_STOCKHOLM, factors=())
    assert chart.end_jd_ut1 == next_chart.start_jd_ut1
    opening = moira_engine.uranian_progressive_year_horoscope(
        _STRINDBERG, year, *_STOCKHOLM, target_jd_ut1=chart.start_jd_ut1, factors=(),
    )
    assert opening.event == opening.opening
    last = moira_engine.uranian_progressive_year_horoscope(
        _STRINDBERG, year, *_STOCKHOLM, target_jd_ut1=nextafter(chart.end_jd_ut1, -inf), factors=(),
    ).event
    assert last is not None and _longitude(last.transiting, "Sun") < 270
    for outside in (nextafter(chart.start_jd_ut1, -inf), chart.end_jd_ut1):
        with pytest.raises(ValueError, match="half-open"):
            moira_engine.uranian_progressive_year_horoscope(
                _STRINDBERG, year, *_STOCKHOLM, target_jd_ut1=outside, factors=(),
            )


def test_capricorn_boundary_owns_the_first_of_equal_longitude_samples(monkeypatch):
    first = julian_day(1911, 12, 22, 12)
    collapsed = nextafter(first, inf)
    crossing = SimpleNamespace(
        bracket_start_jd_ut=collapsed, bracket_end_jd_ut=collapsed, search_start_jd_ut=first - 1,
    )
    monkeypatch.setattr(progressive_year, "_december_capricorn_crossing", lambda year, sun: crossing)

    def longitude(epoch):
        return 269.99999 if epoch < first else 270

    assert progressive_year._first_capricorn_epoch(1911, longitude) == first


@pytest.mark.requires_ephemeris(content_identity="DE441")
@pytest.mark.parametrize("year", [1912, 1913])
def test_first_year_opening_at_birth_uses_the_exact_radix(moira_engine, year):
    initial = moira_engine.uranian_progressive_year_horoscope(_STRINDBERG, year, *_STOCKHOLM, factors=())
    birth = initial.start_jd_ut1
    for natal in (nextafter(birth, -inf), birth):
        chart = moira_engine.uranian_progressive_year_horoscope(
            natal, year, *_STOCKHOLM, factors=(), target_jd_ut1=birth,
        )
        assert chart.opening.progressed_jd_ut1 >= natal
        if natal == birth:
            assert chart.event == chart.opening
            assert chart.opening.progressed_jd_ut1 == birth
            assert chart.opening.progressed_mc_deg == chart.natal_mc_deg
            assert chart.opening.solar_arc_deg == 0
    with pytest.raises(ValueError, match="opening ingress"):
        moira_engine.uranian_progressive_year_horoscope(nextafter(birth, inf), year, *_STOCKHOLM, factors=())


@pytest.mark.parametrize("table_noon", [True, julian_day(1849, 1, 22), julian_day(1849, 1, 24, 12)])
def test_invalid_birth_table_noon_is_rejected_without_a_reader(monkeypatch, table_noon):
    def unexpected_reader():
        pytest.fail("Invalid input requested an ephemeris")

    monkeypatch.setattr(progressive_year, "get_reader", unexpected_reader)
    with pytest.raises(ValueError, match="birth table noon|Birth table noon"):
        uranian_progressive_year_horoscope(
            _STRINDBERG, 1912, *_STOCKHOLM, birth_table_noon_jd_ut1=table_noon,
        )


@pytest.mark.parametrize("birth, year, target", [
    (True, 1912, None), (_STRINDBERG, True, None), (_STRINDBERG, 1849, None), (_STRINDBERG, 1912, True),
])
def test_invalid_progressive_year_inputs_fail_before_opening_a_reader(monkeypatch, birth, year, target):
    def unexpected_reader():
        pytest.fail("Invalid input requested an ephemeris")

    monkeypatch.setattr(progressive_year, "get_reader", unexpected_reader)
    with pytest.raises(ValueError):
        uranian_progressive_year_horoscope(birth, year, *_STOCKHOLM, target_jd_ut1=target)

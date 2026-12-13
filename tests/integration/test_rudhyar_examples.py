"""Rudhyar source examples checked with the serving DE441 kernel."""

from dataclasses import replace
from fractions import Fraction
from math import inf, nextafter, remainder

import pytest

from moira import (
    Body,
    HouseSystem,
    RudhyarLunationPhase,
    julian_day,
    rudhyar_converse_lunation_cycle,
    rudhyar_lunation_type,
    rudhyar_prenatal_new_moon_chart,
    rudhyar_progressed_lunation_cycle,
    rudhyar_progressed_new_moon_chart,
    rudhyar_progressed_new_moon_directions,
    rudhyar_progressed_new_moon_directions_at,
)
from moira.houses import assign_house
from moira.planets import all_planets_at
from moira.transits import last_full_moon


def _dms(degrees: int, minutes: int, seconds: int = 0) -> float:
    return degrees + minutes / 60 + seconds / 3600


@pytest.mark.parametrize(
    ("date", "local_hour", "east_longitude", "sun", "moon", "phase"),
    [
        # Freud and Lincoln are Rudhyar's examples in Your Lunation Birthday.
        # Use the local mean times shown in the linked Khaldea chart redraws.
        ((1856, 5, 6), 18.5, _dms(18, 8), _dms(46, 19, 4), _dms(74, 31, 21),
         RudhyarLunationPhase.NEW_MOON),
        ((1809, 2, 12), 6.9, -_dms(85, 44), _dms(323, 27, 27), _dms(296, 59, 41),
         RudhyarLunationPhase.BALSAMIC),
    ],
)
def test_rudhyar_published_natal_type(date, local_hour, east_longitude, sun, moon, phase, planetary_reader):
    assert rudhyar_lunation_type(sun, moon).phase is phase
    epoch = julian_day(*date, local_hour - east_longitude / 15)
    planets = all_planets_at(epoch, bodies=(Body.SUN, Body.MOON), reader=planetary_reader)
    sun_deg, moon_deg = planets[Body.SUN].longitude, planets[Body.MOON].longitude
    actual = rudhyar_lunation_type(sun_deg, moon_deg)
    assert actual.phase is phase
    assert sun_deg == pytest.approx(sun, abs=1 / 60)
    assert moon_deg == pytest.approx(moon, abs=1 / 60)


def test_roosevelt_progressed_lunations_and_located_charts(planetary_reader):
    # The article gives the birth clock as approximately 8:45 p.m. Treat it as
    # EST for this replay and retain the article's Hyde Park locality separately.
    natal = julian_day(1882, 1, 31, 1.75)
    cycle = rudhyar_progressed_lunation_cycle(natal, 0, 60, reader=planetary_reader)
    first, second = (event for event in cycle.events if event.phase is RudhyarLunationPhase.NEW_MOON)
    assert len(cycle.events) == 16
    assert cycle.preceding_new_moon.age_years < 0
    assert {event.phase for event in cycle.events} == set(RudhyarLunationPhase)

    # Original article times have minute precision. The 2002 redraws specify EST
    # with seconds and give the conjunction longitudes to arcseconds.
    for event, published_minute, redraw_seconds, longitude in (
        (first, julian_day(1882, 2, 18, 2 + 50 / 60),
         julian_day(1882, 2, 18, 2 + 49 / 60 + 57 / 3600), _dms(329, 23, 34)),
        (second, julian_day(1882, 3, 19, 12 + 17 / 60),
         julian_day(1882, 3, 19, 12 + 17 / 60 + 37 / 3600), _dms(358, 48, 33)),
    ):
        assert abs(event.ephemeris_jd_ut1 - published_minute) * 86400 < 60
        assert abs(event.ephemeris_jd_ut1 - redraw_seconds) * 86400 < 3
        assert event.sun_longitude_deg == pytest.approx(longitude, abs=3 / 3600)
        assert abs(remainder(event.moon_longitude_deg - event.sun_longitude_deg, 360)) < 1e-7

    assert julian_day(1900, 2, 16) < first.life_jd_ut1 < julian_day(1900, 2, 17)
    assert julian_day(1929, 7, 10) < second.life_jd_ut1 < julian_day(1929, 7, 11)

    first_hyde, second_hyde = [
        rudhyar_progressed_new_moon_chart(
            event, 41.781, -73.933, house_system=HouseSystem.CAMPANUS, reader=planetary_reader,
        ).chart
        for event in (first, second)
    ]
    assert 180 <= first_hyde.houses.asc < 210  # Libra rising
    assert assign_house(first_hyde.planets[Body.SUN].longitude, first_hyde.houses).house == 5
    assert assign_house(first_hyde.planets[Body.MARS].longitude, first_hyde.houses).house == 9
    assert assign_house(first_hyde.planets[Body.PLUTO].longitude, first_hyde.houses).house == 8
    assert assign_house(first_hyde.planets[Body.URANUS].longitude, first_hyde.houses).house == 11
    assert 29 <= second_hyde.houses.asc < 30  # Last degree of Aries
    assert assign_house(second_hyde.planets[Body.SUN].longitude, second_hyde.houses).house == 12
    assert assign_house(second_hyde.planets[Body.URANUS].longitude, second_hyde.houses).house == 6
    for body in (Body.JUPITER, Body.SATURN, Body.NEPTUNE, Body.PLUTO):
        assert 30 <= second_hyde.planets[body].longitude < 60
        assert assign_house(second_hyde.planets[body].longitude, second_hyde.houses).house == 1

    # The later archive redraws label New Hyde Park and Campanus. The municipal
    # reference coordinates are approximate, so allow 1 arcminute for angles.
    for event, asc, mc in (
        (first, _dms(201, 11, 24), _dms(114, 50, 3)),
        (second, _dms(29, 43, 11), _dms(286, 16, 48)),
    ):
        relocated = rudhyar_progressed_new_moon_chart(
            event, 40.7351, -73.6879, house_system=HouseSystem.CAMPANUS, reader=planetary_reader,
        ).chart
        assert relocated.jd_ut == event.ephemeris_jd_ut1
        assert relocated.planets[Body.SUN].longitude == event.sun_longitude_deg
        assert relocated.houses.asc == pytest.approx(asc, abs=1 / 60)
        assert relocated.houses.mc == pytest.approx(mc, abs=1 / 60)


def test_progressed_and_prenatal_share_roosevelt_conjunction_cutoff(planetary_reader):
    natal = julian_day(1882, 1, 31, 1.75)
    timeline = rudhyar_progressed_lunation_cycle(natal, 0, 60, reader=planetary_reader)
    first, second = [event for event in timeline.events if event.target_elongation_deg == 0]
    lower, crossing = second.bracket_ut1
    assert nextafter(lower, inf) == crossing == second.ephemeris_jd_ut1
    at_crossing = rudhyar_progressed_lunation_cycle(crossing, 0, 0.01, reader=planetary_reader)
    (age_zero,) = at_crossing.events
    assert age_zero.age_years == 0.0
    assert age_zero.bracket_ut1 == second.bracket_ut1
    for reference, expected in (
        (lower, first),
        (crossing, first),
        (nextafter(crossing, inf), second),
    ):
        prenatal = rudhyar_prenatal_new_moon_chart(reference, reader=planetary_reader)
        truth = prenatal.conjunction.search_truth
        assert prenatal.conjunction.jd_ut == expected.ephemeris_jd_ut1 < reference
        assert (truth.bracket_start_jd_ut, truth.bracket_end_jd_ut) == expected.bracket_ut1


def test_roosevelt_monthly_directions_at_published_arcs(planetary_reader):
    natal = julian_day(1882, 1, 31, 1.75)
    cycle = rudhyar_progressed_lunation_cycle(natal, 0, 85, reader=planetary_reader)
    first, second, third = [event for event in cycle.events if event.target_elongation_deg == 0]
    chart_first, chart_second = [
        rudhyar_progressed_new_moon_chart(
            event, 41.781, -73.933, house_system=HouseSystem.CAMPANUS, reader=planetary_reader,
        )
        for event in (first, second)
    ]
    # Independent arithmetic from the printed minute longitudes. A 1959 life
    # date is approximate and differs from the DE441 anchor used by Moira.
    for chart, arc, printed_radix, printed_result, next_event in (
        (chart_first, 259, (329, 24), (228, 24), second),
        (chart_second, 40, (358, 48), (38, 48), third),
        (chart_second, 44, (358, 48), (42, 48), third),
    ):
        published_minutes = 60 * printed_radix[0] + printed_radix[1]
        assert (published_minutes + 60 * arc) % (360 * 60) == 60 * printed_result[0] + printed_result[1]
        directed = rudhyar_progressed_new_moon_directions(chart, arc)
        assert directed.lunation_longitude_deg == pytest.approx(_dms(*printed_result), abs=1 / 60)
        target = Fraction(chart.event.life_jd_ut1) + Fraction(arc, 12) * Fraction(cycle.time_key.tropical_year_days)
        dated = rudhyar_progressed_new_moon_directions_at(chart, cycle, target)
        assert dated.arc_deg == arc and dated.positions == directed.positions
        assert dated.next_new_moon == next_event
        assert dated.radix.chart.houses is chart.chart.houses

    longitudes = {
        point.body: point.longitude_deg for point in rudhyar_progressed_new_moon_directions(chart_first, 259).positions
    }
    assert longitudes[Body.URANUS] == pytest.approx(_dms(66, 15), abs=1 / 60)
    assert longitudes[Body.SATURN] == pytest.approx(_dms(296, 10), abs=1 / 60)
    mars = next(
        point for point in rudhyar_progressed_new_moon_directions(chart_second, 44).positions
        if point.body == Body.MARS
    )
    assert mars.longitude_deg == pytest.approx(_dms(140, 46), abs=1 / 60)
    assert assign_house(mars.longitude_deg, chart_second.chart.houses).house == 5


def test_rudhyars_two_published_converse_new_moons(planetary_reader):
    # Replay the 00:42 Paris LMT chart convention. The two phase roots are
    # stable against the alternative birth times and yield different life ages.
    natal = julian_day(1895, 3, 23, 42 / 60 - _dms(2, 22, 47) / 15)
    result = rudhyar_converse_lunation_cycle(natal, 0, 70, reader=planetary_reader)
    first, second = result.events
    for event, date, published_lon, approximate_age in (
        (first, (1895, 2, 24), _dms(335, 51), 26),
        (second, (1895, 1, 25), _dms(305, 43), 56),
    ):
        assert julian_day(*date) <= event.ephemeris_jd_ut1 < julian_day(*date) + 1
        assert event.sun_longitude_deg == pytest.approx(published_lon, abs=1 / 60)
        assert event.age_years == pytest.approx(approximate_age, abs=0.5)
        assert event.life_jd_ut1 == natal + event.age_years * result.time_key.tropical_year_days
        assert abs(event.residual_deg) < 1e-7
    assert second.ephemeris_jd_ut1 < first.ephemeris_jd_ut1 < natal
    assert first.life_jd_ut1 < second.life_jd_ut1
    prenatal = rudhyar_prenatal_new_moon_chart(natal, reader=planetary_reader)
    assert prenatal.conjunction.jd_ut == first.ephemeris_jd_ut1


def test_converse_scan_crosses_a_julian_day_spacing_boundary(planetary_reader):
    birth = float(2**21 + 40)
    whole = rudhyar_converse_lunation_cycle(birth, 0, 41, reader=planetary_reader)
    assert len(whole.events) == 2
    for cutoff in (40.3, 40.8):
        sliced = rudhyar_converse_lunation_cycle(birth, 0, cutoff, reader=planetary_reader)
        assert sliced.events == whole.events


def test_forward_age_and_directions_preserve_exact_windows_near_jd_zero(planetary_reader):
    birth = 0.1
    wide = rudhyar_progressed_lunation_cycle(birth, 0, 62, reader=planetary_reader)
    new = next(e for e in wide.events if e.phase is RudhyarLunationPhase.NEW_MOON)
    age = Fraction(new.ephemeris_jd_ut1) - Fraction(birth)
    epsilon = abs(age - Fraction(float(age))) / 2
    assert epsilon > 0
    before = rudhyar_progressed_lunation_cycle(birth, age - epsilon, age, reader=planetary_reader)
    after = rudhyar_progressed_lunation_cycle(birth, age, age + epsilon, reader=planetary_reader)
    assert before.events == ()
    assert after.events == (new,)
    assert after.start_age_years == new.age_years < after.end_age_years
    assert new.life_jd_ut1 == float(Fraction(birth) + age * Fraction(wide.time_key.tropical_year_days))
    lower, upper = new.bracket_ut1
    previous = all_planets_at(lower, bodies=(Body.SUN, Body.MOON), reader=planetary_reader)
    separation = remainder(previous[Body.MOON].longitude - previous[Body.SUN].longitude, 360.0)
    assert lower == nextafter(upper, -inf)
    assert separation < 0 < new.residual_deg
    false_root = replace(new, bracket_ut1=(upper, upper))
    with pytest.raises(ValueError, match="does not contain a New Moon"):
        rudhyar_progressed_new_moon_chart(false_root, 0, 0, reader=planetary_reader)
    chart = rudhyar_progressed_new_moon_chart(new, 0, 0, reader=planetary_reader)
    assert rudhyar_progressed_new_moon_directions_at(chart, wide, new.life_jd_ut1).arc_deg == 0


def test_converse_reports_exact_age_in_a_window_near_jd_zero(planetary_reader):
    birth = 0.1
    wide = rudhyar_converse_lunation_cycle(birth, 0, 40, reader=planetary_reader)
    (event,) = wide.events
    exact_age = Fraction(birth) - Fraction(event.ephemeris_jd_ut1)
    epsilon = abs(exact_age - Fraction(float(exact_age))) / 2
    assert epsilon > 0
    assert event.age_years == exact_age
    assert event.life_jd_ut1 == float(Fraction(birth) + exact_age * Fraction(wide.time_key.tropical_year_days))
    before = rudhyar_converse_lunation_cycle(birth, exact_age - epsilon, exact_age, reader=planetary_reader)
    after = rudhyar_converse_lunation_cycle(birth, exact_age, exact_age + epsilon, reader=planetary_reader)
    assert before.events == ()
    assert after.events == wide.events
    assert after.start_age_years <= after.events[0].age_years < after.end_age_years


def test_monthly_directions_preserve_exact_roosevelt_radix_cusp_ownership(planetary_reader):
    natal = julian_day(1882, 1, 31, 1.75)
    timeline = rudhyar_progressed_lunation_cycle(natal, 0, 20, reader=planetary_reader)
    new = next(event for event in timeline.events if event.phase is RudhyarLunationPhase.NEW_MOON)
    radix = rudhyar_progressed_new_moon_chart(
        new, 41.781, -73.933, house_system=HouseSystem.CAMPANUS, reader=planetary_reader,
    )
    epsilon = Fraction(1, 2**70)
    for house, cusp in enumerate(radix.chart.houses.cusps, 1):
        arc = (Fraction(cusp) - Fraction(new.sun_longitude_deg)) % 360
        for offset, owner in ((-epsilon, (house - 2) % 12 + 1), (0, house), (epsilon, house)):
            result = rudhyar_progressed_new_moon_directions(radix, arc + offset)
            sun = next(p for p in result.positions if p.body == Body.SUN)
            assert sun.radix_house == owner
            assert sun.longitude_deg == result.lunation_longitude_deg
            if offset < 0 and cusp > 0:
                assert sun.longitude_deg == nextafter(cusp, -inf)


def test_progressed_chart_checks_actual_conjunction_and_event_receipt(planetary_reader):
    natal = julian_day(1882, 1, 31, 1.75)
    timeline = rudhyar_progressed_lunation_cycle(natal, 0, 20, reader=planetary_reader)
    event = next(event for event in timeline.events if event.target_elongation_deg == 0)
    wrong_epoch = event.ephemeris_jd_ut1 + 14
    with pytest.raises(ValueError, match="chart epoch does not contain a New Moon"):
        rudhyar_progressed_new_moon_chart(
            replace(event, ephemeris_jd_ut1=wrong_epoch, bracket_ut1=(wrong_epoch, wrong_epoch)),
            41.781, -73.933, reader=planetary_reader,
        )
    with pytest.raises(ValueError, match="luminary positions or residual"):
        rudhyar_progressed_new_moon_chart(
            replace(event, residual_deg=1.0), 41.781, -73.933, reader=planetary_reader,
        )

    # A receipt from the original closest-endpoint policy may use the lower JD.
    lower, upper = event.bracket_ut1
    assert lower < upper
    planets = all_planets_at(lower, bodies=(Body.SUN, Body.MOON), reader=planetary_reader)
    sun, moon = planets[Body.SUN].longitude, planets[Body.MOON].longitude
    legacy_event = replace(
        event, ephemeris_jd_ut1=lower, age_years=lower - natal,
        life_jd_ut1=natal + (lower - natal) * timeline.time_key.tropical_year_days,
        sun_longitude_deg=sun, moon_longitude_deg=moon, residual_deg=remainder(moon - sun, 360),
    )
    assert rudhyar_progressed_new_moon_chart(
        legacy_event, 41.781, -73.933, reader=planetary_reader,
    ).chart.jd_ut == lower


@pytest.mark.parametrize(
    ("birth_date", "new_moon_date", "longitude"),
    [
        ((1872, 8, 15), (1872, 8, 4), _dms(132, 15)),  # Sri Aurobindo
        ((1847, 3, 3), (1847, 2, 15), _dms(326, 13)),  # Alexander Graham Bell
    ],
)
def test_published_prenatal_new_moons(birth_date, new_moon_date, longitude, planetary_reader):
    # Date-only noon proxy suffices to choose the same preceding conjunction
    # over the whole recorded birth day in both examples.
    natal = julian_day(*birth_date, 12)
    result = rudhyar_prenatal_new_moon_chart(natal, reader=planetary_reader)
    date_start = julian_day(*new_moon_date)
    assert date_start <= result.conjunction.jd_ut < date_start + 1
    if birth_date == (1847, 3, 3):
        assert result.conjunction.jd_ut < last_full_moon(natal, reader=planetary_reader) < natal
    assert result.conjunction_longitude_deg == pytest.approx(longitude, abs=1 / 60)
    assert result.cusp_longitudes_deg[0] == result.conjunction_longitude_deg
    assert all(
        (right - left) % 360 == pytest.approx(30, abs=1e-12)
        for left, right in zip(result.cusp_longitudes_deg, result.cusp_longitudes_deg[1:] + result.cusp_longitudes_deg[:1])
    )
    placements = {position.body: position for position in result.positions}
    assert placements[Body.SUN].house == placements[Body.MOON].house == 1
    assert abs(remainder(placements[Body.MOON].longitude_deg - result.conjunction_longitude_deg, 360)) < 1e-5


def test_bailey_prenatal_example_with_autobiographical_birth_year(planetary_reader):
    result = rudhyar_prenatal_new_moon_chart(julian_day(1880, 6, 16, 12), reader=planetary_reader)
    assert julian_day(1880, 6, 7) <= result.conjunction.jd_ut < julian_day(1880, 6, 8)
    published_longitude = _dms(77, 31)
    assert published_longitude - result.conjunction_longitude_deg == pytest.approx(
        _dms(0, 4, 22), abs=1 / 3600,
    )

"""Rudhyar source examples checked with the serving DE441 kernel."""

from dataclasses import replace
from math import inf, nextafter, remainder

import pytest

from moira import (
    Body,
    HouseSystem,
    RudhyarLunationPhase,
    julian_day,
    rudhyar_lunation_type,
    rudhyar_prenatal_new_moon_chart,
    rudhyar_progressed_lunation_cycle,
    rudhyar_progressed_new_moon_chart,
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

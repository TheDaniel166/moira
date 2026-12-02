"""Primary-source and boundary checks for the Huber destination workflows."""

from dataclasses import replace
from datetime import date, datetime, timezone

import pytest

from moira import Body, HouseSystem, huber_local_age_point, huber_local_horoscope
from moira.chart import ChartContext
from moira.houses import HouseCusps, HousePolicy


@pytest.fixture
def natal_without_planets():
    cusps = tuple(range(0, 360, 30))
    houses = HouseCusps(system=HouseSystem.KOCH, cusps=cusps, asc=0, mc=270, armc=270)
    return ChartContext(2451545.0, 2451545.001, 0, 0, houses=houses)


def test_local_frame_is_anchored_to_greenwich_and_clocks_open_at_their_ascendants(natal_without_planets):
    horoscope = huber_local_horoscope(natal_without_planets, 0, 0)
    assert horoscope.local.houses.mc == 0
    assert horoscope.local.houses.asc == 90
    assert horoscope.placements == horoscope.aspects == ()
    origin = huber_local_age_point(horoscope, 0, end_age=0)
    assert (origin.natal.longitude, origin.local.longitude) == (0, 90)
    assert origin.natal_events == origin.local_events == ()

    six = huber_local_age_point(horoscope, 6, start_age=6, end_age=7, birth_date=date(2000, 1, 1))
    assert (six.natal.house, six.local.house) == (2, 2)
    for events, expected_longitude in ((six.natal_events, 30), (six.local_events, horoscope.local.houses.cusps[1])):
        cusp, = (event for event in events if event.kind == "house_cusp")
        assert (cusp.age_years, cusp.event_date, cusp.longitude_deg) == (6, date(2006, 1, 1), expected_longitude)


def test_local_frame_requires_koch_without_fallback(natal_without_planets):
    with pytest.raises(ValueError, match="natal Koch house frame"):
        huber_local_horoscope(replace(natal_without_planets, houses=None), 0, 0)
    placidus = replace(natal_without_planets.houses, system=HouseSystem.PLACIDUS)
    with pytest.raises(ValueError, match="Koch house frame without fallback"):
        huber_local_horoscope(replace(natal_without_planets, houses=placidus), 0, 0)
    with pytest.raises(ValueError, match="critical latitude"):
        huber_local_horoscope(natal_without_planets, 80, 0)


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_local_horoscope_and_age_point_replay_bamberg_to_zurich(moira_engine):
    # Transformaciones pp. 170–174. The natal plate uses 03:15 CET in Bamberg.
    birth = datetime(1924, 5, 10, 2, 15, tzinfo=timezone.utc)
    natal = moira_engine.relocated_chart(
        birth, 49.8988, 10.9028, system=HouseSystem.KOCH, policy=HousePolicy.strict(),
    )
    horoscope = moira_engine.huber_local_horoscope(natal, 47.3769, 8.5417)
    assert horoscope.natal is natal
    assert horoscope.local.houses.mc == pytest.approx(8.5417)
    assert horoscope.local.houses.asc == pytest.approx(120, abs=1)
    placements = {placement.point: placement for placement in horoscope.placements}
    assert {name: (placements[name].natal_house, placements[name].local_house) for name in (
        Body.SUN, Body.MOON, Body.SATURN,
    )} == {Body.SUN: (2, 10), Body.MOON: (5, 12), Body.SATURN: (7, 4)}
    assert 0 < horoscope.local.houses.asc - placements[Body.MOON].zodiac_longitude_deg < 5
    assert placements[Body.SUN].zodiac_longitude_deg < horoscope.local.houses.cusps[10]
    assert any(link.body1 == Body.MOON and link.body2 == Body.SATURN and link.angle_deg == 90
               for link in horoscope.aspects)

    sample_date = date(1952, 9, 15)
    age = 28 + (sample_date - date(1952, 5, 10)).days / 365
    clock = moira_engine.huber_local_age_point(horoscope, age, start_age=28, end_age=41, birth_date=birth.date())
    assert clock.local.longitude == pytest.approx(266, abs=1)
    assert clock.natal.longitude == pytest.approx(135, abs=1)
    assert all(event.track == "natal" and 28 <= event.age_years < 41
               for event in (*clock.natal_events, *clock.local_events))

    def exact_contact(events, target, angle):
        contact, = (event for event in events if event.target == target and event.aspect_angle_deg == angle)
        return contact.event_date

    natal_neptune = exact_contact(clock.natal_events, Body.NEPTUNE, 0)
    assert (natal_neptune.year, natal_neptune.month) == (1953, 3)
    assert not any(event.target == Body.NEPTUNE and event.aspect_angle_deg == 0 for event in clock.local_events)
    local_mars = exact_contact(clock.local_events, Body.MARS, 0)
    # The book names the month of the event. The exact contact follows within two months.
    assert abs((local_mars - date(1962, 9, 15)).days) < 60

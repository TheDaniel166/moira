"""Source checks and geometric invariants for the Huber LifeClock."""

from dataclasses import replace
from datetime import date, datetime, timezone
from math import nextafter

import pytest

from moira import Body, HouseSystem, huber_lifeclock, huber_nodal_age_point, huber_temperament_age_point
from moira.coordinates import angular_distance
from moira.houses import HouseCusps
from moira.huber import age_point


def _koch(first_six):
    return HouseCusps(
        system=HouseSystem.KOCH,
        cusps=first_six + tuple((c + 180) % 360 for c in first_six),
        asc=first_six[0],
        mc=(first_six[3] + 180) % 360,
        armc=0,
    )


@pytest.fixture
def koch():
    return _koch((350, 32, 55, 85, 115, 145))


def test_natal_contacts_sign_ingresses_and_house_landmarks(koch):
    timeline = huber_lifeclock(koch, {Body.SUN: 10}, age_years=3)
    assert timeline.natal == age_point(3, koch)
    assert timeline.nodal is None
    assert timeline.temperament.house == 1
    events = [item for item in timeline.events if item.track == "natal"]
    contacts = [item for item in events if item.kind == "aspect"]
    assert {item.phase_deg for item in contacts} == set(range(0, 360, 30))
    assert len(contacts) == 12
    conjunction = next(item for item in contacts if item.aspect_angle_deg == 0)
    opposition = next(item for item in contacts if item.aspect_angle_deg == 180)
    assert conjunction.age_years == pytest.approx(20 / 7)
    assert opposition.age_years - conjunction.age_years == pytest.approx(36)
    for item in contacts:
        assert angular_distance(age_point(item.age_years, koch).longitude, item.longitude_deg) < 1e-12
    aries = next(item for item in events if item.entered_sign == "Aries")
    assert aries.age_years == pytest.approx(10 / 7)
    assert aries.house == 1
    assert sum(item.kind == "sign_ingress" for item in events) == 12
    assert sum(item.kind == "house_cusp" for item in events) == 12
    assert sum(item.kind == "balance_point" for item in events) == 12
    assert sum(item.kind == "low_point" for item in events) == 12


def test_house_motion_matches_hubers_printed_timing_table(koch):
    # El reloj de la vida p. 391. Row for a 42° house: annual advance 7°,
    # monthly advance 35′, balance 16°02′33″, and low point 25°57′27″.
    timeline = huber_lifeclock(koch, {}, end_age=6)
    assert angular_distance(koch.asc, age_point(1, koch).longitude) == 7
    assert angular_distance(koch.asc, age_point(1 / 12, koch).longitude) == pytest.approx(35 / 60)
    landmarks = {e.kind: e for e in timeline.events if e.track == "natal"}
    for kind, degrees, minutes, seconds in (("balance_point", 16, 2, 33), ("low_point", 25, 57, 27)):
        displacement = angular_distance(koch.asc, landmarks[kind].longitude_deg)
        expected = degrees + minutes / 60 + seconds / 3600
        assert displacement == pytest.approx(expected, abs=0.5 / 3600)


def test_michael_huber_mars_control():
    # "Rectification of the Birth Time", p. 9. The source uses a 20°
    # second house beginning at 24°35′ Cancer and an age four months
    # after the sixth birthday. It gives 25°42′ Cancer to the minute.
    second = 90 + 24 + 35 / 60
    houses = _koch((85, second, second + 20, 163, 205, 238))
    sample = huber_lifeclock(houses, {}, end_age=0, age_years=6 + 4 / 12).natal
    assert sample.house == 2
    assert sample.longitude == pytest.approx(90 + 25 + 42 / 60, abs=0.5 / 60)


def test_temperament_spiral_matches_transformaciones_plate_224a(koch):
    # Independently transcribed house/age labels from the spiral plate.
    expected = {0: 1, 6: 5, 12: 9, 18: 10, 24: 2, 30: 6,
                36: 7, 42: 11, 48: 3, 54: 4, 60: 8, 66: 12, 72: 1}
    timeline = huber_lifeclock(koch, {}, end_age=73)
    assert {e.age_years: e.house for e in timeline.events if e.track == "temperament"} == expected
    for age, house in expected.items():
        position = huber_temperament_age_point(age, koch)
        assert (position.house, position.longitude) == (house, koch.cusps[house - 1])
    assert huber_temperament_age_point(9, koch).longitude == pytest.approx(130)


def test_nodal_exact_crossings_and_oppositions(koch):
    # The book illustrates crossings at 14 and 50 in Houses 3 and 9
    # (Astrología del Nodo Lunar p. 175). A synthetic antipodal Koch frame
    # reproduces those ages for a north node at 135° by independent arithmetic.
    houses = _koch((0, 30, 55, 85, 120, 150))
    timeline = huber_lifeclock(houses, {Body.TRUE_NODE: 135}, end_age=90, age_years=14)
    assert (timeline.nodal.house, timeline.nodal.longitude) == (3, 65)
    assert timeline.nodal == huber_nodal_age_point(14, 135)
    crossing_events = [item for item in timeline.events if item.kind == "crossing"]
    assert [(e.age_years, e.house, e.crossing) for e in crossing_events] == [
        (14, 3, "K1"), (50, 9, "K2"), (86, 3, "K1"),
    ]
    opposition_events = [item for item in timeline.events if item.kind == "opposition"]
    assert opposition_events[1].age_years - opposition_events[0].age_years == pytest.approx(36)
    for item in crossing_events + opposition_events:
        expected = 0 if item.kind == "crossing" else 180
        assert angular_distance(item.longitude_deg, item.nodal_longitude_deg) == pytest.approx(expected)
    at_anchor = huber_lifeclock(koch, {Body.TRUE_NODE: koch.asc})
    assert [e.age_years for e in at_anchor.events if e.kind == "crossing"] == [0, 36]


def test_nodal_susanne_worked_example():
    # Astrología del Nodo Lunar, pp. 275–276. Cusp, true-node, and Uranus
    # longitudes are rounded readings from the radix graphic. The text puts
    # the second crossing in Cancer just beyond the Descendant, near Uranus.
    houses = _koch((290, 324, 8, 50, 65, 87))
    timeline = huber_lifeclock(houses, {Body.TRUE_NODE: 299, Body.URANUS: 113})
    k2 = next(item for item in timeline.events if item.crossing == "K2")
    assert k2.house == 7
    assert 110 < k2.longitude_deg < 116
    assert angular_distance(113, k2.longitude_deg) < 3
    nodal_opposition = next(
        item for item in timeline.events if item.track == "nodal"
        and item.target == "North Node" and item.aspect_angle_deg == 180
    )
    assert abs(k2.age_years - nodal_opposition.age_years) < 1.5


def test_nodal_reverse_sign_ingress_and_cusp_tie(koch):
    chart = huber_lifeclock(koch, {Body.TRUE_NODE: 9.1, Body.SUN: 339.1}, end_age=7)
    ingress = next(e for e in chart.events if e.track == "nodal" and e.kind == "sign_ingress")
    assert ingress.age_years == pytest.approx(1.82)
    assert ingress.entered_sign == "Pisces"
    contacts = [e for e in chart.events if e.track == "nodal" and e.target == "Sun"]
    assert (contacts[0].age_years, contacts[0].phase_deg) == (0, 330)
    conjunction = next(e for e in contacts if e.aspect_angle_deg == 0)
    assert (conjunction.age_years, conjunction.house, conjunction.aspect_angle_deg) == (6, 2, 0)


def test_civil_anniversaries_and_half_open_cycles(koch):
    chart = huber_lifeclock(koch, {}, start_age=6, end_age=12, birth_date=date(2000, 2, 29))
    natal_cusp, = [e for e in chart.events if e.kind == "house_cusp" and e.track == "natal"]
    assert (natal_cusp.age_years, natal_cusp.event_date) == (6, date(2006, 3, 1))
    assert chart.date_basis == "civil_birth_anniversaries"
    cycle = huber_lifeclock(koch, {Body.SUN: koch.asc}, start_age=72, end_age=73)
    at_birth_degrees = [e.age_years for e in cycle.events if e.aspect_angle_deg == 0]
    assert at_birth_degrees == [72]


@pytest.mark.parametrize("start_age", [0, 72, 144])
def test_lifeclock_rounding_keeps_pre_ascendant_contact_in_its_cycle(start_age):
    koch = _koch((0, 30, 60, 90, 120, 150))
    end_age = start_age + 72
    timeline = huber_lifeclock(
        koch, {Body.SUN: nextafter(360.0, 0.0)}, start_age=start_age,
        end_age=end_age, birth_date=date(1900, 1, 1),
    )
    contacts = [event for event in timeline.events if event.target == Body.SUN]
    assert len(contacts) == 12
    conjunction, = [event for event in contacts if event.aspect_angle_deg == 0]
    assert conjunction.age_years == nextafter(end_age, start_age)
    assert conjunction.house == 12
    assert conjunction.event_date == date(1900 + end_age - 1, 12, 31)


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_jung_table_with_de441_and_koch(moira_engine):
    # El reloj de la vida pp. 340–341 and plate 352A. Replay the authors'
    # 19:20 Kesswil birth as Bern Mean Time (18:50:14 on the UT proxy).
    # The text does not specify its ephemeris/rounding. Check the printed
    # event identities and separate bounds for the Sun and other dates.
    birth = datetime(1875, 7, 26, 18, 50, 14, tzinfo=timezone.utc)
    natal = moira_engine.chart(birth)
    houses = moira_engine.houses(birth, 47.594, 9.317, HouseSystem.KOCH)
    clock = moira_engine.huber_lifeclock(
        houses, natal.longitudes(), start_age=35, end_age=40, birth_date=birth.date(),
    )
    events = [e for e in clock.events if e.track == "natal"]
    witnesses = (
        (next(e for e in events if e.kind == "house_cusp"), date(1911, 7, 27), 2),
        (next(e for e in events if e.entered_sign == "Leo"), date(1911, 7, 26), 5),
        (next(e for e in events if e.target == Body.NEPTUNE and e.aspect_angle_deg == 90),
         date(1912, 1, 27), 5),
        (next(e for e in events if e.target == Body.SUN and e.aspect_angle_deg == 0),
         date(1912, 2, 27), 21),
        (next(e for e in events if e.target == Body.URANUS and e.aspect_angle_deg == 0),
         date(1914, 1, 11), 5),
    )
    for event, published, tolerance in witnesses:
        assert abs((event.event_date - published).days) <= tolerance


def test_exact_timeline_rejects_invalid_frames_and_bounds(koch):
    with pytest.raises(ValueError, match="Koch house frame without fallback"):
        huber_lifeclock(replace(koch, system=HouseSystem.PLACIDUS), {})
    with pytest.raises(ValueError, match="antipodal"):
        huber_lifeclock(replace(koch, cusps=(*koch.cusps[:11], 321)), {})
    with pytest.raises(ValueError, match="span may not exceed 144"):
        huber_lifeclock(koch, {}, end_age=145)
    with pytest.raises(ValueError, match="finite"):
        huber_nodal_age_point(float("nan"), 0)

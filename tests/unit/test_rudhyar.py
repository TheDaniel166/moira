"""Exercise Rudhyar's sector, epoch, and symbolic-wheel boundaries."""

from dataclasses import replace
from fractions import Fraction
from math import inf, nextafter
from types import SimpleNamespace

import pytest

import moira
from moira import Body, facade
from moira import rudhyar
from moira.cycles import SynodicPhase
from moira.progressions import ProgressionTimeKeyPolicy
from moira.rudhyar import (
    RudhyarLunationPhase,
    rudhyar_lunation_type,
    rudhyar_prenatal_new_moon_chart,
    rudhyar_progressed_lunation_cycle,
    rudhyar_progressed_new_moon_chart,
)

_NATAL = 2451545.0
_TYPES = tuple(RudhyarLunationPhase)


def test_public_exports():
    for name in rudhyar.__all__:
        expected = getattr(rudhyar, name)
        assert getattr(moira, name) is getattr(facade, name) is expected
        assert name in moira.__all__
        assert name in facade.__all__


@pytest.mark.parametrize("index", range(8))
def test_each_sector_starts_at_the_exact_boundary(index):
    boundary = 45 * index
    epsilon = Fraction(1, 2**70)
    below = rudhyar_lunation_type(350, 350 + boundary - epsilon)
    exact = rudhyar_lunation_type(350, 350 + boundary)
    after = rudhyar_lunation_type(350, 350 + boundary + epsilon)
    assert below.phase is _TYPES[index - 1]
    assert below.start_deg <= below.elongation_deg < below.end_deg
    assert exact.phase is after.phase is _TYPES[index]
    assert exact.elongation_deg == exact.start_deg == boundary
    assert exact.end_deg == boundary + 45


def test_lunation_types_are_distinct_from_centered_calendar_labels():
    assert rudhyar_lunation_type(0, 30).phase is RudhyarLunationPhase.NEW_MOON
    assert SynodicPhase.from_angle(30) is SynodicPhase.WAXING_CRESCENT
    assert rudhyar_lunation_type(360, -360).elongation_deg == 0.0
    assert rudhyar_lunation_type(30, 0).phase is RudhyarLunationPhase.BALSAMIC


@pytest.mark.parametrize("value", [True, False, "45", float("nan"), inf, -inf, 10**1000])
def test_lunation_type_rejects_invalid_longitudes(value):
    with pytest.raises(ValueError, match="finite number"):
        rudhyar_lunation_type(0, value)


@pytest.fixture
def synthetic_luminaries(monkeypatch):
    """Start at exact age-zero conjunction with a 30-day synodic period."""
    reader = object()

    def planets(jd, *, bodies, reader):
        assert tuple(bodies) == (Body.SUN, Body.MOON)
        return {
            Body.SUN: SimpleNamespace(longitude=350.0),
            Body.MOON: SimpleNamespace(longitude=(350.0 + 12 * (jd - _NATAL)) % 360.0),
        }

    monkeypatch.setattr(rudhyar, "all_planets_at", planets)
    return reader


def test_adjacent_progressed_ranges_own_exact_events_once(synthetic_luminaries):
    reader = synthetic_luminaries
    first = rudhyar_progressed_lunation_cycle(_NATAL, 0, 3.75, reader=reader)
    second = rudhyar_progressed_lunation_cycle(_NATAL, 3.75, 30, reader=reader)
    third = rudhyar_progressed_lunation_cycle(_NATAL, 30, 34, reader=reader)
    whole = rudhyar_progressed_lunation_cycle(_NATAL, 0, 34, reader=reader)
    assert first.preceding_new_moon is None
    assert second.preceding_new_moon == first.events[0]
    assert third.preceding_new_moon is None
    assert first.events + second.events + third.events == whole.events
    assert [event.age_years for event in whole.events] == [3.75 * index for index in range(10)]
    assert tuple(event.phase for event in first.events + second.events) == _TYPES
    for event in whole.events:
        assert event.ephemeris_jd_ut1 == _NATAL + event.age_years
        assert event.bracket_ut1 == (event.ephemeris_jd_ut1,) * 2
        assert event.residual_deg == 0


@pytest.mark.parametrize(
    ("rate", "sun", "age", "target"),
    [
        (10.792652260882107, 282.007353472235, 25, 315),
        (10.846692546366672, 281.01413959916505, 15, 315),
    ],
)
def test_phase_near_daily_sample_has_one_signed_bracket(monkeypatch, rate, sun, age, target):
    def moon_at(jd):
        return (sun + target + rate * (jd - _NATAL - age)) % 360

    def planets(jd, *, bodies, reader):
        return {
            Body.SUN: SimpleNamespace(longitude=sun),
            Body.MOON: SimpleNamespace(longitude=moon_at(jd)),
        }

    monkeypatch.setattr(rudhyar, "all_planets_at", planets)
    reader = object()
    cycle = rudhyar_progressed_lunation_cycle(_NATAL, age - 1, age + 1, reader=reader)
    (event,) = cycle.events
    assert event.target_elongation_deg == target
    lower, upper = event.bracket_ut1

    def exact_residual(jd):
        return (Fraction(moon_at(jd)) - Fraction(sun) - target + 180) % 360 - 180

    assert exact_residual(lower) < 0 < exact_residual(upper)
    assert nextafter(lower, inf) == upper == event.ephemeris_jd_ut1
    cutoff = event.age_years
    assert rudhyar_progressed_lunation_cycle(_NATAL, age - 1, cutoff, reader=reader).events == ()
    assert rudhyar_progressed_lunation_cycle(_NATAL, cutoff, age + 1, reader=reader).events == (event,)


def test_phase_refinement_reaches_adjacent_jds_close_to_zero(monkeypatch):
    cut = 2.0**-40
    slope = 12.0
    sun = 1e-30

    def planets(jd, *, bodies, reader):
        delta = slope * (jd - cut)
        return {
            Body.SUN: SimpleNamespace(longitude=sun),
            Body.MOON: SimpleNamespace(longitude=delta % 360),
        }

    monkeypatch.setattr(rudhyar, "all_planets_at", planets)
    cycle = rudhyar_progressed_lunation_cycle(0, 0, 0.1, reader=object())
    (event,) = cycle.events
    lower, upper = event.bracket_ut1
    assert lower == cut
    assert nextafter(lower, inf) == upper == event.ephemeris_jd_ut1


def test_progressed_search_stops_at_covered_end(monkeypatch, synthetic_luminaries):
    planets_at = rudhyar.all_planets_at
    calls = []

    def bounded(jd, *, bodies, reader):
        assert _NATAL - 40 <= jd <= _NATAL + 60
        calls.append(jd)
        return planets_at(jd, bodies=bodies, reader=reader)

    monkeypatch.setattr(rudhyar, "all_planets_at", bounded)
    reader = synthetic_luminaries
    cycle = rudhyar_progressed_lunation_cycle(_NATAL, 0, 60, reader=reader)
    assert len(cycle.events) == 16
    assert max(calls) == _NATAL + 60
    empty = rudhyar_progressed_lunation_cycle(_NATAL, 60, 60, reader=reader)
    assert empty.events == ()
    assert empty.preceding_new_moon is None
    calls.clear()
    end_age = Fraction(60) - Fraction(1, 2**70)
    assert rudhyar_progressed_lunation_cycle(_NATAL, 0, end_age, reader=reader).events == cycle.events
    assert max(calls) == nextafter(_NATAL + 60, -inf)


def test_progressed_fractional_bounds_preserve_sub_float_ownership(synthetic_luminaries):
    epsilon = Fraction(1, 2**70)
    age = Fraction(15)
    reader = synthetic_luminaries
    window = rudhyar_progressed_lunation_cycle(_NATAL, age - epsilon, age + epsilon, reader=reader)
    assert window.start_age_years == age - epsilon
    assert window.end_age_years == age + epsilon
    (event,) = window.events
    assert event.phase is RudhyarLunationPhase.FULL_MOON
    assert event.age_years == 15
    before = rudhyar_progressed_lunation_cycle(_NATAL, age - epsilon, age, reader=reader)
    after = rudhyar_progressed_lunation_cycle(_NATAL, age + epsilon, 16, reader=reader)
    assert before.events == after.events == ()
    with pytest.raises(ValueError, match="ages must satisfy"):
        rudhyar_progressed_lunation_cycle(_NATAL, age + epsilon, age, reader=reader)


def test_empty_interval_on_a_new_moon_has_no_preceding_cycle(synthetic_luminaries):
    cycle = rudhyar_progressed_lunation_cycle(_NATAL, 30, 30, reader=synthetic_luminaries)
    assert cycle.events == ()
    assert cycle.preceding_new_moon is None


def test_custom_time_key_maps_life_time_only(synthetic_luminaries):
    reader = synthetic_luminaries
    before_boundary = nextafter(3.75, -inf)
    result = rudhyar_progressed_lunation_cycle(
        _NATAL, before_boundary, nextafter(3.75, inf),
        time_key=ProgressionTimeKeyPolicy(tropical_year_days=365.25), reader=reader,
    )
    assert len(result.events) == 1
    assert result.preceding_new_moon.age_years == 0.0
    event = result.events[0]
    assert event.ephemeris_jd_ut1 == _NATAL + 3.75
    assert event.life_jd_ut1 == _NATAL + 3.75 * 365.25
    assert (event.life_jd_ut1 - _NATAL) / 365.25 == event.age_years


@pytest.mark.parametrize(
    ("start", "end", "year_days"),
    [(-1, 5, 365), (10, 5, 365), (False, 10, 365), (0, inf, 365), (0, 10, 0), (0, 10, True)],
)
def test_progressed_cycle_rejects_malformed_ranges(start, end, year_days):
    with pytest.raises(ValueError):
        rudhyar_progressed_lunation_cycle(
            _NATAL, start, end, time_key=ProgressionTimeKeyPolicy(tropical_year_days=year_days),
        )


def test_progressed_chart_rejects_non_conjunction_and_prenatal_context(synthetic_luminaries):
    cycle = rudhyar_progressed_lunation_cycle(_NATAL, 3.75, 5, reader=synthetic_luminaries)
    with pytest.raises(ValueError, match="New Moon"):
        rudhyar_progressed_new_moon_chart(cycle.events[0], 41.8, -74.0)
    prenatal_context = rudhyar_progressed_lunation_cycle(
        _NATAL - 0.5, 0, 1, reader=synthetic_luminaries,
    ).preceding_new_moon
    with pytest.raises(ValueError, match="after birth"):
        rudhyar_progressed_new_moon_chart(prenatal_context, 41.8, -74.0)


@pytest.mark.parametrize(
    "changes",
    [
        {"target_elongation_deg": False},
        {"target_elongation_deg": Fraction(1, 2**1075)},
        {"age_years": False},
        {"age_years": -Fraction(1, 2**1075)},
        {"ephemeris_jd_ut1": _NATAL + 14},
        {"bracket_ut1": (_NATAL + 1, _NATAL)},
        {"bracket_ut1": (_NATAL, _NATAL + 1)},
        {"bracket_ut1": (_NATAL,)},
        {"bracket_ut1": (_NATAL, float("nan"))},
    ],
)
def test_progressed_chart_rejects_invalid_event_before_reading_chart(synthetic_luminaries, changes):
    cycle = rudhyar_progressed_lunation_cycle(_NATAL, 0, 1, reader=synthetic_luminaries)
    with pytest.raises(ValueError):
        rudhyar_progressed_new_moon_chart(replace(cycle.events[0], **changes), 41.8, -74.0)


def test_prenatal_exact_birth_uses_the_previous_conjunction_and_owns_cusps(monkeypatch):
    longitudes = {
        Body.SUN: 350.0,
        Body.MOON: 350.0,
        Body.MERCURY: 20.0,
        Body.VENUS: nextafter(20.0, -inf),
        Body.MARS: nextafter(350.0, -inf),
    }

    def planets(jd, *, bodies, reader):
        if tuple(bodies) != (Body.SUN, Body.MOON):
            assert jd == _NATAL - 30
        positions = {body: SimpleNamespace(longitude=longitudes.get(body, 0.0)) for body in bodies}
        positions[Body.MOON].longitude = (350.0 + 12 * (jd - _NATAL)) % 360.0
        return positions

    monkeypatch.setattr(rudhyar, "all_planets_at", planets)
    result = rudhyar_prenatal_new_moon_chart(_NATAL, reader=object())
    assert result.conjunction.jd_ut == _NATAL - 30
    assert result.conjunction_longitude_deg == 350.0
    assert result.cusp_longitudes_deg == (350.0, *range(20, 321, 30))
    placements = {position.body: position for position in result.positions}
    assert placements[Body.SUN].house == placements[Body.MOON].house == 1
    assert placements[Body.MOON].longitude_deg == longitudes[Body.MOON]
    assert placements[Body.MERCURY].house == 2
    assert placements[Body.VENUS].house == 1
    assert placements[Body.MARS].house == 12

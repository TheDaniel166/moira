"""Worked examples and boundary checks for Witte's rectification methods."""

from math import inf, nextafter

import pytest

from moira import (
    UranianRectificationEquation as Equation,
    UranianRectificationOperand as Operand,
    UranianRectificationSolarWitness as SolarWitness,
    uranian_birth_time_rectification,
    uranian_rectification_solar_estimate,
)
from moira import uranian_rectification as rectification
from moira.julian import julian_day


def _clock(hour, minute, second=0):
    return hour + minute / 60 + second / 3600


def _assert_near(epoch, printed_epoch, seconds):
    assert (epoch - printed_epoch) * 86400 == pytest.approx(0, abs=seconds)


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_witte_altona_moon_and_ascendant_replay(moira_engine):
    # Die Bestimmung der unbekannten Geburtszeit, pp. 10–12.
    father = julian_day(1912, 6, 16, 12)
    mother = julian_day(1905, 3, 17, 12)
    equations = (
        Equation("Father: Moon", father, (Operand("Mean Node", "directed"),), (Operand("Moon"),)),
        Equation("Mother: Moon", mother, (Operand("Moon", "directed"),), (Operand("Neptune"),), angle_deg=90),
        Equation("Father: Ascendant", father, (Operand("Sun", "directed"),), (Operand("ASC"),)),
        Equation("Mother: Ascendant", mother, (Operand("ASC", "directed"),), (Operand("Mars"),)),
    )
    result = uranian_birth_time_rectification(
        julian_day(1873, 10, 11, 6), julian_day(1873, 10, 11, 11), 53.55, 10,
        equations, reader=moira_engine._reader,
    )
    assert result.complete
    assert tuple(contact.equation for contact in result.contacts) == equations
    roots = {point.birth_jd_ut1: point for point in result.candidates}
    for i, (contact, clock) in enumerate(zip(result.contacts, ((7, 22, 27), (9, 9, 45), (9, 33), (9, 33)), strict=True)):
        (epoch,) = contact.exact_jd_ut1
        _assert_near(epoch, julian_day(1873, 10, 11, _clock(*clock)), seconds=45)
        row = roots[epoch].rows[i]
        assert row.signed_offset_deg == pytest.approx(0, abs=2e-5)
        assert row.within_orb
        assert row.solar_arc_deg == pytest.approx((38 + 43 / 60, 31 + 22 / 60)[i % 2], abs=0.04, rel=0)
        assert any(window.start_jd_ut1 <= epoch <= window.end_jd_ut1 for window in contact.windows)
    first_asc, second_asc = (roots[contact.exact_jd_ut1[0]] for contact in result.contacts[2:])
    assert (first_asc.ascendant_deg + second_asc.ascendant_deg) / 2 == pytest.approx(236 + 53 / 60, abs=0.04, rel=0)
    assert (first_asc.midheaven_deg + second_asc.midheaven_deg) / 2 == pytest.approx(172 + 36 / 60, abs=0.05, rel=0)
    assert not first_asc.rows[0].within_orb


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_witte_emma_adel_replays_repeated_ascendant_and_half_circle(moira_engine):
    # Ermittelung der zweifelhaften Geburtszeit, July 25, 1929.
    asc = Operand("asc")
    equation = Equation(
        "Separation of the parents", julian_day(1911, 11, 11, 12),
        (Operand("Moon", "directed"), Operand("Uranus", "transiting")), (asc, asc),
        dial_deg=180, orb_deg=0.25,
    )
    result = moira_engine.uranian_birth_time_rectification(
        julian_day(1902, 4, 23, 14), julian_day(1902, 4, 23, 15), 53.55, 10, (equation,),
    )
    (contact,) = result.contacts
    assert result.complete
    (exact,) = contact.exact_jd_ut1
    _assert_near(exact, julian_day(1902, 4, 23, _clock(14, 39)), seconds=2)
    candidate = next(p for p in result.candidates if p.birth_jd_ut1 == exact)
    (row,) = candidate.rows
    assert candidate.ascendant_deg == pytest.approx(173.5, abs=0.06, rel=0)
    assert candidate.moon_deg == pytest.approx(221 + 38 / 60, abs=0.03, rel=0)
    assert candidate.midheaven_deg == pytest.approx(81 + 19 / 60, abs=0.1, rel=0)
    assert row.right_longitude_deg == pytest.approx(2 * candidate.ascendant_deg)
    assert abs(row.left_longitude_deg - row.right_longitude_deg) == pytest.approx(180, abs=2e-5, rel=0)
    assert row.signed_offset_deg == pytest.approx(0, abs=2e-5)


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_coarse_step_resolves_both_full_day_meridian_contacts(moira_engine):
    start = julian_day(1900, 1, 1)
    end = start + 1
    mc = Operand("MC")
    equation = Equation("doubled Meridian", end, (mc, mc), angle_deg=90)
    result = moira_engine.uranian_birth_time_rectification(start, end, 0, 0, (equation,), step_minutes=1440)

    assert result.complete
    (contact,) = result.contacts
    first, second = contact.exact_jd_ut1
    _assert_near(first, julian_day(1900, 1, 1, _clock(8, 8, 3)), seconds=1)
    _assert_near(second, julian_day(1900, 1, 1, _clock(20, 6, 5)), seconds=1)
    assert len(contact.windows) == 2


def test_witte_altona_recurrence_solar_arithmetic():
    # Die Bestimmung der unbekannten Geburtszeit, pp. 16–17.
    witnesses = (
        SolarWitness("Meeting", (227 + 5 / 60,), (28 + 59 / 60,)),
        SolarWitness("Engagement", (227.5,), (29 + 27 / 60,)),
        SolarWitness("Engagement to wedding", (227 + 46 / 60,), (29 + 27 / 60, 29 + 56 / 60)),
        SolarWitness("Wedding", (228 + 2 / 60,), (29 + 56 / 60,)),
        SolarWitness("Mother's death", (229 + 44 / 60, 229 + 19 / 60), (31 + 22 / 60,)),
    )
    result = uranian_rectification_solar_estimate(witnesses)
    assert result.witnesses == witnesses
    offsets = tuple(60 * (position - 198) for position in result.natal_sun_estimates_deg)
    assert offsets == pytest.approx((6, 3, 4.5, 6, 9.5), abs=1e-8, rel=0)
    assert round(60 * (result.mean_natal_sun_deg - 198)) == 6


def test_solar_estimate_unwraps_through_aries_and_rejects_ambiguous_means():
    witnesses = (SolarWitness("A", (0, 2), (2,)), SolarWitness("B", (0, 4), (0, 2)))
    result = uranian_rectification_solar_estimate(witnesses)
    assert result.natal_sun_estimates_deg == (359, 1)
    assert result.mean_natal_sun_deg == 0
    with pytest.raises(ValueError, match="shorter"):
        uranian_rectification_solar_estimate((SolarWitness("C", (90, 270), (0,)),))


@pytest.fixture
def linear_birth_day(monkeypatch):
    start = julian_day(1900, 1, 1)
    end = start + 0.5

    def observed(jd, location, names, reader):
        values = {"Moon": (359 + 4 * (jd - start)) % 360, "Sun": 100 + jd - start,
                  "ASC": 30.125, "MC": 50, "Aries Point": 0}
        return {name: values[name] for name in names}

    monkeypatch.setattr(rectification, "_observed", observed)
    return start, end


def test_rectification_wraps_the_dial_and_keeps_fixed_orb_cutoff(linear_birth_day):
    start, end = linear_birth_day
    equations = (
        Equation("wrap", end, (Operand("Moon"),), orb_deg=0.5),
        Equation("inclusive cutoff", end, (Operand("ASC", "transiting"),), angle_deg=30, orb_deg=0.125),
        Equation("outside cutoff", end, (Operand("ASC", "transiting"),),
                 angle_deg=30, orb_deg=nextafter(0.125, -inf)),
        Equation("full dial", end, (Operand("Moon"),), dial_deg=180, orb_deg=90, angle_deg=90),
        Equation("cancelled solar motion", end, (Operand("Moon", "directed"), Operand("Sun")),
                 (Operand("Moon"), Operand("Sun", "progressed")), orb_deg=0),
    )
    result = uranian_birth_time_rectification(start, end, 53.55, 10, equations, reader=object())
    assert result.complete
    wrap, inclusive, outside, full, cancelled = result.contacts
    assert wrap.exact_jd_ut1 == (start + 0.25,)
    (window,) = wrap.windows
    _assert_near(window.start_jd_ut1, start + 0.125, seconds=0.25)
    _assert_near(window.end_jd_ut1, start + 0.375, seconds=0.25)
    for contact in (inclusive, full, cancelled):
        assert contact.exact_jd_ut1 == ()
        (window,) = contact.windows
        assert (window.start_jd_ut1, window.end_jd_ut1) == (start, end)
    assert outside.windows == ()
    assert result.candidates[0].rows[1].within_orb
    assert not result.candidates[0].rows[2].within_orb


def test_composite_motion_sees_two_turns_with_identical_endpoint_and_midpoint_phase(monkeypatch):
    start = julian_day(1900, 1, 1)
    end = start + 1 / 512

    def observed(jd, location, names, reader):
        positions = {"Moon": 20, "Sun": 10, "ASC": 30, "MC": 360 * (jd - start)}
        return {name: positions[name] for name in names}

    monkeypatch.setattr(rectification, "_observed", observed)
    # Choose an orb whose edges land on representable UT1 samples at this rate.
    equation = Equation("multiple turns", end, (Operand("MC"),) * 1024, angle_deg=90, orb_deg=5.625)
    result = uranian_birth_time_rectification(start, end, 0, 0, (equation,), reader=object())
    (contact,) = result.contacts
    assert result.complete
    assert contact.exact_jd_ut1 == (start + 1 / 4096, start + 5 / 4096)
    assert len(contact.windows) == 2


@pytest.mark.parametrize("dial", [360, 180, 90, 45, 22.5])
@pytest.mark.parametrize("sign", [-1, 1])
def test_variable_orb_at_cutoff_agrees_with_exact_candidate_row(monkeypatch, dial, sign):
    start = julian_day(1900, 1, 1)
    end = start + 1 / 64
    jupiter = Operand("Jupiter")
    left = (Operand("Moon"), jupiter, jupiter) if sign == 1 else (Operand("Moon"),)
    right = () if sign == 1 else (jupiter, jupiter)
    for factor, inside in ((nextafter(0.125, -inf), True), (0.125, True), (nextafter(0.125, inf), False)):

        def observed(jd, location, names, reader):
            positions = {"Sun": 10, "Moon": 180 + sign * (jd - start), "ASC": 30, "MC": 50, "Jupiter": factor}
            return {name: positions[name] for name in names}

        monkeypatch.setattr(rectification, "_observed", observed)
        equation = Equation("cutoff", end, left, right, angle_deg=180, orb_deg=0.25, dial_deg=dial)
        result = uranian_birth_time_rectification(start, end, 0, 0, (equation,), reader=object())
        (contact,) = result.contacts
        (row,) = result.candidates[0].rows
        assert row.within_orb is inside
        assert bool(contact.windows) is inside
        if inside:
            (window,) = contact.windows
            assert (window.start_jd_ut1, window.end_jd_ut1) == (start, start)
        if factor >= 0.125:
            assert result.complete


@pytest.mark.parametrize("target, has_window", [(0.125, True), (nextafter(0.125, inf), False)])
def test_zero_orb_windows_require_representable_exact_samples(linear_birth_day, target, has_window):
    start, end = linear_birth_day
    equation = Equation("zero orb", end, (Operand("Moon"),), angle_deg=target, orb_deg=0)
    result = uranian_birth_time_rectification(start, end, 0, 0, (equation,), reader=object())
    (contact,) = result.contacts
    (exact,) = contact.exact_jd_ut1
    _assert_near(exact, start + 0.28125, seconds=0.25)
    assert bool(contact.windows) is has_window
    candidate = next(item for item in result.candidates if item.birth_jd_ut1 == exact)
    assert candidate.rows[0].within_orb is has_window


def test_rectification_reports_exhausted_scan_budget(linear_birth_day):
    start, end = linear_birth_day
    equation = Equation("limited", end, (Operand("Moon"),))
    result = uranian_birth_time_rectification(
        start, end, 53.55, 10, (equation,), max_evaluations=1, reader=object(),
    )
    assert not result.complete
    (contact,) = result.contacts
    assert contact.reasons == ("search_budget_exhausted",)
    assert contact.exact_jd_ut1 == ()
    assert tuple(candidate.birth_jd_ut1 for candidate in result.candidates) == (start, end)


@pytest.mark.parametrize("field", ["event_jd_ut1", "orb_deg", "angle_deg", "dial_deg"])
def test_rectification_equation_rejects_boolean_degrees(field):
    values = {"event_jd_ut1": 2451545, "left": (Operand("Moon"),), field: True}
    with pytest.raises(ValueError):
        Equation("boolean", **values)


def test_rectification_rejects_invalid_inputs_before_requesting_reader(monkeypatch):
    def unexpected_reader():
        pytest.fail("Invalid input requested an ephemeris")

    monkeypatch.setattr(rectification, "get_reader", unexpected_reader)
    start = 2451545
    equation = Equation("fixed", start, (Operand("Moon"),))
    with pytest.raises(ValueError, match="end of the birth window"):
        uranian_birth_time_rectification(start, start + 0.1, 0, 0, (equation,))
    with pytest.raises(ValueError, match="unique"):
        uranian_birth_time_rectification(start, start, 0, 0, (equation, equation))
    with pytest.raises(ValueError, match="step"):
        uranian_birth_time_rectification(start, start, 0, 0, (equation,), step_minutes=True)
    with pytest.raises(ValueError, match="budget"):
        uranian_birth_time_rectification(start, start, 0, 0, (equation,), max_evaluations=True)
    with pytest.raises(ValueError, match="typed operands"):
        Equation("invalid", start, ("Moon",))

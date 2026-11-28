from dataclasses import replace
from datetime import datetime, timedelta, timezone
from fractions import Fraction
from math import atan2, cos, degrees, radians, sin
from zoneinfo import ZoneInfo

import pytest

from moira import RectificationObservation, rectification_evidence
from moira.constants import TROPICAL_YEAR, Body
from moira.julian import safe_utc_datetime_from_ut1
from moira.rectification import _mc_trine_arc, _observation_row
from moira.spk_reader import OutOfRangeError

UTC = timezone.utc
BIRTH = datetime(1990, 1, 10, tzinfo=UTC)


def test_lilly_merchant_printed_mc_trine_and_time_key():
    # Christian Astrology (1647), Book III, merchant's first reported event.
    # Interpolate the two printed RA rows independently, in integer arcminutes.
    trine_ra_minutes = 237 * 60 + 48 + round(Fraction(54 * 63, 60))
    mc_ra_minutes = 222 * 60 + 10
    arc_minutes = trine_ra_minutes - mc_ra_minutes
    assert divmod(trine_ra_minutes, 60) == (238, 45)
    assert divmod(arc_minutes, 60) == (16, 35)
    assert divmod(arc_minutes // 5, 12) == (16, 7)

    # Analytic projection from the printed Mars position, with an historic
    # 23°30′ obliquity reconstruction. The table and interpolation were rounded.
    ray_ra, arc = _mc_trine_arc(120.9, mc_ra_minutes / 60, 23.5)
    assert ray_ra == pytest.approx(trine_ra_minutes / 60, abs=1 / 60)
    assert arc == pytest.approx(arc_minutes / 60, abs=1 / 60)

    # The reported date is a month of age. Use the printed arc to check the
    # key independently, with the Julian birth date converted to Gregorian.
    from moira.julian import julian_day

    epoch = julian_day(1616, 9, 29, 14.408333333)
    expected = epoch + Fraction(arc_minutes, 60) * TROPICAL_YEAR
    observation = RectificationObservation(
        "master", "Lilly's merchant", "Mars", "month",
        datetime(1633, 4, 29, tzinfo=UTC), datetime(1633, 5, 29, tzinfo=UTC),
    )
    row = _observation_row(observation, 120.9, ray_ra, arc_minutes / 60, epoch)
    assert row.perfection_jd_ut1 == pytest.approx(expected, abs=1e-9, rel=0)
    assert row.state == "in_window"


def test_rectification_moves_a_trine_across_observation_boundaries(planetary_reader):
    # Independent DE441 position and meridian values frozen before implementation.
    expected_arc = 15.48269141893418
    natal_ut1 = 2447901.500003613
    exact = safe_utc_datetime_from_ut1(natal_ut1 + expected_arc * TROPICAL_YEAR)
    day_start = exact.replace(hour=0, minute=0, second=0, microsecond=0)
    support = RectificationObservation("event", "fixture", "Mars", "day", day_start, day_start + timedelta(days=1))
    conflict = replace(support, id="earlier", start=day_start - timedelta(days=200), end=day_start - timedelta(days=160))

    result = rectification_evidence(
        BIRTH, BIRTH + timedelta(seconds=121), 53, -110, (support, conflict),
        step_seconds=120, reader=planetary_reader,
    )
    first, second, last = result.candidates
    assert last.birth_utc == BIRTH + timedelta(seconds=121)
    assert result.evaluation_budget == 6
    assert result.status == "complete"
    row = first.rows[0]
    trine = radians(row.promittor_longitude_deg + 120)
    ra = degrees(atan2(cos(radians(first.obliquity_deg)) * sin(trine), cos(trine))) % 360
    assert row.arc_deg == pytest.approx((ra - first.midheaven_ra_deg) % 360, abs=1e-10, rel=0)
    assert row.arc_deg == pytest.approx(expected_arc, abs=1e-8, rel=0)
    assert row.perfection_utc == exact
    assert tuple(row.state for row in first.rows) == ("in_window", "outside_window")
    assert tuple(row.state for row in second.rows) == ("outside_window", "in_window")
    assert second.rows[0].residual_seconds < 0
    assert first.rows[1].residual_seconds > 0
    assert result.transitions[0].observation_ids == ("event", "earlier")


def test_rectification_ties_exact_and_half_open_observations(planetary_reader):
    wide = RectificationObservation(
        "event", "fixture", "Mars", "interval", datetime(2004, 1, 1, tzinfo=UTC),
        datetime(2006, 1, 1, tzinfo=UTC),
    )
    result = rectification_evidence(
        BIRTH, BIRTH + timedelta(minutes=2), 53, -110, (wide,),
        step_seconds=120, reader=planetary_reader,
    )
    assert result.tie_groups == ((0, 1),)
    perfection = result.candidates[0].rows[0].perfection_utc
    exact = replace(wide, id="exact", precision="exact", start=perfection, end=None)
    exclusive = replace(wide, id="exclusive", end=perfection)
    outcome = rectification_evidence(
        BIRTH, BIRTH, 53, -110, (exact, exclusive), step_seconds=120, reader=planetary_reader,
    )
    first, second = outcome.candidates[0].rows
    assert (first.state, first.residual_seconds) == ("in_window", 0)
    assert (second.state, second.residual_seconds) == ("outside_window", 0)


def test_rectification_reports_missing_coverage_and_enforces_budget(monkeypatch, planetary_reader):
    import moira.rectification as engine

    observe = RectificationObservation("event", "fixture", "Mars", "exact", datetime(2005, 1, 1, tzinfo=UTC))
    original = engine.planet_at

    def with_gap(body, jd, *, reader):
        if body == Body.MARS and jd < 2447901.501:
            raise OutOfRangeError("fixture gap", out_of_range_times=True)
        return original(body, jd, reader=reader)

    monkeypatch.setattr(engine, "planet_at", with_gap)
    result = rectification_evidence(
        BIRTH, BIRTH + timedelta(minutes=2), 53, -110, (observe,),
        step_seconds=120, reader=planetary_reader,
    )
    assert result.status == "partial"
    assert result.candidates[0].rows[0].unavailable_reason == "ephemeris_coverage"
    assert result.candidates[1].rows[0].state == "outside_window"
    no_contact = rectification_evidence(
        BIRTH + timedelta(minutes=2), BIRTH + timedelta(minutes=2), 53, 0, (observe,),
        step_seconds=120, reader=planetary_reader,
    )
    assert no_contact.candidates[0].rows[0].state == "no_contact"
    assert no_contact.candidates[0].rows[0].perfection_utc is None
    with pytest.raises(ValueError, match="241 candidates"):
        rectification_evidence(BIRTH, BIRTH + timedelta(seconds=241), 53, 0, (observe,), step_seconds=1)
    with pytest.raises(ValueError, match="skipped local clock time"):
        skipped = datetime(2024, 3, 10, 2, 30, tzinfo=ZoneInfo("America/New_York"))
        rectification_evidence(skipped, skipped, 53, 0, (observe,), step_seconds=1)


def test_repeated_local_clock_times_have_distinct_birth_instants(planetary_reader):
    observe = RectificationObservation("event", "fixture", "Mars", "exact", datetime(2040, 1, 1, tzinfo=UTC))
    early = datetime(2024, 11, 3, 1, 30, tzinfo=ZoneInfo("America/New_York"))
    late = early.replace(fold=1)
    result = rectification_evidence(early, late, 53, -110, (observe,), step_seconds=3600, reader=planetary_reader)
    assert result.birth_start.utcoffset() != result.birth_end.utcoffset()
    assert result.candidates[1].birth_utc - result.candidates[0].birth_utc == timedelta(hours=1)

"""Analytic witnesses for event ownership and piecewise directional boundaries."""

from dataclasses import replace

import pytest

import moira.local_crossings as lc
from moira.local_horizon import GeometricHorizonSample, LocalHorizon, RegisteredSkyline
from moira.observer import ObserverSite

SITE = ObserverSite(40, 0, 0)
REQUEST = lc.LocalCrossingRequest("Sirius", SITE, LocalHorizon(), 2451545.0, 2451545.01)


def profile(extra=()):
    samples = [GeometricHorizonSample(a, 2) for a in range(0, 360, 10)]
    samples.extend(GeometricHorizonSample(*p) for p in extra)
    skyline = RegisteredSkyline(SITE, 0.01, 0.02, "same", "analytic", "1" * 64, tuple(samples))
    return LocalHorizon("profile", skyline=skyline)


def test_registration_failures_and_wrap():
    horizon = profile([(359, 0)])
    assert horizon.altitude_at(-0.5) == horizon.altitude_at(359.5) == 1
    with pytest.raises(ValueError, match="duplicate"):
        profile([(360, 1)])
    with pytest.raises(ValueError, match="gap"):
        replace(horizon.skyline, samples=horizon.skyline.samples[2:])
    with pytest.raises(ValueError, match="eye"):
        replace(REQUEST, horizon=horizon, site=replace(SITE, instrument_offset_m=1))
    with pytest.raises(ValueError):
        replace(horizon, eye_above_water_m=1)


def test_north_seam_and_two_subgrid_notches(monkeypatch):
    start = REQUEST.start_jd_ut1
    monkeypatch.setattr(lc, "_direction", lambda r, t, k: ((359 + 200 * (t - start)) % 360, 1, None))
    horizon = profile([(359.2, 2), (359.3, 0), (359.4, 2), (0.1, 2), (0.15, 0), (0.2, 2)])
    result = lc.find_local_crossings(replace(REQUEST, horizon=horizon))
    assert not result.unresolved
    assert [c.kind for c in result.contacts] == ["entry", "exit"] * 2
    assert [c.point.azimuth_deg for c in result.contacts] == pytest.approx(
        [359.25, 359.35, 0.125, 0.175], abs=1e-6, rel=0)
    assert result.contacts[0].timing_uncertainty_s == pytest.approx(0.432, abs=0.001)
    assert len(result.clear_intervals) == 2
    assert not lc.find_local_crossings(replace(REQUEST, horizon=profile())).contacts


def test_tangent_and_adjacent_interval_ownership(monkeypatch):
    cut = REQUEST.start_jd_ut1 + 0.005
    monkeypatch.setattr(lc, "_direction", lambda r, t, k: (30, (t - cut) * 100, None))
    left, right = replace(REQUEST, end_jd_ut1=cut), replace(REQUEST, start_jd_ut1=cut)
    assert not lc.find_local_crossings(left).contacts
    (entry,) = lc.find_local_crossings(right).contacts
    assert entry.point.jd_ut1 == cut and entry.kind == "entry"
    monkeypatch.setattr(lc, "_direction", lambda r, t, k: (30, -20000 * (t - cut)**2, None))
    for req in (REQUEST, right):
        result = lc.find_local_crossings(req)
        assert not result.clear_intervals and not result.unresolved
        (touch,) = result.contacts
        assert touch.kind == "touch"
        assert touch.lower_jd_ut1 <= cut <= touch.upper_jd_ut1


def test_polar_states_gaps_and_budget(monkeypatch):
    for alt, state in [(90, "clear"), (-90, "obstructed")]:
        monkeypatch.setattr(lc, "_direction", lambda r, t, k: (None, alt, None))
        req = replace(REQUEST, horizon=profile())
        result = lc.find_local_crossings(req)
        assert result.initial_state == result.final_state == state
        assert not result.contacts and not result.unresolved
        assert lc.local_clearance_at(req, req.start_jd_ut1).azimuth_deg is None
    monkeypatch.setattr(lc, "_direction", lambda r, t, k: (None, 1, None))
    assert lc.find_local_crossings(REQUEST).unresolved[0].reason == "undefined_azimuth"
    monkeypatch.setattr(lc, "_direction", lambda r, t, k: (0, 1, None))
    missing = lc.find_local_crossings(replace(REQUEST, max_evaluations=1))
    assert missing.unresolved[0].reason == "evaluation_budget"
    assert missing.evaluation_count == 1 and not missing.clear_intervals


def test_gap_does_not_join_two_intervals(monkeypatch):
    monkeypatch.setattr(lc, "_direction", lambda r, t, k: (30, None if abs(t - 2451545.05) < 0.011 else 2, None))
    result = lc.find_local_crossings(replace(REQUEST, end_jd_ut1=2451545.1))
    assert result.unresolved[0].reason == "missing_direction"
    assert len(result.clear_intervals) == 2
    assert result.clear_intervals[0].end_jd_ut1 <= result.unresolved[0].start_jd_ut1


def test_small_positive_minimum_is_not_a_touch(monkeypatch):
    cut = REQUEST.start_jd_ut1 + 0.005
    monkeypatch.setattr(lc, "_direction", lambda r, t, k: (30, 20000 * (t - cut)**2 + 1e-8, None))
    result = lc.find_local_crossings(REQUEST)
    assert not result.contacts
    assert result.completeness == "unresolved"
    assert result.unresolved[0].reason == "indeterminate_graze"
    assert result.unresolved[0].start_jd_ut1 <= cut <= result.unresolved[0].end_jd_ut1


def test_analytic_enclosure_and_smaller_step(monkeypatch):
    root = 2451545.00271
    monkeypatch.setattr(lc, "_direction", lambda r, t, k: (315, 275 * (t - root), None))
    for step in (1 / 48, 1 / 288):
        monkeypatch.setattr(lc, "_POLICY", replace(lc._POLICY, scan_step_days=step))
        (contact,) = lc.find_local_crossings(REQUEST).contacts
        assert contact.lower_jd_ut1 <= root <= contact.upper_jd_ut1
        assert (contact.upper_jd_ut1 - contact.lower_jd_ut1) * 86400 <= 0.1


def test_violated_motion_limit_is_unresolved(monkeypatch):
    monkeypatch.setattr(lc, "_direction", lambda r, t, k: (30, 1000 * (t - 2451545.005), None))
    result = lc.find_local_crossings(REQUEST)
    assert result.unresolved[0].reason == "motion_bound_exceeded"
    assert not result.contacts and not result.clear_intervals

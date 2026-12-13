"""Analytic nominal lunar contacts, independent of kernels and sky reduction."""

import math
from types import SimpleNamespace

import pytest

from moira import occultations as occ


T = 2451545.0
HALF = 1 / 64
RADIUS = 0.2605
SECOND = 1 / 86400


def separation(jd, center=T):
    # Binary fractions put both roots exactly on representable Julian dates.
    return RADIUS * (0.5 + 0.5 * ((jd - center) / HALF) ** 2)


def search(monkeypatch, start, end, step, curve=separation):
    monkeypatch.setattr(occ, "_sep_between", lambda moon, target, jd, reader: curve(jd))
    return occ.lunar_occultation("Mars", start, end, step_days=step, reader=object())


def assert_pair(event, center=T):
    assert event.jd_ingress < event.jd_mid < event.jd_egress
    assert event.jd_mid == pytest.approx(center, rel=0, abs=0.1 * SECOND)
    assert (event.jd_ingress, event.jd_egress) == pytest.approx(
        (center - HALF, center + HALF), rel=0, abs=0.001 * SECOND,
    )


@pytest.mark.parametrize("step", [0.25, 0.02, 0.015, 0.005])
@pytest.mark.parametrize("offset", [0.0, 0.4, 0.8])
def test_contacts_do_not_depend_on_scan_phase(monkeypatch, step, offset):
    start = T - (math.ceil(0.25 / step) + offset) * step
    event, = search(monkeypatch, start, T + 0.5, step)
    assert_pair(event)
    assert event.target == "Mars" and event.is_total


@pytest.mark.parametrize("left,right", [
    (-0.0625, 0.5),      # first cell
    (-0.5, 0.0625),      # shortened final cell, sampled minimum on the grid
    (-0.375, 0.0625),    # last sample still descending
    (-0.1875, 0.0625),   # single cell, closer to the right endpoint
    (-0.03125, 0.0625),  # entire window shorter than one step
])
def test_first_and_last_cells_are_searched_within_the_request(monkeypatch, left, right):
    start, end = T + left, T + right
    sampled = []

    def curve(jd):
        sampled.append(jd)
        return separation(jd)

    event, = search(monkeypatch, start, end, 0.25, curve)
    assert_pair(event)
    assert start <= min(sampled) <= max(sampled) <= end


@pytest.mark.parametrize("left,right", [
    (-HALF / 2, 0.25), (-0.25, HALF / 2), (-HALF / 2, HALF / 2), (HALF / 2, 0.25),
])
def test_clipped_window_does_not_manufacture_a_contact(monkeypatch, left, right):
    assert search(monkeypatch, T + left, T + right, 0.01) == []


def test_exact_endpoint_contacts_are_included(monkeypatch):
    event, = search(monkeypatch, T - HALF, T + HALF, 0.25)
    assert (event.jd_ingress, event.jd_egress) == (T - HALF, T + HALF)


def test_nominal_contact_retains_historical_rounding_at_adjacent_jds():
    left = T
    right = math.nextafter(left, math.inf)

    def margin(jd):
        return -0.2 if jd == left else 0.1

    assert occ._bisection_root(margin, left, right) == right
    assert occ._nominal_contact(lambda jd: RADIUS + margin(jd), left, right, right, 0.25) == left


def test_tangency_without_entry_is_not_an_occultation(monkeypatch):
    def tangent(jd):
        return RADIUS + (jd - T) ** 2

    assert search(monkeypatch, T - 0.25, T + 0.25, 0.125, tangent) == []


def test_separate_events_survive_a_clipped_first_event_and_sample_ties(monkeypatch):
    def curve(jd):
        return min(separation(jd, t) for t in (T, T + 0.5, T + 1))

    first, second = search(monkeypatch, T + HALF / 2, T + 1.125, HALF, curve)
    assert_pair(first, T + 0.5)
    assert_pair(second, T + 1)


@pytest.mark.parametrize("offsets", [(0.1875, 0.3125), (0.15625, 0.328125)])
def test_two_boundary_cells_can_each_hide_an_event(monkeypatch, offsets):
    centers = [T + offset for offset in offsets]

    def curve(jd):
        return min(separation(jd, center) for center in centers)

    events = search(monkeypatch, T, T + 0.5, 0.25, curve)
    assert len(events) == 2
    for event, center in zip(events, centers, strict=True):
        assert_pair(event, center)


def test_totality_uses_target_radius_only_after_contact_search(monkeypatch):
    def grazing(jd):
        return RADIUS - 0.001 + 0.001 * ((jd - T) / HALF) ** 2

    event, = search(monkeypatch, T - 0.25, T + 0.25, 0.125, grazing)
    assert_pair(event)
    assert not event.is_total


def test_geocentric_star_uses_supplied_coordinates_and_zero_target_radius(monkeypatch):
    def moon(body, jd, **kwargs):
        delta = 0.001 * ((jd - T) / HALF) ** 2
        return SimpleNamespace(longitude=20 + RADIUS - 0.001 + delta, latitude=0)

    monkeypatch.setattr(occ, "planet_at", moon)
    event, = occ.lunar_star_occultation(
        20, 0, "Fixed point", T - 0.125, T + 0.125, step_days=0.005, reader=object(),
    )
    assert_pair(event)
    assert event.target == "Fixed point" and event.is_total


@pytest.mark.parametrize("step", [0, -0.1, math.nan, math.inf, math.ulp(T) / 4])
def test_scan_rejects_invalid_or_nonadvancing_steps(monkeypatch, step):
    def guarded(jd):
        pytest.fail("invalid step reached the separation evaluator")

    with pytest.raises(ValueError, match="step_days"):
        search(monkeypatch, T, T + 1, step, guarded)


def test_nonfinite_separation_cannot_bracket_a_contact(monkeypatch):
    def missing(jd):
        return math.nan if jd <= T - HALF else separation(jd)

    with pytest.raises(ValueError, match="separation"):
        search(monkeypatch, T - 0.25, T + 0.25, 0.125, missing)

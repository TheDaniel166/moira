"""Covenants for finite-distance lunar geometry and the circle root search."""
from __future__ import annotations

import math
from types import SimpleNamespace

import erfa
import pytest

from moira._paran_lunar import _isolate_circle_roots
from moira.paran_contacts import finite_distance_moon_paran_contacts


@pytest.mark.parametrize("shift", [0.326, math.pi / 16])
def test_circle_isolation_keeps_roots_that_fall_on_interval_boundaries(shift):
    roots, unresolved = _isolate_circle_roots(lambda phase: math.sin(phase - shift))
    assert unresolved == []
    positions = sorted((root.midpoint - shift) % math.tau for root in roots)
    assert len(positions) == 2
    assert any(abs(math.remainder(p, math.tau)) < 1e-10 for p in positions)
    assert any(abs(p - math.pi) < 1e-10 for p in positions)


def test_circle_isolation_retains_uncertainty_at_a_lunar_style_grazing_root():
    shift = 0.326
    roots, unresolved = _isolate_circle_roots(lambda phase: 1.0 - math.cos(phase - shift))
    assert roots == []
    assert any(row.start <= shift <= row.end for row in unresolved)


@pytest.mark.parametrize("horizon", [0.0, -0.5667])
def test_map_lunar_horizon_uses_per_contact_wgs84_observer(monkeypatch, horizon):
    ra, dec, gast, distance = 35.0, -12.0, 17.0, 384400.0
    vector = erfa.s2c(math.radians(ra), math.radians(dec)) * distance
    reader = object()

    def fake_planet(body, jd_ut, *, reader, frame):
        assert (body, jd_ut, reader, frame) == ("Moon", 2451545.0, expected_reader, "cartesian")
        return SimpleNamespace(x=vector[0], y=vector[1], z=vector[2])

    expected_reader = reader
    monkeypatch.setattr("moira.planets.planet_at", fake_planet)
    monkeypatch.setattr("moira.corrections.apply_diurnal_aberration", lambda xyz, *args, **kwargs: xyz)
    monkeypatch.setattr("moira.corrections.PolarMotionRegistry.polar_motion_at", lambda jd: (0.0, 0.0))

    def altitude(lat, lon):
        # ERFA calculates the observer vector independently from Moira.
        theta = math.radians(gast + lon)
        phi = math.radians(lat)
        observer = erfa.gd2gc(1, theta, phi, 0.0) / 1000.0
        ra_topo, dec_topo = erfa.c2s(vector - observer)
        return math.degrees(erfa.hd2ae(theta - ra_topo, dec_topo, phi)[1])

    result = finite_distance_moon_paran_contacts(
        {"Moon": (ra, dec), "Sun": (110.0, 17.0)}, jd_ut1=2451545.0,
        gast_deg=gast, horizon_altitude_deg=horizon, reader=reader,
    )
    assert result.direction_model == "acg_finite_distance_moon"
    assert result.coverage_complete
    lunar = [row for row in result.contacts if row.angle1 in ("ASC", "DSC")]
    assert len(lunar) == 4
    assert {row.angle2 for row in lunar} == {"ASC", "DSC", "MC", "IC"}
    for row in lunar:
        assert altitude(row.latitude_deg, row.longitude_deg) == pytest.approx(horizon, abs=1e-8)
        slope = altitude(row.latitude_deg, row.longitude_deg + 1e-4) - altitude(
            row.latitude_deg, row.longitude_deg - 1e-4
        )
        assert (slope > 0) == (row.angle1 == "ASC")
        assert row.arc_bracket_width_deg < 1e-6
        assert row.intersection_sine is None


def test_actual_lunar_solver_exposes_an_unresolved_grazing_interval(monkeypatch):
    distance = 384400.0
    moon = SimpleNamespace(x=distance, y=0.0, z=0.0)
    monkeypatch.setattr("moira.planets.planet_at", lambda *args, **kwargs: moon)
    monkeypatch.setattr("moira.corrections.apply_diurnal_aberration", lambda xyz, *args, **kwargs: xyz)
    monkeypatch.setattr("moira.corrections.PolarMotionRegistry.polar_motion_at", lambda jd: (0.0, 0.0))
    radius = erfa.gd2gc(1, 0.0, 0.0, 0.0)[0] / 1000.0
    # At the equator on the 90-degree meridian, the lunar direction is
    # perpendicular to the observer radius. Altitude attains its limiting
    # value there, and the residual does not change sign through the point.
    horizon = -math.degrees(math.atan2(radius, distance))
    result = finite_distance_moon_paran_contacts(
        {"Moon": (0, 0), "Other": (90, 20)}, jd_ut1=2451545.0,
        gast_deg=0.0, horizon_altitude_deg=horizon,
    )
    assert not result.coverage_complete
    assert any(
        (row.locus1, row.locus2, row.status) == ("horizon", "meridian", "lunar_interval_unresolved")
        and row.parameter_interval_rad is not None
        for row in result.diagnostics
    )


def test_finite_distance_requires_explicit_moon_entry():
    with pytest.raises(ValueError, match="requires the 'Moon' direction"):
        finite_distance_moon_paran_contacts({}, jd_ut1=2451545.0, gast_deg=0)

"""Independent ERFA and constructed geometry checks for fixed-epoch contacts."""
from __future__ import annotations

import math
import random

import erfa
import pytest

from moira.paran_contacts import fixed_direction_paran_contacts

_HORIZON_ANGLES = {"ASC", "DSC", "horizon_tangent"}


def _solve(directions, *, gast=0.0, horizon=0.0):
    return fixed_direction_paran_contacts(
        directions, jd_ut1=2451545.0, gast_deg=gast, horizon_altitude_deg=horizon,
    )


def _horizon_pair(result):
    return [
        row for row in result.contacts
        if row.angle1 in _HORIZON_ANGLES and row.angle2 in _HORIZON_ANGLES
    ]


def _forward(result, directions):
    # ERFA hd2ae evaluates the fixed direction at the returned geographic
    # point. The horizon branch is checked with a separate longitude step.
    for row in result.contacts:
        for body, angle, reported in (
            (row.body1, row.angle1, row.residual1_deg),
            (row.body2, row.angle2, row.residual2_deg),
        ):
            ra, dec = directions[body]
            hour = math.remainder(result.gast_deg + row.longitude_deg - ra, 360)
            if angle in _HORIZON_ANGLES:
                def altitude(offset):
                    return math.degrees(erfa.hd2ae(
                        math.radians(hour + offset), math.radians(dec), math.radians(row.latitude_deg)
                    )[1])
                error = altitude(0.0) - result.horizon_altitude_deg
                slope = altitude(1e-4) - altitude(-1e-4)
                if angle == "horizon_tangent":
                    assert slope == pytest.approx(0.0, abs=1e-10)
                else:
                    assert (slope > 0.0) == (angle == "ASC")
            else:
                error = math.remainder(hour - {"MC": 0.0, "IC": 180.0}[angle], 360)
            assert error == pytest.approx(0.0, abs=1e-10)
            assert reported == pytest.approx(error, abs=1e-10)


def test_equatorial_direction_retains_both_antipodal_horizon_contacts():
    directions = {"A": (0, 0), "B": (30, 20)}
    result = _solve(directions)
    rows = sorted(_horizon_pair(result), key=lambda row: row.latitude_deg)
    assert len(rows) == 2
    # At A's equatorial horizon H = +/-90 degrees. For B, use the
    # spherical altitude equation solved for latitude at that hour angle.
    latitude = math.degrees(math.atan(math.cos(math.radians(60)) / math.tan(math.radians(20))))
    assert rows[0].latitude_deg == pytest.approx(-latitude, abs=1e-12)
    assert rows[1].latitude_deg == pytest.approx(latitude, abs=1e-12)
    assert (rows[0].longitude_deg, rows[1].longitude_deg) == pytest.approx((90, -90), abs=1e-12)
    assert (rows[0].angle1, rows[0].angle2) == ("DSC", "DSC")
    assert (rows[1].angle1, rows[1].angle2) == ("ASC", "ASC")
    _forward(result, directions)


@pytest.mark.parametrize(("horizon", "count"), [(44.99999, 2), (45.0, 1), (45.00001, 0)])
def test_horizon_circle_pair_has_known_two_tangent_and_empty_cases(horizon, count):
    directions = {"A": (0, 0), "B": (90, 0)}
    result = _solve(directions, horizon=horizon)
    rows = _horizon_pair(result)
    assert len(rows) == count
    # Orthogonal equatorial directions fix n_x = n_y = sin(h). Near
    # tangency use the explicit latitude solution to check position as well.
    latitude = math.degrees(math.asin(math.sqrt(max(0.0, 1 - 2*math.sin(math.radians(horizon))**2))))
    for row in rows:
        assert row.longitude_deg == pytest.approx(45.0, abs=1e-10)
        if count == 1:
            assert row.latitude_deg == pytest.approx(0.0, abs=1e-10)
            assert row.status == "tangent"
            assert row.intersection_sine == pytest.approx(0.0, abs=1e-12)
        else:
            assert abs(row.latitude_deg) == pytest.approx(latitude, abs=1e-9)
            assert row.status == "crossing"
    _forward(result, directions)


@pytest.mark.parametrize("direction", [-math.inf, math.inf])
def test_roundoff_band_does_not_invent_a_tangent(direction):
    horizon = math.nextafter(45.0, direction)
    result = _solve({"A": (0, 0), "B": (90, 0)}, horizon=horizon)
    assert _horizon_pair(result) == []
    assert not result.coverage_complete
    assert any(
        row.locus1 == row.locus2 == "horizon" and row.status == "ill_conditioned"
        for row in result.diagnostics
    )


def test_individual_horizon_grazing_is_labelled_at_its_limit():
    directions = {"A": (0, 8), "B": (0, 20)}
    result = _solve(directions)
    grazing = {
        (row.angle1, row.angle2): row for row in result.contacts
        if row.angle2 == "horizon_tangent"
    }
    assert grazing["MC", "horizon_tangent"].latitude_deg == pytest.approx(-70.0, abs=1e-10)
    assert grazing["IC", "horizon_tangent"].latitude_deg == pytest.approx(70.0, abs=1e-10)
    assert all(row.status == "tangent" for row in grazing.values())
    _forward(result, directions)


def test_coincident_planes_and_distinct_meridians_have_explicit_diagnostics():
    directions = {"A": (90, 15), "B": (0, 0)}
    geometric = _solve(directions)
    assert any(
        (row.locus1, row.locus2, row.status) == ("meridian", "horizon", "coincident")
        for row in geometric.diagnostics
    )
    assert {
        row.latitude_deg for row in geometric.diagnostics
        if row.status == "polar_contact" and row.locus1 == row.locus2 == "meridian"
    } == {-90.0, 90.0}
    offset = _solve(directions, horizon=-0.5667)
    assert not any(row.status == "coincident" for row in offset.diagnostics)
    assert not any(
        row.angle1 in ("MC", "IC") and row.angle2 in _HORIZON_ANGLES for row in offset.contacts
    )
    _forward(geometric, directions)
    _forward(offset, directions)


def test_exact_celestial_pole_has_an_undefined_meridian_and_stationary_horizon():
    directions = {"A": (75, 90), "B": (30, 5)}
    result = _solve(directions)
    assert any(row.status == "undefined_meridian" and row.body1 == "A" for row in result.diagnostics)
    assert any(row.angle1 == "stationary_horizon" for row in result.contacts)


def test_unresolved_near_parallel_constraints_are_reported():
    result = _solve({"A": (0, 0), "B": (1e-15, 0)})
    assert any(
        row.locus1 == row.locus2 == "horizon" and row.status == "ill_conditioned"
        for row in result.diagnostics
    )


def test_antimeridian_and_input_order_are_stable():
    directions = {"A": (0, 0), "B": (30, 20)}
    first = _solve(directions, gast=270)
    assert first == _solve(dict(reversed(tuple(directions.items()))), gast=-90)
    assert {row.longitude_deg for row in _horizon_pair(first)} == {0.0, 180.0}
    _forward(first, directions)


@pytest.mark.parametrize("horizon", [0.0, -0.5667])
def test_seeded_geometry_sweep_matches_erfa_at_every_contact(horizon):
    sample = random.Random(74364)
    directions = {f"Body {i:02}": (sample.uniform(0, 360), sample.uniform(-85, 85)) for i in range(18)}
    result = _solve(directions, gast=147.325, horizon=horizon)
    assert len(result.contacts) >= 800
    assert all(row.body1 < row.body2 for row in result.contacts)
    assert all(0.0 <= row.intersection_sine <= 1.0 for row in result.contacts)
    _forward(result, directions)


@pytest.mark.parametrize(("kwargs", "message"), [
    ({"jd_ut1": math.inf}, "jd_ut1"),
    ({"gast_deg": math.nan}, "gast_deg"),
    ({"horizon_altitude_deg": -90.0}, "horizon_altitude_deg"),
    ({"horizon_altitude_deg": 89.999999999}, "horizon_altitude_deg"),
])
def test_invalid_scalar_inputs(kwargs, message):
    with pytest.raises(ValueError, match=message):
        fixed_direction_paran_contacts(
            {"A": (10, 20)}, **({"jd_ut1": 2451545.0, "gast_deg": 0.0} | kwargs),
        )


@pytest.mark.parametrize("directions", [{"": (10, 20)}, {"A": (0, 91)}, {"A": (math.nan, 0)}])
def test_invalid_body_inputs(directions):
    with pytest.raises(ValueError):
        _solve(directions)

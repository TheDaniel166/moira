"""Adversarial arithmetic and coverage tests for celestial aspect-to-angle loci."""

from decimal import Decimal, localcontext
from fractions import Fraction
import math

import pytest

import moira.aspect_angle_lines as lines


def _branch(result, angle, offset):
    return next(locus for locus in result.loci if any(
        (r.angle, r.signed_offset_deg) == (angle, offset) for r in locus.readings
    ))


@pytest.mark.parametrize(("declination", "interior"), [(10.1, False), (10.2, True), (30.0, None)])
def test_rounded_grazing_latitude_has_exact_direction_domain(declination, interior):
    result = lines.placidian_aspect_to_angle_lines("Mars", 120.0, declination, 100.0,
                                                   aspects=(60,), angles=("MC",))
    locus = _branch(result, "MC", -60)
    limit = 90.0 - declination
    margin = 90 - Fraction(limit) - Fraction(declination)
    if interior is None:
        assert margin == 0
        expected = "horizon_tangent"
    else:
        assert margin != 0 and (margin > 0) is interior
        expected = "regular" if interior else "always_above"
    assert lines.aspect_angle_point_at(locus, limit).status == expected
    if interior:
        assert any(p.latitude_deg == limit for run in lines.sample_aspect_angle_locus(locus).runs for p in run)


@pytest.mark.parametrize("toward", (0.0, math.inf))
def test_zodiacal_targets_preserve_both_sides_of_greenwich_roundoff(toward):
    body_longitude = math.nextafter(60.0, toward)
    eps = 23.44
    result = lines.zodiacal_aspect_to_angle_lines("Venus", body_longitude, 0.0, obliquity_deg=eps,
                                                 aspects=(60,), angles=("MC", "IC"))
    locus = _branch(result, "MC", -60)
    point = lines.aspect_angle_point_at(locus, 0.0)
    target = float(Fraction(body_longitude) - 60)
    expected = math.degrees(math.atan2(
        math.sin(math.radians(target)) * math.cos(math.radians(eps)), math.cos(math.radians(target)),
    ))
    assert point.status == "regular"
    assert point.longitude_deg == pytest.approx(expected, rel=1e-12, abs=0.0)
    assert point.longitude_deg != 0.0
    assert locus.target_signed_ecliptic_longitude_deg == target


def _precise_sincos(degrees):
    """Evaluate finite input angles without binary64 cancellation."""
    radians = degrees * Decimal("0.017453292519943295769236907684886127134428718885417254561")
    argument_sq = radians * radians
    sine = sin_term = radians
    cosine = cos_term = Decimal(1)
    for n in range(1, 80):
        cos_term *= -argument_sq / ((2 * n - 1) * (2 * n))
        sin_term *= -argument_sq / ((2 * n) * (2 * n + 1))
        sine += sin_term
        cosine += cos_term
    return sine, cosine


def _precise_ecliptic_horizon_error(point, gast, eps, target):
    with localcontext() as ctx:
        ctx.prec = 55
        ts, tc = _precise_sincos(Decimal(gast) + Decimal(point.longitude_deg))
        ps, pc = _precise_sincos(Decimal(point.latitude_deg))
        es, ec = _precise_sincos(Decimal(eps))
        ls, lc = _precise_sincos(Decimal(target))
        # The ecliptic ray belongs in the plane perpendicular to local up.
        # Divide by the length of up's ecliptic projection to recover the
        # angle residual, which is much larger than the horizon height here.
        x, y = pc * tc, pc * ts * ec + ps * es
        error = abs(x * lc + y * ls) / (x * x + y * y).sqrt()
        return math.degrees(math.asin(float(error)))


@pytest.mark.parametrize("hemisphere", [1.0, -1.0])
def test_near_coincident_zodiacal_vertex_cannot_pass_a_false_forward_check(hemisphere):
    eps, gast = 23.44, 71.3
    mirrored = 0.0 if hemisphere > 0.0 else 180.0
    target = 29.0 + mirrored
    result = lines.zodiacal_aspect_to_angle_lines("A", 89.0 + mirrored, gast, obliquity_deg=eps,
                                                 angles=("ASC",), aspects=(60,))
    locus = _branch(result, "ASC", -60)
    # A Greenwich and local-meridian cancellation made the running
    # binary64 check understate the actual error by roughly 180-fold.
    near = lines.aspect_angle_point_at(locus, hemisphere * 66.559999)
    if near.longitude_deg is not None:
        assert _precise_ecliptic_horizon_error(near, gast, eps, target) <= 1e-8
    else:
        assert near.status == "indeterminate_geometry"
    ordinary = lines.aspect_angle_point_at(locus, hemisphere * 66.55)
    assert ordinary.status == "regular"
    assert _precise_ecliptic_horizon_error(ordinary, gast, eps, target) <= 1e-8


def test_adaptive_samples_evaluate_each_latitude_at_most_once(monkeypatch):
    result = lines.placidian_aspect_to_angle_lines("Mars", 170.0, 30.0, 50.0,
                                                   aspects=(60,), angles=("MC",))
    locus = _branch(result, "MC", -60)
    evaluate = lines.aspect_angle_point_at
    evaluated = []

    def counted(branch, lat):
        evaluated.append(lat)
        return evaluate(branch, lat)

    monkeypatch.setattr(lines, "aspect_angle_point_at", counted)
    result = lines.sample_aspect_angle_locus(locus, latitude_step_deg=8.0, longitude_step_deg=1.0,
                                            max_evaluations=140)
    assert len(set(evaluated)) == len(evaluated) == result.evaluations
    assert result.runs[-1][-1].latitude_deg > 59.99
    assert any(p.longitude_deg > 180.0 for run in result.runs for p in run)


def test_collapsed_night_arc_checks_actual_longitude_from_lower_culmination():
    gast = math.nextafter(100.0, math.inf)
    result = lines.placidian_aspect_to_angle_lines("Mars", 120.0, 30.0, gast,
                                                   aspects=(90,), angles=("ASC",))
    locus = _branch(result, "ASC", 90)
    latitude = math.nextafter(60.0, 0.0)
    point = lines.aspect_angle_point_at(locus, latitude)
    # Measure exact longitude error from lower culmination using rationals,
    # then convert to phase. Rounding the hour angle first can erase it.
    if point.longitude_deg is not None:
        defect = abs(Fraction(point.longitude_deg) + Fraction(gast) - 120 + 180)
        assert 90.0 * float(defect) / point.night_semi_arc_deg <= 1e-8
    else:
        assert point.status == "indeterminate_geometry" and abs(point.residual_deg) > 1e-8
    assert lines.aspect_angle_point_at(locus, 59.9).status == "regular"


def test_inexact_zodiacal_coincidence_is_an_unresolved_point():
    eps = 23.44
    result = lines.zodiacal_aspect_to_angle_lines("Venus", 300.0, 0.0, obliquity_deg=eps,
                                                 aspects=(60,), angles=("ASC",))
    locus = _branch(result, "ASC", 60)
    rounded = 90.0 - eps
    assert Fraction(rounded) + Fraction(eps) != 90
    boundary, = [b for b in locus.boundaries if b.status == "coincident_planes"]
    assert boundary.latitude_deg == rounded and not boundary.latitude_is_exact
    point = lines.aspect_angle_point_at(locus, rounded)
    assert point.status == "indeterminate_geometry" and point.longitude_deg is None

"""Zodiacal midpoint axes on celestial meridians and horizons.

Alfred Witte's Planetenbilder und sensitive Punkte (1924, pp. 171–173)
defines the zodiacal midpoint as a symmetry axis. This product projects
its two zero-ecliptic-latitude endpoints onto the fixed-epoch local angles.
"""
from __future__ import annotations

import math
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from sys import float_info
from typing import Literal

from .aspect_angle_lines import (
    _ANGLES,
    Angle,
    AspectAngleEpoch,
    AspectAnglePoint,
    ZodiacalAngleGeometry,
    _angle_epoch,
    _angle_point_at,
    _ecliptic_ray_projection,
    _sample_angle_locus,
    _zodiacal_angle_geometry,
    _zodiacal_target_terms,
)
from .coordinates import normalize_degrees, rot_x_axis
from .midpoints import _midpoint
from .spk_reader import KernelReader

__all__ = [
    "ZodiacalMidpointEndpoint", "ZodiacalMidpointAngleReading",
    "ZodiacalMidpointAngleLocus", "ZodiacalMidpointAxis", "ZodiacalMidpointLineSet",
    "ZodiacalMidpointAngleSamples", "zodiacal_midpoint_to_angle_lines",
    "zodiacal_midpoint_to_angle_lines_at", "midpoint_angle_point_at",
    "sample_midpoint_angle_locus",
]

_Pair = tuple[str, str]
_EndpointRole = Literal["near", "far", "unoriented"]
_SourceIssue = Literal["ecliptic_pole", "indeterminate_geometry"]


@dataclass(frozen=True, slots=True)
class ZodiacalMidpointEndpoint:
    """One ray with normalized longitudes and a cardinal-plus-offset form."""

    longitude_deg: float
    signed_longitude_deg: float
    role: _EndpointRole
    longitude_terms_deg: tuple[int, float]
    longitude_offset_sign: int


@dataclass(frozen=True, slots=True)
class ZodiacalMidpointAngleReading:
    """The endpoint that lies on the stated local angle."""

    angle: Angle
    endpoint: ZodiacalMidpointEndpoint


@dataclass(frozen=True, slots=True)
class ZodiacalMidpointAngleLocus:
    """One geographic branch for a named pair with its complementary readings."""

    pair: _Pair
    geometry: ZodiacalAngleGeometry
    readings: tuple[ZodiacalMidpointAngleReading, ...]


@dataclass(frozen=True, slots=True)
class ZodiacalMidpointAxis:
    """Both rays of one pair, or an unavailable axis if a longitude is undefined."""

    pair: _Pair
    status: Literal["oriented", "exact_opposition", "unavailable"]
    endpoints: tuple[ZodiacalMidpointEndpoint, ...]
    loci: tuple[ZodiacalMidpointAngleLocus, ...]


@dataclass(frozen=True, slots=True)
class ZodiacalMidpointLineSet:
    """Pair axes sharing one frame, with source diagnostics for missing rays."""

    gast_deg: float
    obliquity_deg: float
    axes: tuple[ZodiacalMidpointAxis, ...]
    unavailable_bodies: tuple[tuple[str, _SourceIssue], ...] = ()
    epoch: AspectAngleEpoch | None = None


@dataclass(frozen=True, slots=True)
class ZodiacalMidpointAngleSamples:
    """Unwrapped sampled runs, gaps, and the number of distinct latitude solves."""

    locus: ZodiacalMidpointAngleLocus
    runs: tuple[tuple[AspectAnglePoint, ...], ...]
    gaps: tuple[AspectAnglePoint, ...]
    evaluations: int
    complete: bool


def _selection(pairs: Sequence[_Pair], angles: Sequence[Angle]) -> tuple[tuple[_Pair, ...], tuple[Angle, ...]]:
    selected = set()
    for pair in pairs:
        if not isinstance(pair, Sequence) or isinstance(pair, (str, bytes)) or len(pair) != 2:
            raise ValueError("each pair must contain two body identities")
        first, second = pair
        if any(not isinstance(body, str) or not body.strip() for body in (first, second)):
            raise ValueError("body identities must be nonempty strings")
        if first == second:
            raise ValueError("pair members must be distinct")
        named = (first, second) if first < second else (second, first)
        if named in selected:
            raise ValueError("pairs must be distinct regardless of member order")
        selected.add(named)
    if not selected:
        raise ValueError("select at least one pair")
    chosen = tuple(angles)
    if not chosen or any(angle not in _ANGLES for angle in chosen) or len(set(chosen)) != len(chosen):
        raise ValueError("angles must select distinct members of MC, IC, ASC, and DSC")
    return tuple(sorted(selected)), chosen


def _endpoint(value: Fraction, role: _EndpointRole) -> ZodiacalMidpointEndpoint:
    signed, terms, side = _zodiacal_target_terms(value)
    return ZodiacalMidpointEndpoint(normalize_degrees(signed), signed, role, terms, side)


def _projected_angle(x: Fraction, y: Fraction) -> Fraction:
    # Keep the small angle separate from its cardinal quadrant. Evaluate
    # the ratio with exact components before calling atan on a number <= 1.
    if abs(y) <= abs(x):
        cardinal, ratio = (0 if x > 0 else 180), y / x
    else:
        cardinal, ratio = (90 if y > 0 else -90), -x / y
    small = float(ratio)
    if abs(small) < float_info.min:
        # Preserve the signed linear term when conversion to radians
        # would discard a ratio that can still affect the selected side.
        return cardinal + ratio * Fraction(math.degrees(1.0))
    return cardinal + Fraction(math.degrees(math.atan(small)))


def _projected_midpoint(
    left: tuple[Fraction, Fraction], right: tuple[Fraction, Fraction],
) -> tuple[Fraction, bool]:
    ax, ay = left
    bx, by = right
    # Multiplying the planar directions gives the sum of their angles.
    # The half-sum ray and its antipode are therefore obtained without
    # cancelling two independently rounded inverse trigonometric results.
    xx, yy, xy, yx = ax * bx, ay * by, ax * by, ay * bx
    axis = (_projected_angle(xx - yy, xy + yx) % 360) / 2
    dot, cross = xx + yy, xy - yx
    if dot < 0 and cross == 0:
        return axis, True

    relative = (axis - _projected_angle(ax, ay) + 180) % 360 - 180
    if dot >= 0:
        # The near endpoint is within 45° of the first direction.
        use_axis = abs(relative) < 90
    else:
        # For separations near 180°, both endpoints are near 90° from
        # the first direction. The determinant selects the side uniquely.
        use_axis = (relative > 0) == (cross > 0)
    return (axis if use_axis else axis + 180), False


def _exact_ecliptic_projection(xyz, eps):
    projection, status = _ecliptic_ray_projection(xyz, eps)
    if status == "indeterminate_geometry":
        return None, status
    # Preserve antiparallelism in the supplied components and the
    # rotation coefficients even when the bodies have different ranges.
    _, cosine, sine = map(Fraction, rot_x_axis(math.radians(eps))[1])
    x, y, z = map(Fraction, xyz)
    direction = (x, cosine * y + sine * z)
    if direction == (0, 0):
        return None, "ecliptic_pole"
    if projection is None:
        return None, "indeterminate_geometry"
    return direction, "regular"


def _midpoint_from_longitudes(left: Fraction, right: Fraction) -> tuple[Fraction, bool]:
    return _midpoint(left, right), abs(left - right) == 180


def _midpoint_endpoints(middle: Fraction, opposition: bool) -> tuple[ZodiacalMidpointEndpoint, ZodiacalMidpointEndpoint]:
    opposite = (middle + 180) % 360
    near = _endpoint(middle, "unoriented" if opposition else "near")
    far = _endpoint(opposite, "unoriented" if opposition else "far")
    # Order the two rays independently of their near/far orientation.
    return (near, far) if middle < opposite else (far, near)


def _midpoint_angle_groups(
    endpoints: tuple[ZodiacalMidpointEndpoint, ZodiacalMidpointEndpoint],
    angles: tuple[Angle, ...],
) -> Iterator[tuple[Literal["MC", "ASC"], ZodiacalMidpointEndpoint, tuple[ZodiacalMidpointAngleReading, ...]]]:
    """Associate each canonical ray with its requested angle readings."""
    first, second = endpoints
    for primary, alternate in (("MC", "IC"), ("ASC", "DSC")):
        if primary not in angles and alternate not in angles:
            continue
        for target, antipode in ((first, second), (second, first)):
            readings = []
            if primary in angles:
                readings.append(ZodiacalMidpointAngleReading(primary, target))
            if alternate in angles:
                readings.append(ZodiacalMidpointAngleReading(alternate, antipode))
            yield primary, target, tuple(readings)


def _axis(
    pair: _Pair, midpoint: tuple[Fraction, bool] | None, gast: float, eps: float, angles: tuple[Angle, ...],
) -> ZodiacalMidpointAxis:
    if midpoint is None:
        return ZodiacalMidpointAxis(pair, "unavailable", (), ())
    middle, opposition = midpoint
    endpoints = _midpoint_endpoints(middle, opposition)
    loci = []
    for primary, target, readings in _midpoint_angle_groups(endpoints, angles):
        ray = _zodiacal_angle_geometry(
            target.signed_longitude_deg, primary, gast, eps, longitude_terms_deg=target.longitude_terms_deg,
            longitude_offset_sign=target.longitude_offset_sign,
        )
        loci.append(ZodiacalMidpointAngleLocus(pair, ray, readings))
    return ZodiacalMidpointAxis(pair, "exact_opposition" if opposition else "oriented", endpoints, tuple(loci))

def zodiacal_midpoint_to_angle_lines(
    ecliptic_longitudes_deg: Mapping[str, float],
    pairs: Sequence[_Pair],
    gast_deg: float,
    *,
    obliquity_deg: float,
    angles: Sequence[Angle] = _ANGLES,
) -> ZodiacalMidpointLineSet:
    """Map explicit pairs of apparent tropical longitudes at one fixed epoch.

    GAST, true obliquity and the input longitudes share a frame and epoch.
    The two rays are useful even at exact opposition, when near and far
    are ambiguous. A complementary angle reading shares its geometry with
    the opposing ray on the canonical MC or ASC.
    """
    selected, angles = _selection(pairs, angles)
    if not math.isfinite(gast_deg):
        raise ValueError("gast_deg must be finite")
    if not 0.0 < obliquity_deg < 90.0:
        raise ValueError("obliquity_deg must be in (0, 90)")
    longitudes = {}
    for body in sorted({body for pair in selected for body in pair}):
        if body not in ecliptic_longitudes_deg or not math.isfinite(ecliptic_longitudes_deg[body]):
            raise ValueError(f"{body}: supply a finite ecliptic longitude")
        # Keep the input's exact binary value through the half sum and the
        # opposition decision. A rounded longitude difference can be 180
        # even when the shorter arc is unique.
        longitudes[body] = Fraction(ecliptic_longitudes_deg[body]) % 360
    axes = []
    for pair in selected:
        left, right = (longitudes[body] for body in pair)
        midpoint = _midpoint_from_longitudes(left, right)
        axes.append(_axis(pair, midpoint, gast_deg, obliquity_deg, angles))
    return ZodiacalMidpointLineSet(gast_deg, obliquity_deg, tuple(axes))


def zodiacal_midpoint_to_angle_lines_at(
    pairs: Sequence[_Pair],
    jd_ut1: float,
    *,
    reader: KernelReader | None = None,
    angles: Sequence[Angle] = _ANGLES,
) -> ZodiacalMidpointLineSet:
    """Capture each apparent geocentric input once at a shared UT1/TT epoch."""
    from .planets import planet_at

    selected, angles = _selection(pairs, angles)
    reader, epoch, gast, eps = _angle_epoch(jd_ut1, reader)
    projections = {}
    issues = []
    for body in sorted({body for pair in selected for body in pair}):
        position = planet_at(body, jd_ut1, reader=reader, jd_tt=epoch.jd_tt, frame="cartesian")
        xyz = (position.x, position.y, position.z)
        direction, status = _exact_ecliptic_projection(xyz, eps)
        if direction is None:
            issues.append((body, status))
        else:
            projections[body] = direction
    axes = []
    for first, second in selected:
        midpoint = (_projected_midpoint(projections[first], projections[second])
                    if first in projections and second in projections else None)
        axes.append(_axis((first, second), midpoint, gast, eps, angles))
    return ZodiacalMidpointLineSet(gast, eps, tuple(axes), tuple(issues), epoch)


def midpoint_angle_point_at(locus: ZodiacalMidpointAngleLocus, latitude_deg: float) -> AspectAnglePoint:
    """Solve a branch at a latitude and check its canonical angle's longitude."""
    return _angle_point_at(locus.geometry, latitude_deg)


def sample_midpoint_angle_locus(
    locus: ZodiacalMidpointAngleLocus,
    *,
    latitude_step_deg: float = 2.0,
    longitude_step_deg: float = 10.0,
    max_evaluations: int = 4096,
) -> ZodiacalMidpointAngleSamples:
    """Sample the analytic branch with unwrapped runs and an evaluation budget."""
    return ZodiacalMidpointAngleSamples(locus, *_sample_angle_locus(
        locus.geometry, latitude_step_deg, longitude_step_deg, max_evaluations,
    ))

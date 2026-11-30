"""Timed transits to a frozen relocated horizon or meridian in one celestial frame."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

from ._angular_search import (
    AngularSearchEvidence,
    AngularSearchGap,
    clipped_clock_window,
    clock_epoch_is_valid,
    require_interval_geometry,
    source_error_reason,
    source_evidence,
    source_search,
    tt_bounds,
    validate_search,
)
from ._event_search.astronomy import dot
from ._event_search.frames import Differential
from ._event_search.intervals import EnclosureUnavailable, Interval
from ._event_search.isolation import Signal, isolate
from .coordinates import (
    Vec3,
    mat_mul,
    mat_vec_mul,
    nutation_matrix_equatorial,
    precession_matrix_equatorial,
)
from .julian import apparent_sidereal_time
from .obliquity import nutation, true_obliquity
from .phenomena import _bisection_root
from .planets import planet_at
from .spk_reader import KernelReader, OutOfRangeError

Angle = Literal["MC", "IC", "ASC", "DSC"]
Projection = Literal["in_mundo", "in_zodiaco"]
_ANGLES = ("MC", "IC", "ASC", "DSC")
_PADDING_DAYS = 2.0 / 86400.0
_GEOMETRY_GUARD = 64.0 * math.ulp(1.0)
_SOURCE_FAILURES = (EnclosureUnavailable, OutOfRangeError)


@dataclass(frozen=True, slots=True)
class FrozenRelocatedAxes:
    """Reference epoch and site defining a fixed geometric horizon and meridian."""

    jd_ut1: float
    jd_tt: float
    latitude_deg: float
    longitude_deg: float
    local_sidereal_deg: float
    obliquity_deg: float


@dataclass(frozen=True, slots=True)
class RelocatedAngleArrival:
    """A bracketed crossing of one frozen angle with a forward angular residual.

    Direction is the sign of the time derivative of the plane's signed dot
    product, separate from the angle's anatomical branch.
    """

    angle: Angle
    jd_ut1: float
    lower_jd_ut1: float
    upper_jd_ut1: float
    direction: Literal["increasing", "decreasing"]
    residual_deg: float


@dataclass(frozen=True, slots=True)
class RelocatedAngleArrivalResult:
    """Timed arrivals and coverage of the requested closed UT1 window.

    A pre-anchor portion is outside the transit domain. Relevant meridian and
    horizon gaps describe where a post-anchor completeness claim is unavailable.
    """

    body: str
    projection: Projection
    axes: FrozenRelocatedAxes
    requested_jd_ut1: tuple[float, float]
    searched_jd_ut1: tuple[float, float] | None
    arrivals: tuple[RelocatedAngleArrival, ...]
    meridian_gaps: tuple[AngularSearchGap, ...]
    horizon_gaps: tuple[AngularSearchGap, ...]
    evidence: AngularSearchEvidence

    @property
    def complete(self) -> bool:
        """Whether the entire requested window is in scope and settled."""
        return self.searched_jd_ut1 == self.requested_jd_ut1 and not (self.meridian_gaps or self.horizon_gaps)


def _true_equator(jd_tt):
    return mat_mul(nutation_matrix_equatorial(jd_tt), precession_matrix_equatorial(jd_tt))


def _dot(left: Vec3, right: Vec3) -> float:
    return math.fsum(a * b for a, b in zip(left, right))


def _project(vector: Vec3, pole: Vec3) -> Vec3:
    normal = _dot(vector, pole)
    return tuple(value - normal * axis for value, axis in zip(vector, pole))


def _inertial_enclosure(astronomy, body, lower, upper):
    tt = tt_bounds(astronomy, lower, upper)
    mid = (tt.lo + tt.hi) / 2.0
    jet = Differential(tt, Interval.point(1.0), Interval.point(mid), (tt - mid).magnitude)
    astronomy.meter.tick("evaluations")
    try:
        return astronomy._apparent(body, jet)
    except OutOfRangeError as exc:
        reason = ("emission_coverage_requires_subdivision" if upper - lower > 1.0 / 1440.0
                  else "emission_coverage_unavailable")
        raise EnclosureUnavailable(reason) from exc
    except EnclosureUnavailable:
        raise
    except ValueError as exc:
        require_interval_geometry(exc)


def _resolve_plane(astronomy, inertial, pointed, normal, discriminator, requested, start, end, *, proof_window=None):
    def enclose(axis, a, b):
        return dot(inertial(a, b), axis)

    @lru_cache(maxsize=4096)
    def signal(a, b, _coarse):
        value = enclose(normal, a, b)
        clock = astronomy.clock.jet(a, b)
        tt = clock.value
        center = None
        if value.centered and clock.centered:
            center = value.center + value.rate * (clock.center - (tt.lo + tt.hi) / 2.0)
        return Signal(value.value, value.rate * clock.rate, center)

    if math.hypot(*normal) <= _GEOMETRY_GUARD:
        return (), (AngularSearchGap(start, end, "angle_plane_coincides_with_projection"),)

    if proof_window is None:
        proof_window = (start - _PADDING_DAYS, end + _PADDING_DAYS)
    proof_start, proof_end = proof_window
    isolation = isolate(signal, proof_start, proof_end, step=1.0, tolerance=0.25, meter=astronomy.meter)
    gaps = [AngularSearchGap(max(a, start), min(b, end), reason)
            for a, b, reason in isolation.unresolved if a <= end and b >= start]
    arrivals = []

    def scalar(jd):
        raw, norm = pointed(jd, normal)
        return raw / norm if norm > _GEOMETRY_GUARD else math.nan

    for i, root in enumerate(isolation.roots):
        if root.lower > end or root.upper < start:
            continue
        lower = root.lower - _PADDING_DAYS
        upper = root.upper + _PADDING_DAYS
        if i:
            lower = max(lower, (isolation.roots[i - 1].upper + root.lower) / 2.0)
        if i + 1 < len(isolation.roots):
            upper = min(upper, (root.upper + isolation.roots[i + 1].lower) / 2.0)
        lower = max(lower, proof_start)
        upper = min(upper, proof_end)
        gap = None
        try:
            proof = signal(lower, upper, False)
            left, right = signal(lower, lower, False), signal(upper, upper, False)
            sign = 0
            if proof.center is not None:
                if proof.rate.lo > 0.0 and left.value.hi < 0.0 < right.value.lo:
                    sign = 1
                elif proof.rate.hi < 0.0 and right.value.hi < 0.0 < left.value.lo:
                    sign = -1
            side = enclose(discriminator, lower, upper).value
            if not sign:
                gap = "crossing_existence_or_multiplicity_unresolved"
            elif side.lo <= _GEOMETRY_GUARD and side.hi >= -_GEOMETRY_GUARD:
                gap = "indeterminate_angle_branch"
            elif not sign * scalar(lower) < 0.0 < sign * scalar(upper):
                gap = "point_reducer_disagrees_with_crossing_witness"
            else:
                jd = _bisection_root(scalar, lower, upper, tol=2.0 * math.ulp(lower))
                adjacent = (math.nextafter(jd, lower), jd, math.nextafter(jd, upper))
                jd = min(adjacent, key=lambda t: abs(scalar(t)))
                forward = scalar(jd)
                residual = math.degrees(math.asin(max(-1.0, min(1.0, forward))))
                angle = requested[0] if side.lo > _GEOMETRY_GUARD else requested[1]
                at_boundary = root.lower <= start <= root.upper or root.lower <= end <= root.upper
                exact_boundary = jd in (start, end) and forward == 0.0
                if not math.isfinite(forward) or abs(residual) > 1e-7:
                    gap = "forward_residual_exceeds_tolerance"
                elif angle is not None and at_boundary and not exact_boundary:
                    gap = "boundary_ownership_unresolved"
                elif angle is not None and start <= jd <= end:
                    arrivals.append(RelocatedAngleArrival(
                        angle, jd, lower, upper, "increasing" if sign > 0 else "decreasing", residual,
                    ))
        except _SOURCE_FAILURES as exc:
            gap = source_error_reason(exc)
        if gap is not None:
            gaps.append(AngularSearchGap(max(root.lower, start), min(root.upper, end), gap))
    return tuple(arrivals), tuple(sorted(gaps, key=lambda g: (g.lower_jd_ut1, g.upper_jd_ut1, g.reason)))


def relocated_angle_arrivals(
    body: str,
    anchor_jd_ut1: float,
    latitude_deg: float,
    longitude_deg: float,
    start_jd_ut1: float,
    end_jd_ut1: float,
    *,
    projection: Projection = "in_mundo",
    angles: Sequence[Angle] = _ANGLES,
    reader: KernelReader | None = None,
) -> RelocatedAngleArrivalResult:
    """Isolate transits of an apparent geocentric direction to frozen relocated axes.

    In mundo uses the body's full direction. In zodiaco projects that direction
    onto the reference epoch's true ecliptic. Both remove the moving
    true-of-date frame before comparing with the fixed reference frame.
    The domain is 1900–2100 UT1, up to 366 days after clipping to the anchor.
    The search includes an anchor at the requested upper endpoint. Padding
    for numerical witnesses is clipped to the supported clock domain.
    Only simple crossings with a branch and forward residual are published.
    """
    validate_search(body, start_jd_ut1, end_jd_ut1, max_days=366.0)
    if not clock_epoch_is_valid(anchor_jd_ut1):
        raise ValueError("anchor_jd_ut1 must be a finite epoch in 1900–2100 UT1")
    if not (math.isfinite(latitude_deg) and -90.0 < latitude_deg < 90.0 and math.isfinite(longitude_deg)):
        raise ValueError("location requires a nonpolar latitude and finite east longitude")
    if projection not in ("in_mundo", "in_zodiaco"):
        raise ValueError("projection must be in_mundo or in_zodiaco")
    if not angles or any(angle not in _ANGLES for angle in angles) or len(set(angles)) != len(angles):
        raise ValueError("angles must select distinct members of MC, IC, ASC, DSC")

    longitude_deg = longitude_deg % 360.0
    if longitude_deg >= 180.0:
        longitude_deg -= 360.0
    start = max(start_jd_ut1, anchor_jd_ut1)
    end = end_jd_ut1
    with source_search(reader, "relocated_angle_arrivals") as astronomy:
        jd_tt = astronomy.context.epoch(anchor_jd_ut1).epoch_tt
        eps = true_obliquity(jd_tt)
        dpsi, _ = nutation(jd_tt)
        gast = apparent_sidereal_time(anchor_jd_ut1, dpsi, eps, jd_tt)
        lst = (gast + longitude_deg) % 360.0
        axes = FrozenRelocatedAxes(anchor_jd_ut1, jd_tt, latitude_deg, longitude_deg, lst, eps)
        searched = (start, end) if start <= end else None
        meridian, horizon, meridian_gaps, horizon_gaps = (), (), (), ()
        if searched is not None:
            proof_window = clipped_clock_window(start - _PADDING_DAYS, end + _PADDING_DAYS)
            phi, theta, epsilon = map(math.radians, (latitude_deg, lst, eps))
            east = (-math.sin(theta), math.cos(theta), 0.0)
            meridian_axis = (math.cos(theta), math.sin(theta), 0.0)
            up = (math.cos(phi) * meridian_axis[0], math.cos(phi) * meridian_axis[1], math.sin(phi))
            natal_to_icrs = tuple(zip(*_true_equator(jd_tt)))
            pole = (0.0, -math.sin(epsilon), math.cos(epsilon))

            def inertial_axis(axis):
                frozen = _project(axis, pole) if projection == "in_zodiaco" else axis
                return mat_vec_mul(natal_to_icrs, frozen)

            east_axis, transit_axis, up_axis = map(inertial_axis, (east, meridian_axis, up))
            inertial_pole = mat_vec_mul(natal_to_icrs, pole)

            @lru_cache(maxsize=4096)
            def inertial(a, b):
                return _inertial_enclosure(astronomy, body, a, b)

            @lru_cache(maxsize=256)
            def point(jd):
                astronomy.meter.tick("evaluations")
                epoch = astronomy.context.epoch(jd)
                xyz = planet_at(body, jd, reader=astronomy.reader, jd_tt=epoch.epoch_tt, frame="cartesian")
                direction = mat_vec_mul(tuple(zip(*_true_equator(epoch.epoch_tt))), (xyz.x, xyz.y, xyz.z))
                length = math.hypot(*direction)
                direction = tuple(value / length for value in direction)
                projected = _project(direction, inertial_pole) if projection == "in_zodiaco" else direction
                return direction, math.hypot(*projected)

            def pointed(jd, normal):
                direction, norm = point(jd)
                return _dot(direction, normal), norm

            for positive, negative, normal, side in (
                ("MC", "IC", east_axis, transit_axis), ("ASC", "DSC", up_axis, east_axis),
            ):
                branches = tuple(angle if angle in angles else None for angle in (positive, negative))
                if branches == (None, None):
                    continue
                events, gaps = _resolve_plane(
                    astronomy, inertial, pointed, normal, side, branches, start, end, proof_window=proof_window,
                )
                if positive == "MC":
                    meridian, meridian_gaps = events, gaps
                else:
                    horizon, horizon_gaps = events, gaps

        return RelocatedAngleArrivalResult(
            body, projection, axes, (start_jd_ut1, end_jd_ut1), searched,
            tuple(sorted(meridian + horizon, key=lambda event: (event.jd_ut1, event.angle))),
            meridian_gaps, horizon_gaps, source_evidence(astronomy),
        )

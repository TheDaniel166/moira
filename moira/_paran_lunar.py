"""Bounded one-dimensional isolation of finite-distance lunar contacts.

The calling geometry supplies a sea-level WGS-84 observer following a circle
on the unit sphere of geodetic normals. The residual is sine altitude minus a
constant. Bounds and rounding allowances used by the isolation are documented
at the lunar admission point in moira.paran_contacts.
"""
from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

# Conservative allowances for the serving binary64 sightline reduction.
_EVALUATION_SLACK = 2e-13
_SECOND_DERIVATIVE_BOUND = 2.0
_MIN_INTERVAL_RAD = 2e-7
_ROOT_WIDTH_RAD = 1e-11
_MAX_INTERVALS = 4096


@dataclass(frozen=True, slots=True)
class _RootBracket:
    """A unique root enclosed by its circle parameters in radians."""

    start: float
    end: float

    @property
    def midpoint(self) -> float:
        return (self.start + self.end) / 2.0


def _bisect(
    evaluate: Callable[[float], float], left: float, right: float, left_value: float, slope_floor: float,
) -> _RootBracket:
    while right - left > _ROOT_WIDTH_RAD:
        mid = (left + right) / 2.0
        value = evaluate(mid)
        if abs(value) <= _EVALUATION_SLACK:
            radius = (abs(value) + _EVALUATION_SLACK) / slope_floor
            return _RootBracket(max(left, mid - radius), min(right, mid + radius))
        if (value > 0.0) == (left_value > 0.0):
            left, left_value = mid, value
        else:
            right = mid
    return _RootBracket(left, right)


def _slope_floor(left_value: float, right_value: float, width: float) -> float:
    # Every derivative is within M * width of the true secant slope.
    return (abs(right_value - left_value) - 2.0 * _EVALUATION_SLACK) / width - _SECOND_DERIVATIVE_BOUND * width


def _recover_boundary_roots(
    evaluate: Callable[[float], float], roots: list[_RootBracket], unresolved: list[_RootBracket],
) -> list[_RootBracket]:
    """Resolve roots on shared subdivision edges using straddling intervals."""
    groups: list[_RootBracket] = []
    for box in sorted(unresolved, key=lambda row: row.start):
        if groups and groups[-1].end == box.start:
            groups[-1] = _RootBracket(groups[-1].start, box.end)
        else:
            groups.append(box)
    if len(groups) > 1 and abs(groups[-1].end - groups[0].start - math.tau) < 1e-14:
        last = groups.pop()
        groups[0] = _RootBracket(last.start - math.tau, groups[0].end)

    remaining: list[_RootBracket] = []
    for box in groups:
        padding = (box.end - box.start) / 2.0
        left, right = box.start - padding, box.end + padding
        if right - left >= math.tau or any(
            left <= root.end + shift and root.start + shift <= right
            for root in roots for shift in (-math.tau, 0.0, math.tau)
        ):
            remaining.append(box)
            continue
        fl, fr = evaluate(left), evaluate(right)
        floor = _slope_floor(fl, fr, right - left)
        if floor > 0.0 and min(abs(fl), abs(fr)) > _EVALUATION_SLACK and (fl > 0.0) != (fr > 0.0):
            root = _bisect(evaluate, left, right, fl, floor)
            if box.start <= root.start and root.end <= box.end:
                roots.append(root)
                continue
        remaining.append(box)
    return remaining


def _isolate_circle_roots(
    evaluate: Callable[[float], float],
) -> tuple[list[_RootBracket], list[_RootBracket]]:
    """Separate unique roots and unresolved intervals on one full circle."""
    # Start off the cardinal phases. Closing the circle with the original
    # sample makes the seam a shared endpoint even at machine precision.
    start = math.pi / 16
    phases = [start + i * math.tau / 8.0 for i in range(9)]
    values = [evaluate(phase) for phase in phases[:-1]]
    values.append(values[0])
    pending = list(zip(phases[:-1], phases[1:], values[:-1], values[1:], strict=True))
    roots: list[_RootBracket] = []
    unresolved: list[_RootBracket] = []
    examined = 0
    while pending and examined < _MAX_INTERVALS:
        left, right, fl, fr = pending.pop()
        examined += 1
        width = right - left
        # The error of linear interpolation is <= M * width² / 8.
        exclusion = _EVALUATION_SLACK + _SECOND_DERIVATIVE_BOUND * width**2 / 8.0
        if min(fl, fr) > exclusion or max(fl, fr) < -exclusion:
            continue
        floor = _slope_floor(fl, fr, width)
        if floor > 0.0 and min(abs(fl), abs(fr)) > _EVALUATION_SLACK:
            if (fl > 0.0) != (fr > 0.0):
                roots.append(_bisect(evaluate, left, right, fl, floor))
            continue
        if width <= _MIN_INTERVAL_RAD:
            unresolved.append(_RootBracket(left, right))
            continue
        mid = (left + right) / 2.0
        fm = evaluate(mid)
        pending.append((mid, right, fm, fr))
        pending.append((left, mid, fl, fm))
    unresolved.extend(_RootBracket(left, right) for left, right, _, _ in pending)
    return roots, _recover_boundary_roots(evaluate, roots, unresolved)


def _lunar_horizon_branch(east: Callable[[float], float]) -> Literal["ASC", "DSC"] | None:
    """Determine the sign of the fixed-epoch longitude derivative."""
    step = 1e-6
    slope = (east(step) - east(-step)) / (2.0 * step)
    uncertainty = _EVALUATION_SLACK / step + _SECOND_DERIVATIVE_BOUND * step / 2.0
    if abs(slope) <= uncertainty:
        return None
    return "ASC" if slope > 0.0 else "DSC"

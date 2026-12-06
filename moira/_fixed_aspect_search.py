"""Private bounded search of one admitted mover against fixed coordinates.

The caller owns body admission, time/frame provenance, and coverage. One
canonical longitude memo and stationary-point scan serve every target.
Completeness means completion of the declared finite scan, not an enclosure
proof that an arbitrary function has no additional roots between samples.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction
from operator import sub


@dataclass(frozen=True, slots=True)
class _FixedScanPolicy:
    """Explicit finite scan, root, angular and work controls."""

    step_days: float
    time_tolerance_days: float
    angular_tolerance_deg: float
    curvature_tolerance_deg: float
    max_evaluations: int
    max_subdivisions: int
    max_depth: int
    velocity_step_days: float
    stationary_rate_tolerance: float


@dataclass(frozen=True, slots=True)
class _ContactBracket:
    """Adjacent representable epochs and the interpolated root within them."""

    low: float
    high: float
    fraction: Fraction = Fraction(0)

    def interpolate(self, low_value, high_value):
        return Fraction(low_value) + self.fraction * (Fraction(high_value) - Fraction(low_value))


@dataclass(frozen=True, slots=True)
class _FixedPass:
    """One isolated exact root and its directed branch and motion witness."""

    target_index: int
    jd_ut1: float
    directed_angle_deg: float
    motion: str
    residual_deg: float
    bracket: _ContactBracket | None = None


@dataclass(frozen=True, slots=True)
class _FixedWindow:
    """Connected directed-branch orb interval, including clipped boundaries."""

    target_index: int
    start: float
    end: float
    entry_status: str
    exit_status: str


@dataclass(frozen=True, slots=True)
class _FixedScanResult:
    """Finite scan result, immutable evidence and explicit incompleteness."""

    passes: tuple[_FixedPass, ...]
    windows: tuple[_FixedWindow, ...]
    evaluations: int
    subdivisions: int
    complete: bool
    reasons: tuple[str, ...]
    scanned_intervals: tuple[tuple[float, float], ...]
    extrema: tuple[float, ...] = ()


class _ScanBudgetExhausted(RuntimeError):
    """Private control signal; never converted into a successful empty scan."""


class _UnresolvedMotion(ValueError):
    """The sampled phase cannot witness motion at the requested epoch."""


def _delta(a, b):
    delta = a - b
    if delta >= 180:
        return (a - 360) - b
    if delta < -180:
        return a - (b - 360)
    return delta


def _bisect_scalar(function, low, high, time_tolerance, value_tolerance, *, in_orb=False):
    """Refine a bracket, optionally returning its certified nonpositive side."""
    flo, fhi = function(low), function(high)
    if flo == 0:
        return low
    if fhi == 0:
        return high
    if flo * fhi > 0:
        raise ValueError("root is not bracketed")
    for _ in range(90):
        middle = low / 2 + high / 2
        fm = function(middle)
        if fm == 0 or (not in_orb and abs(fm) <= value_tolerance and high - low <= time_tolerance):
            return middle
        if middle in (low, high):
            if in_orb:
                time, value = (low, flo) if flo < 0 else (high, fhi)
            else:
                time, value = min(((low, flo), (high, fhi)), key=lambda pair: abs(pair[1]))
            if abs(value) <= value_tolerance:
                return time
            raise ValueError("root below time representation or angular tolerance")
        if flo * fm <= 0:
            high, fhi = middle, fm
        else:
            low, flo = middle, fm
        if in_orb and high - low <= time_tolerance:
            time, value = (low, flo) if flo < 0 else (high, fhi)
            if abs(value) <= value_tolerance:
                return time
    raise ValueError("root refinement did not converge")


def _linear_contact(coordinate, target, low, high, tolerance):
    """Return the closest signed witness and the final root bracket."""
    below = coordinate(low) < target
    while low < (middle := low + (high - low) / 2) < high:
        value = coordinate(middle)
        if value == target:
            return middle, _ContactBracket(middle, middle)
        if (value < target) == below:
            low = middle
        else:
            high = middle
    candidates = [
        (abs(value - target), jd) for jd in (low, high)
        if ((value := coordinate(jd)) == target or target == 0
            or (value != 0 and (value < 0) == (target < 0)))
    ]
    if candidates and (best := min(candidates))[0] <= tolerance:
        left = Fraction(coordinate(low)) - Fraction(target)
        right = Fraction(coordinate(high)) - Fraction(target)
        return best[1], _ContactBracket(low, high, -left / (right - left))
    raise ValueError("signed contact below time representation or angular tolerance")


def _linear_extremum(coordinate, left, center, right, *, maximum):
    """Refine the actual coordinate value within an isolated turning bracket."""
    sense = 1 if maximum else -1
    best, best_value = center, sense * coordinate(center)
    for _ in range(90):
        third = (right - left) / 3
        a, b = left + third, right - third
        if not left < a < b < right:
            break
        fa, fb = sense * coordinate(a), sense * coordinate(b)
        if max(fa, fb) > best_value:
            best, best_value = (a, fa) if fa >= fb else (b, fb)
        if fa <= fb:
            left = a
        if fb <= fa:
            right = b
    return best


def _orb_windows(residual, times, orb, target_index, start_clip, end_clip, policy, reasons, *, exact_phase):
    """Build connected windows from inclusive samples and bracketed transitions."""
    def distance_from_edge(t):
        return abs(residual(t)) - orb

    def boundary(a, b, outside, inside):
        exterior, interior = residual(outside), residual(inside)
        if abs(exterior - interior) < 180:
            # The exterior sample identifies the edge. A near-exact pass can
            # lie close to the opposite edge of a narrow window.
            sign = 1 if exterior > 0 else -1

            def edge_residual(t):
                return sign * residual(t) - orb
        else:
            # Across the antipodal sign seam the absolute distance remains
            # continuous.
            edge_residual = distance_from_edge
        # Resolve the edges on the scale of the requested orb, including
        # windows narrower than the ordinary angular tolerance.
        tolerance = min(policy.angular_tolerance_deg, orb / 4)
        try:
            edge = _bisect_scalar(
                edge_residual, a, b, policy.time_tolerance_days, tolerance, in_orb=True,
            )
            if distance_from_edge(edge) <= 0:
                return edge
        except ValueError:
            pass
        reasons.add("unresolved_orb_boundary")
        return None

    low, high = times[0], times[-1]
    previous_value = distance_from_edge(low)
    start = low if previous_value <= 0 else None
    entry_status = "found" if previous_value == 0 else start_clip
    for a, b in zip(times, times[1:]):
        value = distance_from_edge(b)
        if previous_value > 0 >= value:
            start = boundary(a, b, a, b)
            entry_status = "found"
        elif previous_value <= 0 < value:
            end = boundary(a, b, b, a)
            if start is not None and end is not None:
                if start == end and previous_value < 0:
                    reasons.add("unresolved_orb_boundary")
                    if exact_phase:
                        yield _FixedWindow(target_index, start, end, entry_status, "found")
                else:
                    yield _FixedWindow(target_index, start, end, entry_status, "found")
            start = None
        previous_value = value
    if start == high and previous_value < 0:
        reasons.add("unresolved_orb_boundary")
        if exact_phase:
            yield _FixedWindow(target_index, high, high, entry_status, end_clip)
    elif start is not None:
        yield _FixedWindow(target_index, start, high, entry_status, "found" if previous_value == 0 else end_clip)


def _scan_fixed_aspects(
    evaluator, targets, intervals, policy, *, exact_phase=False, phase_motion=None, linear=False,
    refine_contacts=False,
):
    """Search directed ``(longitude, angle, orb)`` targets on covered intervals.

    Each interval is ``(start, end, start_clip_status, end_clip_status)``.
    Root and orb searches never leave it. Stationary touches are accepted
    only after refining a zero of the finite-difference angular velocity and
    verifying the exact residual. Unresolved extrema are reported explicitly.
    Exact phase preserves the caller's arithmetic through orb comparisons.
    A composite mover may supply signed and total component travel between
    adjacent evaluations to detect motion that aliases on the full circle.
    Linear mode searches signed scalar levels (zero angle and orb), with no
    wrap or offset, and returns the resolved extrema used to isolate contacts.
    Refined contacts resolve circular extrema and return final root brackets.
    """
    if linear and any(angle != 0 or orb != 0 for _, angle, orb in targets):
        raise ValueError("linear contacts require zero angle and orb")
    exact_phase = exact_phase or linear
    refine_contacts = refine_contacts or linear
    cache = {}
    subdivisions = 0
    reasons = set()
    passes, windows, scanned, extrema = [], [], [], []
    difference = sub if linear else _delta

    def longitude(jd):
        if jd not in cache:
            if len(cache) >= policy.max_evaluations:
                raise _ScanBudgetExhausted
            value = evaluator(jd)
            if not exact_phase:
                value = float(value)
            if not math.isfinite(value):
                raise ValueError("canonical mover returned nonfinite longitude")
            cache[jd] = value if linear else value % 360
        return cache[jd]

    def movement(a, b):
        va, vb = longitude(a), longitude(b)
        if phase_motion is not None:
            return phase_motion(a, b)
        increment = difference(vb, va)
        return increment, abs(increment)

    for low, high, start_clip, end_clip in intervals:
        interval_passes, interval_windows = [], []
        try:
            ratio = (high - low) / policy.step_days
            if not math.isfinite(ratio) or ratio > policy.max_evaluations:
                raise _ScanBudgetExhausted
            count = max(1, math.ceil(ratio))
            if count * 2 + 1 > policy.max_evaluations - len(cache):
                raise _ScanBudgetExhausted
            knots = {low, high}
            pending = [(low + (high - low) * i / count, low + (high - low) * (i + 1) / count, 0) for i in range(count)]
            while pending:
                a, b, depth = pending.pop()
                m = a / 2 + b / 2
                knots.update((a, m, b))
                first, first_travel = movement(a, m)
                second, second_travel = movement(m, b)
                ambiguous = max(first_travel, second_travel) >= 45 or abs(second - first) > policy.curvature_tolerance_deg
                if ambiguous:
                    if depth >= policy.max_depth or m in (a, b):
                        reasons.add("subdivision_depth_exhausted")
                    elif subdivisions >= policy.max_subdivisions:
                        raise _ScanBudgetExhausted
                    else:
                        subdivisions += 1
                        pending.extend(((a, m, depth + 1), (m, b, depth + 1)))
            times = sorted(knots)

            def velocity(t):
                h = min(policy.velocity_step_days, (high - low) / 4)
                longitude(t)
                while t + h != t and t - h != t:
                    if t - h < low:
                        first, first_travel = movement(t, t + h)
                        second, second_travel = movement(t + h, t + 2 * h)
                        estimate = 3 * first - second
                    elif t + h > high:
                        first, first_travel = movement(t - h, t)
                        second, second_travel = movement(t - 2 * h, t - h)
                        estimate = 3 * first - second
                    else:
                        first, first_travel = movement(t - h, t)
                        second, second_travel = movement(t, t + h)
                        estimate = first + second
                    # Subdivide rapid stencils before differencing. A
                    # one-sided extrapolation that reverses two increments
                    # of the same sign also needs more local samples.
                    reverses = first * second >= 0 and (first + second) * estimate < 0
                    if max(first_travel, second_travel) < 45 and not reverses:
                        return estimate / (2 * h)
                    h /= 2
                raise _UnresolvedMotion("cannot resolve local phase motion at this UT1 epoch")

            def resolved_velocity(t):
                try:
                    return velocity(t)
                except _UnresolvedMotion:
                    reasons.add("unresolved_motion")
                    return None

            # Secant slopes can have the same sign even when an extremum
            # lies near a cell edge and two roots occur before its midpoint.
            # Bracket the velocity itself at every knot, including endpoints.
            rates = {t: resolved_velocity(t) for t in times}
            brackets = [(a, b) for a, b in zip(times, times[1:])
                        if rates[a] is not None and rates[b] is not None
                        and rates[a] * rates[b] <= 0 and rates[a] != rates[b]
                        and max(abs(rates[a]), abs(rates[b])) > policy.stationary_rate_tolerance]
            for a, m, b in zip(times, times[1:], times[2:]):
                left = movement(a, m)[0] / (m - a)
                right = movement(m, b)[0] / (b - m)
                if left * right < 0 and max(abs(left), abs(right)) > policy.stationary_rate_tolerance:
                    if any(a <= low and high <= b for low, high in brackets):
                        continue
                    if rates[a] is not None and rates[b] is not None and rates[a] * rates[b] <= 0:
                        brackets.append((a, b))
                    else:
                        reasons.add("unresolved_extremum")
            stationary = []
            for a, b in brackets:
                try:
                    root = _bisect_scalar(velocity, a, b, policy.time_tolerance_days, policy.stationary_rate_tolerance)
                except ValueError:
                    reasons.add("unresolved_extremum")
                    continue
                if linear:
                    root = _linear_extremum(longitude, a, root, b, maximum=rates[a] > rates[b])
                elif refine_contacts:
                    center = longitude(root)

                    def local_coordinate(jd):
                        return difference(longitude(jd), center)

                    root = _linear_extremum(local_coordinate, a, root, b, maximum=rates[a] > rates[b])
                if not any(abs(root - t) <= 4 * policy.time_tolerance_days for t in stationary):
                    stationary.append(root)
                    knots.add(root)
            extrema.extend(stationary)
            times = sorted(knots)

            for target_index, (target, angle, orb) in enumerate(targets):
                anchor = target if linear else (target + angle) % 360
                root_tolerance = min(policy.angular_tolerance_deg, orb) if orb > 0 else policy.angular_tolerance_deg

                def residual(t):
                    return difference(longitude(t), anchor)

                roots = []
                near_continuous = set()
                for a, b in zip(times, times[1:]):
                    if refine_contacts:
                        # Two small residuals are expected beside a shallow
                        # turn. Require a sustained sampled zero for a plateau.
                        if (residual(a) == residual(b) == 0 and residual(a + (b - a) / 2) == 0
                                and (b - a > 4 * policy.time_tolerance_days
                                     or resolved_velocity(a) == resolved_velocity(b) == 0)):
                            near_continuous.update((a, b))
                    elif abs(residual(a)) <= root_tolerance and abs(residual(b)) <= root_tolerance:
                        near_continuous.update((a, b))
                if near_continuous:
                    reasons.add("unresolved_near_continuous_contact")
                for index, t in enumerate(times):
                    value = residual(t)
                    if t in near_continuous or abs(value) > root_tolerance:
                        continue
                    if value == 0:
                        bracket = _ContactBracket(t, t) if refine_contacts else None
                        # Adjacent zero samples around a resolved extremum
                        # can be equal after coordinate rounding.
                        if refine_contacts and roots and index > 0 and residual(times[index - 1]) == 0:
                            if t in stationary:
                                roots[-1] = (t, bracket)
                        else:
                            roots.append((t, bracket))
                        continue
                    if exact_phase:
                        # A small residual cannot certify a stationary touch
                        # or an endpoint. Root brackets are refined below.
                        continue
                    is_extremum = any(abs(t - s) <= 4 * policy.time_tolerance_days for s in stationary)
                    adjacent_crossing = ((index > 0 and residual(times[index - 1]) * value < 0)
                                         or (index + 1 < len(times) and residual(times[index + 1]) * value < 0))
                    if is_extremum and not adjacent_crossing:
                        roots.append((t, None))
                    elif t in (low, high):
                        # An endpoint is accepted only within both declared
                        # angular and local timing tolerances. Ordinary near-
                        # zero interior samples are refined by their bracket,
                        # not emitted as extra exact passes.
                        rate = rates[t]
                        if rate is not None and (abs(value) <= abs(rate) * policy.time_tolerance_days
                                                 or abs(rate) <= policy.stationary_rate_tolerance):
                            roots.append((t, None))
                for a, b in zip(times, times[1:]):
                    fa, fb = residual(a), residual(b)
                    bracketed = (fa < 0 < fb or fb < 0 < fa) if linear else fa * fb < 0 and abs(fb - fa) < 180
                    if bracketed:
                        try:
                            if linear:
                                roots.append(_linear_contact(longitude, target, a, b, root_tolerance))
                            elif refine_contacts:
                                roots.append(_linear_contact(residual, 0, a, b, root_tolerance))
                            else:
                                root = _bisect_scalar(residual, a, b, policy.time_tolerance_days, root_tolerance)
                                roots.append((root, None))
                        except ValueError:
                            reasons.add("unresolved_exact_root")
                roots.sort(key=lambda entry: entry[0])
                unique = []
                if refine_contacts:
                    unique = list(dict.fromkeys(roots))
                else:
                    for root, bracket in roots:
                        if not unique or root - unique[-1][0] > 4 * policy.time_tolerance_days:
                            unique.append((root, bracket))
                resolved_roots = []
                for root, bracket in unique:
                    rate = resolved_velocity(root)
                    if rate is None:
                        continue
                    if refine_contacts:
                        is_stationary = root in stationary and bracket.low == bracket.high
                    else:
                        is_stationary = abs(rate) <= policy.stationary_rate_tolerance
                    if is_stationary:
                        motion = "stationary"
                    else:
                        motion = "direct" if rate > 0 else "retrograde"
                    interval_passes.append(_FixedPass(
                        target_index, root, angle, motion, float(abs(residual(root))), bracket,
                    ))
                    resolved_roots.append(root)

                if orb == 0:
                    interval_windows.extend(
                        _FixedWindow(target_index, t, t, "found", "found")
                        for t in resolved_roots if not exact_phase or residual(t) == 0
                    )
                    continue

                # Exact passes within this orb supply additional interior
                # samples even when both original scan knots are outside.
                orb_times = sorted(set(times).union(root for root, _ in unique))
                interval_windows.extend(_orb_windows(
                    residual, orb_times, orb, target_index, start_clip, end_clip, policy, reasons, exact_phase=exact_phase,
                ))
            passes.extend(interval_passes)
            windows.extend(interval_windows)
            scanned.append((low, high))
        except _ScanBudgetExhausted:
            reasons.add("search_budget_exhausted")
            break
    passes.sort(key=lambda p: (p.jd_ut1, p.target_index))
    windows.sort(key=lambda w: (w.start, w.target_index))
    return _FixedScanResult(tuple(passes), tuple(windows), len(cache), subdivisions,
                            not reasons, tuple(sorted(reasons)), tuple(scanned), tuple(sorted(set(extrema))))

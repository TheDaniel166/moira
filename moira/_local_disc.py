"""Bounded angular distance from a circular sky disc to a surveyed skyline."""

from __future__ import annotations

from dataclasses import dataclass
import heapq
import math

from ._local_optics import AIRLESS
from .local_horizon import LocalHorizon

# Bound on the unsigned distance optimum in degrees, independent of survey error.
DISTANCE_TOLERANCE_DEG = 2e-8
_MAX_SPLITS = 4096


@dataclass(frozen=True, slots=True)
class LimitingRay:
    """Geometric point of closest approach on the boundary and on the limb."""

    signed_distance_deg: float
    boundary_azimuth_deg: float
    boundary_altitude_deg: float
    limb_azimuth_deg: float
    limb_altitude_deg: float


def _vector(az, alt):
    a, h = math.radians(az), math.radians(alt)
    return math.cos(h) * math.cos(a), math.cos(h) * math.sin(a), math.sin(h)


def _angle(a, b):
    return math.degrees(2 * math.atan2(math.dist(a, b), math.dist(a, tuple(-v for v in b))))


def _closest(center, skyline, mapping):
    """Enclose the entire curve using chords, including the cyclic segment.

    For a unit ray with linear azimuth and altitude, the second derivative
    in the segment parameter has norm at most (|da| + |dh|)^2 in radians.
    Linear interpolation error is bounded by one eighth of that maximum.
    Distance to the chord minus this error bounds the whole segment below.
    """
    queue = []
    best = (math.inf, 0.0, 0.0)

    def consider(a, h):
        nonlocal best
        h = mapping.geometric(h)
        v = _vector(a, h)
        best = min(best, (_angle(center, v), a, h))
        return v

    def bound(a, h, b, k):
        va, vb = consider(a, h), consider(b, k)
        line = tuple(y - x for x, y in zip(va, vb))
        norm2 = math.fsum(u * u for u in line)
        if norm2 == 0:
            return
        fraction = math.fsum(u * (x - y) for u, x, y in zip(line, center, va)) / norm2
        t = max(0.0, min(1.0, fraction))
        foot = tuple(x + t * u for x, u in zip(va, line))
        error = math.radians(b - a + abs(mapping.geometric(k) - mapping.geometric(h))) ** 2 / 8
        error += mapping.chord_error(h, k)
        chord = max(0.0, math.dist(center, foot) - error - 2e-15)
        lower = math.degrees(2 * math.asin(min(1.0, chord / 2)))
        if lower < best[0] - DISTANCE_TOLERANCE_DEG:
            if 0 < t < 1:
                consider(a + t * (b - a), h + t * (k - h))
            heapq.heappush(queue, (lower, a, h, b, k))

    for i, a in enumerate(skyline.bearings):
        j = (i + 1) % len(skyline.bearings)
        bound(a, skyline.heights[i], skyline.bearings[j] + (0 if j else 360), skyline.heights[j])
    for _ in range(_MAX_SPLITS):
        if not queue or queue[0][0] >= best[0] - DISTANCE_TOLERANCE_DEG:
            return best
        _, a, h, b, k = heapq.heappop(queue)
        mid, height = (a + b) / 2, (h + k) / 2
        bound(a, h, mid, height)
        bound(mid, height, b, k)
    return None


def limiting_ray(horizon: LocalHorizon, az: float | None, altitude: float,
                 radius: float, any_disc: bool, mapping=AIRLESS) -> LimitingRay | None:
    """Return the boundary witness and limb on the side selected by the criterion."""
    profile = horizon.skyline
    bearing = az if az is not None else 0.0
    if not profile or profile.maximum_slope == 0:
        h = mapping.geometric(horizon.altitude_at(bearing))
        limb = altitude + (radius if any_disc else -radius)
        limb_az = bearing
        if abs(limb) > 90:
            limb = math.copysign(180 - abs(limb), limb)
            limb_az = (limb_az + 180) % 360
        return LimitingRay(altitude - h, bearing, h, limb_az, limb)
    if az is None:
        extremum = (max if altitude > 0 else min)(profile.heights)
        bearing = profile.bearings[profile.heights.index(extremum)]
        limb = altitude + (radius if any_disc else -radius)
        extremum = mapping.geometric(extremum)
        limb_az = (bearing + 180) % 360 if abs(limb) > 90 else bearing
        return LimitingRay(altitude - extremum, bearing, extremum, limb_az,
                           math.copysign(90 - radius, altitude))
    center = _vector(az, altitude)
    solution = _closest(center, profile, mapping)
    if solution is None:
        return None
    distance, a, h = solution
    signed = math.copysign(distance, altitude - mapping.geometric(horizon.altitude_at(az)))
    v = _vector(a, h)
    # Project onto the center's tangent plane. At zero distance use the
    # local vertical as a representative direction for the non-unique limb.
    dot = math.fsum(a * b for a, b in zip(center, v))
    tangent = tuple(y - dot * x for x, y in zip(center, v))
    norm = math.hypot(*tangent)
    if norm < 1e-14:
        tangent = _vector(az, altitude + 90)
        norm = 1.0
        toward = any_disc
    else:
        toward = (signed < 0) == any_disc
    theta = math.radians(radius if toward else -radius)
    x, y, z = (u * math.cos(theta) + t / norm * math.sin(theta)
               for u, t in zip(center, tangent))
    return LimitingRay(signed, a % 360, h, math.degrees(math.atan2(y, x)) % 360,
                       math.degrees(math.atan2(z, math.hypot(x, y))))

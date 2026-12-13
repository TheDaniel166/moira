"""Request-local inverse boundary map for the fixed Sinclair atmosphere."""

from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
import math

from ._sky_refraction import _bend, _optical_column


@dataclass(frozen=True, slots=True)
class BoundaryMap:
    """Airless target function and derivative bounds for the observed skyline."""

    geometric: Callable[[float], float]
    slope_limit: float
    chord_error: Callable[[float, float], float]
    column: tuple | None = None
    reason: str | None = None


AIRLESS = BoundaryMap(float, 1.0, lambda a, b: 0.0)


def boundary_map(request) -> BoundaryMap:
    """Validate the whole static survey before admitting any optical contacts."""
    if request.atmosphere is None:
        return AIRLESS
    horizon = request.horizon
    minimum = min(horizon.skyline.heights) if horizon.skyline else horizon.altitude_at(0)
    if minimum < 0:
        return BoundaryMap(float, 1, AIRLESS.chord_error, reason="unsupported_downward_boundary")
    column = _optical_column(**request.atmosphere.ray_arguments(request.site))
    if column is None:
        return BoundaryMap(float, 1, AIRLESS.chord_error, reason="outside_model_environment")
    radius, samples = column
    terms = tuple((delta / radius**2, weight) for delta, weight in samples)
    if any(x <= 0 or w < 0 for x, w in terms):
        return BoundaryMap(float, 1, AIRLESS.chord_error, reason="unsupported_ray_gradient")

    @lru_cache(maxsize=8192)
    def geometric(apparent):
        return apparent - _bend(apparent, column)

    # Each positive quadrature term in radians is w cos(a)/sqrt(x+sin²(a)).
    # The magnitude of its derivative peaks at sin(a)=min(1,sqrt(x/2)).
    def derivative_limit(x, w):
        u = min(1, math.sqrt(x / 2))
        return w * (1 + x) * u / (x + u * u)**1.5

    slope = 1 + math.fsum(derivative_limit(x, w) for x, w in terms)

    @lru_cache(maxsize=8192)
    def chord_error(a, b):
        if a == b:
            return 0.0
        # Bound the additional altitude interpolation error by both the
        # monotone change in bending and the second derivative remainder.
        t2 = math.sin(math.radians(min(a, b)))**2
        second = math.fsum(2 * w * (1 + x) / (x + t2)**1.5 for x, w in terms)
        change = abs((a - geometric(a)) - (b - geometric(b)))
        return min(math.radians(change), second * math.radians(a - b)**2 / 8)

    return BoundaryMap(geometric, slope, chord_error, column)

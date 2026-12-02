"""The Hubers' House Chart and Moon Node Chart from tropical natal geometry.

House Chart construction follows Bruno and Louise Huber, *Transformaciones*
(API Ediciones España, 2004), pp. 146–147. Moon Node Chart construction and the
true-node basis follow Bruno and Louise Huber, *Astrología del Nodo Lunar*
(API Ediciones España, 2002), pp. 27–28 and 141–143.
"""

from __future__ import annotations

import math
from bisect import bisect_right
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal, Mapping

from .constants import Body, HouseSystem
from .coordinates import angular_distance, normalize_degrees
from .houses import HouseCusps
from .huber_patterns import HuberAspectLink, _iter_aspect_links

__all__ = [
    "HuberChart", "HuberChartPosition", "huber_house_chart", "huber_moon_node_chart",
]

_LUNAR_NODE_BOOK = (
    "https://neoastrologia.es/wp-content/uploads/2021/11/Astrologia-del-Nodo-Lunar-Huber.pdf"
)
_HOUSE_CHART_SOURCE = "https://es.scribd.com/document/577245794/Transformaciones-Bruno-y-Louise-Huber-1990"
_HOUSE_DEGREES = tuple(range(0, 360, 30))


@dataclass(frozen=True, slots=True)
class HuberChartPosition:
    """A planet or nodal point in natal zodiac degrees and derived house degrees."""

    point: str
    source_point: str
    zodiac_longitude_deg: float
    chart_degree: float
    house: int
    degree_in_house: float


@dataclass(frozen=True, slots=True)
class HuberChart:
    """A chart with equal houses on its derived axis and a traced zodiac ring.

    Ecliptic cusps are in house order starting at the derived Ascendant.
    Zodiac boundaries are in Aries-to-Pisces order, expressed in chart degrees.
    Aspect endpoints refer to `positions.point`, with orbs in chart degrees.
    """

    kind: Literal["house", "moon_node"]
    zodiac_direction: Literal["forward", "reversed"]
    ecliptic_house_cusps_deg: tuple[float, ...]
    zodiac_boundaries_chart_deg: tuple[float, ...]
    positions: tuple[HuberChartPosition, ...]
    aspects: tuple[HuberAspectLink, ...]
    source: str


def _finite_longitude(value: float, label: str) -> float:
    if not math.isfinite(value):
        raise ValueError(f"{label} must be finite")
    return value


def _longitude(value: float, label: str) -> float:
    return normalize_degrees(_finite_longitude(value, label))


def _natal_planets(longitudes: Mapping[str, float]) -> list[tuple[str, str, float]]:
    points = [
        (planet, planet, _finite_longitude(longitudes[planet], planet))
        for planet in Body.ALL_PLANETS if planet in longitudes
    ]
    if not points:
        raise ValueError("A Huber chart requires at least one of the ten natal planets")
    return points


def _cusp_offsets(cusps: tuple[float, ...], direction: int) -> tuple[float, ...]:
    origin = cusps[0]
    boundaries = tuple(normalize_degrees(direction * (cusp - origin)) for cusp in cusps) + (360.0,)
    if any(left >= right for left, right in zip(boundaries, boundaries[1:])):
        raise ValueError("Huber chart cusps must be distinct and ordered in one zodiacal circuit")
    return boundaries


def _koch_cusps(house_cusps: HouseCusps, method: str) -> tuple[float, ...]:
    if (house_cusps.system != HouseSystem.KOCH or house_cusps.fallback
            or (house_cusps.effective_system or house_cusps.system) != HouseSystem.KOCH):
        raise ValueError(f"{method} requires a Koch house frame without fallback")
    cusps = tuple(_longitude(cusp, "Koch cusp") for cusp in house_cusps.cusps)
    tolerance = 1e-9
    if angular_distance(cusps[0], _longitude(house_cusps.asc, "natal Ascendant")) > tolerance:
        raise ValueError("The first Koch cusp must be the natal Ascendant")
    if angular_distance(cusps[9], _longitude(house_cusps.mc, "natal Midheaven")) > tolerance:
        raise ValueError("The tenth Koch cusp must be the natal Midheaven")
    if any(angular_distance(a, b) < 180.0 - tolerance for a, b in zip(cusps[:6], cusps[6:])):
        raise ValueError(f"{method} requires antipodal Koch house cusps")
    return cusps


def _exact_cusp_ring(
    cusps: tuple[float, ...],
) -> tuple[tuple[Fraction, ...], tuple[tuple[Fraction, int], ...]]:
    """Keep the supplied cusp precision when placing points on the zodiac."""
    exact_cusps = tuple(Fraction(cusp) % 360 for cusp in cusps)
    cusp_order = tuple(sorted((cusp, house) for house, cusp in enumerate(exact_cusps)))
    return exact_cusps, cusp_order


def _natal_house(longitude: Fraction, cusp_order: tuple[tuple[Fraction, int], ...]) -> int:
    """Find the opening cusp in zodiac order, including ties at that cusp."""
    return cusp_order[bisect_right(cusp_order, (longitude, len(cusp_order))) - 1][1]


def _exact_house_arc(
    longitude: Fraction, cusps: tuple[Fraction, ...], house: int,
) -> tuple[Fraction, Fraction]:
    """Return the forward offset and width without rounding across Aries."""
    start = cusps[house]
    end = cusps[(house + 1) % len(cusps)]
    return (Fraction(longitude) - start) % 360, (end - start) % 360


def _moon_node_degree(anchor: Fraction, longitude: float) -> Fraction:
    """Reflect around the nodal cusp without rounding across house boundaries."""
    return (anchor - Fraction(longitude)) % 360


def _construct_chart(
    kind: Literal["house", "moon_node"],
    cusps: tuple[float, ...],
    points: list[tuple[str, str, float]],
    source: str,
    *,
    node_anchor: Fraction | None = None,
) -> HuberChart:
    boundaries = _cusp_offsets(cusps, 1) if node_anchor is None else ()

    def project(zodiac_longitude: float) -> tuple[int, float]:
        if node_anchor is None:
            offset = normalize_degrees(normalize_degrees(zodiac_longitude) - cusps[0])
            index = bisect_right(boundaries, offset) - 1
            left, right = boundaries[index:index + 2]
            chart_degree = _HOUSE_DEGREES[index] + 30.0 * (offset - left) / (right - left)
        else:
            exact_degree = _moon_node_degree(node_anchor, zodiac_longitude)
            index = exact_degree // 30
            chart_degree = float(exact_degree)
        # The displayed degree must stay within the already assigned house.
        return index, min(
            chart_degree, math.nextafter(_HOUSE_DEGREES[index] + 30.0, -math.inf),
        )

    positions = []
    for point, source_point, zodiac_longitude in points:
        index, chart_degree = project(zodiac_longitude)
        positions.append(HuberChartPosition(
            point, source_point, normalize_degrees(zodiac_longitude), chart_degree, index + 1,
            chart_degree - _HOUSE_DEGREES[index],
        ))
    # Reflection preserves angular separation. Use the natal coordinates in
    # that case to avoid moving an exact orb boundary by projection roundoff.
    aspect_longitudes = {
        p.point: p.chart_degree if kind == "house" else p.zodiac_longitude_deg
        for p in positions
    }
    aspects = tuple(
        link for link in _iter_aspect_links(aspect_longitudes) if link.state != "absent"
    )
    return HuberChart(
        kind=kind,
        zodiac_direction="forward" if kind == "house" else "reversed",
        ecliptic_house_cusps_deg=cusps,
        zodiac_boundaries_chart_deg=tuple(project(degree)[1] for degree in _HOUSE_DEGREES),
        positions=tuple(positions),
        aspects=aspects,
        source=source,
    )


def huber_house_chart(
    house_cusps: HouseCusps,
    planet_longitudes: Mapping[str, float],
) -> HuberChart:
    """Scale each natal Koch house to 30 degrees, preserving within-house fractions.

    Use tropical natal positions. The ten planets and the optional `True Node`
    participate in aspects. Other entries in the position map are ignored.
    The frame must be Koch without fallback. House 1 opens at chart degree zero.
    """
    cusps = _koch_cusps(house_cusps, "The Huber House Chart")
    points = _natal_planets(planet_longitudes)
    if Body.TRUE_NODE in planet_longitudes:
        node = _finite_longitude(planet_longitudes[Body.TRUE_NODE], "natal True North Node")
        points.append((Body.TRUE_NODE, Body.TRUE_NODE, node))
    return _construct_chart("house", cusps, points, _HOUSE_CHART_SOURCE)


def huber_moon_node_chart(
    natal_ascendant_deg: float,
    true_north_node_deg: float,
    planet_longitudes: Mapping[str, float],
) -> HuberChart:
    """Build twelve retrograde 30-degree houses from the natal True North Node.

    All inputs are tropical zodiac degrees. The natal North Node supplies the
    first cusp. The natal Ascendant supplies the derived chart's North Node
    and receives its aspects. Planetary zodiac positions are preserved. The
    exact reverse offset assigns the house before the degree is rounded for
    display.
    """
    anchor = Fraction(_finite_longitude(true_north_node_deg, "natal True North Node"))
    ascendant = _finite_longitude(natal_ascendant_deg, "natal Ascendant")
    cusps = tuple(normalize_degrees(float((anchor - degree) % 360)) for degree in _HOUSE_DEGREES)
    points = _natal_planets(planet_longitudes)
    points.append(("North Node", "Ascendant", ascendant))
    return _construct_chart("moon_node", cusps, points, f"{_LUNAR_NODE_BOOK}#page=142", node_anchor=anchor)

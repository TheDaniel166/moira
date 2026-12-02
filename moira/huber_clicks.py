"""The Huber school's primary Click Horoscopes in equalized house degrees.

Bruno and Louise Huber, *Transformaciones* (API Ediciones España, 2004),
pp. 285–286, describes the individual overlay. Louise and Michael Huber's
2005 API seminar and Sylvia Wenk's 1994 *Astrolog* series describe the
two same-level comparisons, both Bridge directions, and the use of the
usual orbs for conjunction and opposition clicks.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from .constants import Body
from .houses import HouseCusps
from .huber_charts import (
    HuberChart, _cusp_offsets, _exact_cusp_ring, _exact_house_arc, _koch_cusps, _moon_node_degree, _natal_house,
    huber_house_chart, huber_moon_node_chart,
)
from .huber_patterns import _SOURCE_PDF, _edge

__all__ = ["HuberClickContact", "HuberClickHoroscope", "HuberClickMode", "huber_click_horoscope"]

HuberClickMode = Literal["house_house", "moon_node_moon_node", "house_moon_node", "moon_node_house", "individual"]
_ChartKind = Literal["house", "moon_node"]
_CHART_KINDS: dict[HuberClickMode, tuple[_ChartKind, _ChartKind]] = {
    "house_house": ("house", "house"),
    "moon_node_moon_node": ("moon_node", "moon_node"),
    "house_moon_node": ("house", "moon_node"),
    "moon_node_house": ("moon_node", "house"),
    "individual": ("house", "moon_node"),
}
_INDIVIDUAL_SOURCE = "https://neoastrologia.es/assets/biblioteca/Transformaciones-Huber.pdf#page=291"
_PARTNER_SOURCE = "https://es.scribd.com/document/444758374/Huber-Astrologia"
_CLICK_RULES_SOURCE = "https://astrologicalpsychology.org/wp-content/uploads/2023/12/62cc1-click_horoscopes.pdf#page=7"


@dataclass(frozen=True, slots=True)
class HuberClickContact:
    """A cross-chart conjunction or opposition and its two endpoint allowances.

    Point names refer to the corresponding chart's positions. The one-way
    direction identifies the chart whose endpoint admits the contact.
    """

    first_point: str
    second_point: str
    angle_deg: Literal[0, 180]
    separation_deg: float
    orb_deg: float
    first_limit_deg: float | None
    second_limit_deg: float | None
    state: Literal["full", "one_way"]
    one_way_from: Literal["first", "second"] | None


@dataclass(frozen=True, slots=True)
class HuberClickHoroscope:
    """Two aligned chart layers and their cross-chart primary contacts."""

    mode: HuberClickMode
    first_chart: HuberChart
    second_chart: HuberChart
    contacts: tuple[HuberClickContact, ...]
    sources: tuple[str, ...]
    orb_source: str


def _click_chart(
    kind: _ChartKind, frame: HouseCusps, positions: Mapping[str, float], side: str,
) -> HuberChart:
    if kind == "house":
        return huber_house_chart(frame, positions)
    cusps = _koch_cusps(frame, "Huber Click Horoscopes")
    _cusp_offsets(cusps, 1)
    if Body.TRUE_NODE not in positions:
        raise ValueError(f"The {side} Moon Node layer requires a natal True North Node")
    return huber_moon_node_chart(frame.asc, positions[Body.TRUE_NODE], positions)


def _click_degrees(
    chart: HuberChart, frame: HouseCusps, longitudes: Mapping[str, float],
) -> tuple[Fraction, ...]:
    """Project the natal geometry without rounding before classifying orbs."""
    if chart.kind == "moon_node":
        anchor = Fraction(longitudes[Body.TRUE_NODE])
        return tuple(
            _moon_node_degree(anchor, frame.asc if point.source_point == "Ascendant" else longitudes[point.source_point])
            for point in chart.positions
        )

    cusps, cusp_order = _exact_cusp_ring(frame.cusps)
    degrees = []
    for point in chart.positions:
        longitude = Fraction(longitudes[point.source_point]) % 360
        house = _natal_house(longitude, cusp_order)
        offset, width = _exact_house_arc(longitude, cusps, house)
        degrees.append(30 * (house + offset / width))
    return tuple(degrees)


def _cross_chart_separations(
    first_chart: HuberChart, first_degrees: tuple[Fraction, ...],
    second_chart: HuberChart, second_degrees: tuple[Fraction, ...],
) -> Iterator[tuple[str, str, Fraction]]:
    """Yield each ordered cross-layer pair and its unrounded shorter separation."""
    for first, first_degree in zip(first_chart.positions, first_degrees, strict=True):
        for second, second_degree in zip(second_chart.positions, second_degrees, strict=True):
            gap = abs(first_degree - second_degree)
            yield first.point, second.point, min(gap, 360 - gap)


def huber_click_horoscope(
    first_house_cusps: HouseCusps,
    first_planet_longitudes: Mapping[str, float],
    second_house_cusps: HouseCusps | None = None,
    second_planet_longitudes: Mapping[str, float] | None = None,
    *,
    mode: HuberClickMode = "house_house",
) -> HuberClickHoroscope:
    """Compare two subjects' House or Moon Node layers, or one subject in individual mode.

    The mode names list the layer for each subject in input order. Pass one
    tropical natal chart for individual mode, and two for the four partner
    modes. All frames must be natal Koch without fallback. Each Moon Node
    layer needs that subject's natal True North Node.
    """
    if mode not in _CHART_KINDS:
        raise ValueError(f"Unknown Huber Click Horoscope mode: {mode!r}")
    first_kind, second_kind = _CHART_KINDS[mode]
    if mode == "individual":
        if second_house_cusps is not None or second_planet_longitudes is not None:
            raise ValueError("Individual Click mode takes one natal chart")
        second_house_cusps, second_planet_longitudes = first_house_cusps, first_planet_longitudes
    elif second_house_cusps is None or second_planet_longitudes is None:
        raise ValueError("Partner Click modes require a second natal chart")

    first_chart = _click_chart(first_kind, first_house_cusps, first_planet_longitudes, "first")
    second_chart = _click_chart(second_kind, second_house_cusps, second_planet_longitudes, "second")
    first_degrees = _click_degrees(first_chart, first_house_cusps, first_planet_longitudes)
    second_degrees = _click_degrees(second_chart, second_house_cusps, second_planet_longitudes)
    contacts = []
    for first, second, separation in _cross_chart_separations(first_chart, first_degrees, second_chart, second_degrees):
        for angle in (0, 180):
            link = _edge(first, second, separation, angle)
            if link.state == "absent":
                continue
            one_way_from = None
            if link.state == "one_way":
                one_way_from = "first" if link.one_way_from == first else "second"
            contacts.append(HuberClickContact(
                first, second, angle, separation, link.orb_deg,
                link.body1_limit_deg, link.body2_limit_deg, link.state, one_way_from,
            ))
    return HuberClickHoroscope(
        mode=mode, first_chart=first_chart, second_chart=second_chart, contacts=tuple(contacts),
        sources=(_INDIVIDUAL_SOURCE if mode == "individual" else _PARTNER_SOURCE, _CLICK_RULES_SOURCE),
        orb_source=f"{_SOURCE_PDF}#page=57",
    )

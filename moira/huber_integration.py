"""The Hubers' Integration Chart from one tropical Koch natal chart.

Bruno and Louise Huber, *Transformaciones* (API Ediciones España, 2004),
pp. 285–287 and 295–298, extends the individual Click overlay to show the
other Huber aspects among the personality planets. The worked plates also
draw links to the nodal points. Each endpoint uses the published Huber orb.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from .constants import Body
from .houses import HouseCusps
from .huber_charts import HuberChart, huber_house_chart, huber_moon_node_chart
from .huber_clicks import _click_degrees, _cross_chart_separations
from .huber_patterns import HuberAspectLink, _ANGLES, _SOURCE_PDF, _edge

__all__ = ["HuberIntegrationChart", "huber_integration_chart"]

_SOURCE = "https://neoastrologia.es/assets/biblioteca/Transformaciones-Huber.pdf#page=291"
_PERSONALITY = frozenset((Body.SUN, Body.MOON, Body.SATURN))
_HOUSE_POINTS = _PERSONALITY | {Body.TRUE_NODE}
_NODE_POINTS = _PERSONALITY | {"North Node"}
_CLICK_ANGLES = (0, 180)


@dataclass(frozen=True, slots=True)
class HuberIntegrationChart:
    """Aligned layers and their cross-layer aspect ledger.

    Each link's ``body1`` is on the House layer and ``body2`` is on the
    Moon Node layer. Angles, separations and orbs use shared house degrees.
    The inclusive limits are applied before separations and orbs are rounded
    to floats. Use ``state`` and ``one_way_from`` to determine how to draw a
    link, since a reported orb can round to an endpoint's limit.
    The component charts carry their own positions and zodiac rings.
    """

    house_chart: HuberChart
    moon_node_chart: HuberChart
    aspects: tuple[HuberAspectLink, ...]
    source: str = _SOURCE
    orb_source: str = f"{_SOURCE_PDF}#page=57"


def huber_integration_chart(
    house_cusps: HouseCusps, planet_longitudes: Mapping[str, float],
) -> HuberIntegrationChart:
    """Overlay one person's natal and Moon Node charts on equal house degrees.

    Supply a Koch frame without fallback, tropical natal longitudes and the
    True North Node. All admitted conjunctions and oppositions are retained.
    The other five aspect angles are evaluated among the Sun, Moon, Saturn
    and nodal points across the two layers. Endpoint orbs are inclusive.
    """
    if Body.TRUE_NODE not in planet_longitudes:
        raise ValueError("Huber Integration Chart requires the natal True North Node")
    for point in (*Body.ALL_PLANETS, Body.TRUE_NODE):
        if isinstance(planet_longitudes.get(point), bool):
            raise ValueError(f"{point} longitude must be a finite number in degrees")

    house = huber_house_chart(house_cusps, planet_longitudes)
    moon_node = huber_moon_node_chart(house_cusps.asc, planet_longitudes[Body.TRUE_NODE], planet_longitudes)
    house_degrees = _click_degrees(house, house_cusps, planet_longitudes)
    node_degrees = _click_degrees(moon_node, house_cusps, planet_longitudes)
    aspects = []
    for first, second, separation in _cross_chart_separations(house, house_degrees, moon_node, node_degrees):
        angles = _ANGLES if first in _HOUSE_POINTS and second in _NODE_POINTS else _CLICK_ANGLES
        for angle in angles:
            link = _edge(first, second, separation, angle)
            if link.state != "absent":
                aspects.append(link)
    return HuberIntegrationChart(house, moon_node, tuple(aspects))

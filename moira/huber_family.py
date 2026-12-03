"""Chart evidence for the Huber Family Model.

The roles, house tiers and aspect connectivity follow Bruno Huber's talk
*The Family Model - Sun, Moon, Saturn* and his *Astroglossarium* entry.
Bruno and Louise Huber's *Los planetas*, pp. 410–416, also illustrates the
direct aspects and conjunctions between the role planets.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping
from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import combinations
from math import inf, nextafter
from numbers import Real
from typing import Literal

from .constants import SIGNS, Body
from .houses import HouseCusps
from .huber import PHI
from .huber_charts import _cusp_offsets, _exact_cusp_ring, _exact_house_arc, _koch_cusps, _natal_house
from .huber_patterns import HuberAspectLink, _ANGLES, _SOURCE_PDF, _edge

__all__ = ["HuberFamilyModel", "HuberFamilyPlacement", "HuberFamilyRelationship", "huber_family_model"]

_SOURCE = "https://astrologicalpsychology.org/wp-content/uploads/2023/12/195a8-family_model.pdf"
_FamilyRole = Literal["father", "mother", "child"]
_ROLES: dict[str, _FamilyRole] = {Body.SUN: "father", Body.SATURN: "mother", Body.MOON: "child"}
# Indexed by house from 1 through 12. The talk numbers levels here from the IC upward.
_HOUSE_TIERS = (3, 2, 1, 1, 2, 3, 4, 5, 6, 6, 5, 4)


@dataclass(frozen=True, slots=True)
class HuberFamilyPlacement:
    """A role planet's natal position, house height and Low Point offset.

    ``height_tier`` runs from 1 at the IC to 6 at the MC. The Low Point
    offset is signed in ecliptic degrees in the forward house direction.
    """

    role: _FamilyRole
    body: str
    longitude_deg: float
    sign: str
    house: int
    house_fraction: float
    height_tier: int
    low_point_offset_deg: float


@dataclass(frozen=True, slots=True)
class HuberFamilyRelationship:
    """An aspected pair of roles, an indirect path, or an unconnected pair.

    Links run from ``first_role`` to ``second_role`` in path order. Each link
    retains its own one-way admission evidence. The pair's separation is in
    natal ecliptic degrees.
    """

    first_role: _FamilyRole
    second_role: _FamilyRole
    connection: Literal["direct", "indirect", "unconnected"]
    separation_deg: float
    links: tuple[HuberAspectLink, ...]


@dataclass(frozen=True, slots=True)
class HuberFamilyModel:
    """The three symbolic role placements and their natal aspect relationships."""

    father: HuberFamilyPlacement
    mother: HuberFamilyPlacement
    child: HuberFamilyPlacement
    relationships: tuple[HuberFamilyRelationship, ...]
    source: str = _SOURCE
    orb_source: str = f"{_SOURCE_PDF}#page=57"

    @property
    def higher_parent(self) -> Literal["father", "mother"] | None:
        """Return the higher parent role by house tier, or None for a shared tier."""
        if self.father.height_tier == self.mother.height_tier:
            return None
        return "father" if self.father.height_tier > self.mother.height_tier else "mother"


def _planet_degrees(longitudes: Mapping[str, float]) -> dict[str, Fraction]:
    """Keep the supplied precision for cusp and inclusive orb decisions."""
    missing = [body for body in Body.ALL_PLANETS if body not in longitudes]
    if missing:
        raise ValueError(f"Huber Family Model requires all ten natal planets. Missing {', '.join(missing)}")
    result = {}
    for body in Body.ALL_PLANETS:
        value = longitudes[body]
        if isinstance(value, bool) or not isinstance(value, Real):
            raise ValueError(f"{body} longitude must be a finite number in degrees")
        try:
            result[body] = Fraction(value) % 360
        except (OverflowError, TypeError, ValueError) as exc:
            raise ValueError(f"{body} longitude must be a finite number in degrees") from exc
    return result


def _separation(degrees: Mapping[str, Fraction], first: str, second: str) -> Fraction:
    gap = abs(degrees[first] - degrees[second])
    return min(gap, 360 - gap)


def _aspect_graph(degrees: Mapping[str, Fraction]) -> dict[str, dict[str, HuberAspectLink]]:
    graph: dict[str, dict[str, HuberAspectLink]] = {body: {} for body in degrees}
    for first, second in combinations(degrees, 2):
        separation = _separation(degrees, first, second)
        for angle in _ANGLES:
            link = _edge(first, second, separation, angle)
            if link.state != "absent":
                graph[first][second] = link
                graph[second][first] = replace(
                    link, body1=second, body2=first,
                    body1_limit_deg=link.body2_limit_deg, body2_limit_deg=link.body1_limit_deg,
                )
                break
    return graph


def _shortest_path(
    graph: Mapping[str, Mapping[str, HuberAspectLink]], first: str, second: str,
) -> tuple[HuberAspectLink, ...]:
    pending: deque[tuple[str, tuple[HuberAspectLink, ...]]] = deque([(first, ())])
    visited = {first}
    while pending:
        body, path = pending.popleft()
        if body == second:
            return path
        for neighbor, link in graph[body].items():
            if neighbor not in visited:
                visited.add(neighbor)
                pending.append((neighbor, (*path, link)))
    return ()


def huber_family_model(house_cusps: HouseCusps, planet_longitudes: Mapping[str, float]) -> HuberFamilyModel:
    """Construct the Family Model from one complete tropical Koch natal chart.

    Supply all ten planet longitudes so a missing aspect path can be
    determined. The Sun, Saturn and Moon mark the father, mother and child
    roles. A relationship uses its direct aspect or one shortest path
    through the natal planet aspects. Ties follow natal planet order.
    """
    _cusp_offsets(_koch_cusps(house_cusps, "Huber Family Model"), 1)
    cusps, cusp_order = _exact_cusp_ring(house_cusps.cusps)
    degrees = _planet_degrees(planet_longitudes)
    placements = {}
    for body, role in _ROLES.items():
        longitude = degrees[body]
        sign = longitude // 30
        house = _natal_house(longitude, cusp_order)
        offset, width = _exact_house_arc(longitude, cusps, house)
        placements[body] = HuberFamilyPlacement(
            role, body, min(float(longitude), nextafter(30.0 * (sign + 1), -inf)), SIGNS[sign],
            house + 1, min(float(offset / width), nextafter(1.0, 0.0)),
            _HOUSE_TIERS[house], float(offset) - PHI * float(width),
        )

    graph = _aspect_graph(degrees)
    relationships = []
    for first, second in ((Body.SUN, Body.MOON), (Body.SATURN, Body.MOON), (Body.SUN, Body.SATURN)):
        links = _shortest_path(graph, first, second)
        connection = "direct" if len(links) == 1 else "indirect" if links else "unconnected"
        relationships.append(HuberFamilyRelationship(
            _ROLES[first], _ROLES[second], connection, float(_separation(degrees, first, second)), links,
        ))
    return HuberFamilyModel(placements[Body.SUN], placements[Body.SATURN], placements[Body.MOON], tuple(relationships))

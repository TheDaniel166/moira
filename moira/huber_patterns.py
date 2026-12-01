"""Source-defined Huber aspect figures and directional orb evidence.

Bruno and Louise Huber and Michael Alexander Huber, *Astrología de la
figura de aspectos* (API Ediciones España, 2003), pp. 58–61 and 349–366.
The figures use the links drawn in the diagrams, including omitted chords.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from typing import Literal, Mapping

from .constants import Body
from .coordinates import angular_distance


_SOURCE_PDF = (
    "https://www.astrologiaespecial.com/wp-content/uploads/2016/10/"
    "Astrologia_de_la_figura_de_aspectos-Huber.pdf"
)
_ANGLES = (30, 60, 90, 120, 150, 180)
# Shared coloured columns on p. 58: sextile with quincunx, opposition
# with conjunction. These figures require links between distinct vertices.
_PLANET_ORBS = {
    **dict.fromkeys((Body.SUN, Body.MOON), (3, 5, 6, 8, 5, 9)),
    **dict.fromkeys((Body.MERCURY, Body.VENUS, Body.JUPITER), (2, 4, 5, 6, 4, 7)),
    **dict.fromkeys((Body.MARS, Body.SATURN), (1.5, 3, 4, 5, 3, 6)),
    **dict.fromkeys((Body.URANUS, Body.NEPTUNE, Body.PLUTO), (1, 2, 3, 4, 2, 5)),
}
_NORTH_NODE_NAMES = (Body.TRUE_NODE, "North Node", Body.MEAN_NODE)


@dataclass(frozen=True, slots=True)
class HuberAspectLink:
    """One diagram edge with the independent allowance at each endpoint.

    A one-way link is solid from `one_way_from` and dashed at its other end.
    The North Node has no allowance of its own and receives a full line if
    the planet admits it.
    """

    body1: str
    body2: str
    angle_deg: int
    separation_deg: float
    orb_deg: float
    body1_limit_deg: float | None
    body2_limit_deg: float | None
    state: Literal["full", "one_way", "absent"]
    one_way_from: str | None = None


@dataclass(frozen=True, slots=True)
class HuberFigureTruth:
    """Diagram provenance, vertex assignment and required link evidence."""

    source: str
    orb_source: str
    phases_deg: tuple[int, ...]
    vertex_bodies: tuple[str, ...]
    orientation: Literal["forward", "reflected"]
    status: Literal["full", "one_way", "incomplete"]
    links: tuple[HuberAspectLink, ...]


@dataclass(frozen=True, slots=True)
class _Diagram:
    """Printed page and ideal oriented phases with exceptions to the pair set."""

    page: int
    phases: tuple[int, ...]
    omitted: tuple[tuple[int, int], ...] = ()
    optional_pairs: tuple[tuple[int, int], ...] = ()


_DIAGRAMS = {
    # The picture on p. 349 has four blue links, including the lid's trine.
    # The prose says three. The user's requested diagram governs the ledger.
    "Pandora's Box": _Diagram(349, (0, 60, 150, 210, 300)),
    "Bathtub": _Diagram(352, (0, 60, 150, 210)),
    "Butterfly": _Diagram(354, (0, 30, 150, 240), omitted=((0, 1), (2, 3))),
    "Trawler": _Diagram(355, (0, 30, 150, 240)),
    "Trampoline": _Diagram(356, (0, 30, 120, 150)),
    "Runner": _Diagram(358, (0, 30, 120, 270), omitted=((0, 1), (2, 3))),
    "Tele-Microscope": _Diagram(359, (0, 90, 120, 210)),
    "Buffer": _Diagram(361, (0, 30, 90, 120), omitted=((0, 1), (2, 3))),
    # p. 363 explicitly admits a Shield with only one of its semisextiles.
    "Shield": _Diagram(362, (0, 30, 90, 120), optional_pairs=((0, 1), (2, 3))),
}
HUBER_FIGURE_NAMES = (*_DIAGRAMS, "Diamond")


def _edge(body1, body2, separation, angle):
    """Apply the individual limits before deciding whether a line is drawn."""
    index = _ANGLES.index(angle)
    limits = (
        _PLANET_ORBS[body1][index] if body1 in _PLANET_ORBS else None,
        _PLANET_ORBS[body2][index] if body2 in _PLANET_ORBS else None,
    )
    orb = abs(separation - angle)
    admitted = tuple(body for body, limit in zip((body1, body2), limits)
                     if limit is not None and orb <= limit)
    if not admitted:
        state = "absent"
    elif len(admitted) == 2 or None in limits:
        state = "full"
    else:
        state = "one_way"
    return HuberAspectLink(body1, body2, angle, separation, orb, *limits, state,
                           admitted[0] if state == "one_way" else None)


def _truth(page, phases, bodies, orientation, links):
    """Keep the completeness of the figure separate from the type of each edge."""
    states = {edge.state for edge in links}
    if "absent" in states:
        status = "incomplete"
    elif "one_way" in states:
        status = "one_way"
    else:
        status = "full"
    return HuberFigureTruth(f"{_SOURCE_PDF}#page={page - 1}", f"{_SOURCE_PDF}#page=57",
                            phases, bodies, orientation, status, links)


def _match_diagram(diagram, bodies, longitudes, edges):
    diagram_edges = tuple(
        (i, j, diagram.phases[j] - diagram.phases[i])
        for i, j in combinations(range(len(diagram.phases)), 2)
        if (i, j) not in diagram.omitted
    )
    candidates = []
    # A fixed figure can start at any of its positions and can be reflected.
    # Branches follow the diagram's directed phases, even for sparse figures.
    for ordered, direction, orientation in ((bodies, 1, "forward"), (bodies[::-1], -1, "reflected")):
        for start in range(len(ordered)):
            assigned = ordered[start:] + ordered[:start]
            links = []
            for i, j, phase in diagram_edges:
                first, second = assigned[i], assigned[j]
                angle = min(phase, 360 - phase)
                edge = edges[first, second, angle]
                if edge.state == "absent":
                    if (i, j) not in diagram.optional_pairs:
                        break
                elif abs(angular_distance(longitudes[second] - longitudes[first],
                                          direction * phase) - edge.orb_deg) > 1e-9:
                    break
                links.append(edge)
            else:
                missing = sum(edge.state == "absent" for edge in links)
                if missing <= 1:
                    one_way = sum(edge.state == "one_way" for edge in links)
                    candidates.append((missing, one_way, assigned, orientation, tuple(links)))
    if not candidates:
        return None
    _, _, assigned, orientation, links = min(candidates, key=lambda candidate: candidate[:3])
    return _truth(diagram.page, diagram.phases, assigned, orientation, links)


def _match_diamonds(bodies, longitudes, edges):
    """Find maximal sets on the 30° lattice with every pair admitted.

    The ideal drawing has eleven vertices, and pp. 363 and 366 explicitly
    admit eight vertices with all 28 pair links. No subset of a detected
    Diamond is reported as a second Diamond.
    """
    found = []
    maximal_sets = []
    for count in range(len(bodies), 7, -1):
        for group in combinations(bodies, count):
            group_set = frozenset(group)
            if any(group_set < seen for seen in maximal_sets):
                continue
            origin = longitudes[group[0]]
            phases = tuple(30 * round((longitudes[body] - origin) / 30) % 360 for body in group)
            if len(set(phases)) != count:
                continue
            links = tuple(
                edges[group[i], group[j], angular_distance(phases[i], phases[j])]
                for i, j in combinations(range(count), 2)
            )
            if all(link.state != "absent" for link in links):
                maximal_sets.append(group_set)
                found.append(_truth(363, phases, group, "forward", links))
    return found


def _find_figures(
    positions: Mapping[str, float], names: tuple[str, ...],
) -> list[tuple[str, HuberFigureTruth]]:
    """Match the admitted figures using one per-chart, directional edge ledger."""
    node = next((name for name in _NORTH_NODE_NAMES if name in positions), None)
    longitudes = {body: longitude % 360 for body, longitude in positions.items()
                  if body in _PLANET_ORBS or body == node}
    bodies = tuple(sorted(longitudes, key=lambda body: (longitudes[body], body)))
    edges = {}
    for first, second in combinations(sorted(bodies), 2):
        separation = angular_distance(longitudes[first], longitudes[second])
        for angle in _ANGLES:
            link = _edge(first, second, separation, angle)
            edges[first, second, angle] = edges[second, first, angle] = link

    found = []
    for name in names:
        if name == "Diamond":
            found.extend((name, result) for result in _match_diamonds(bodies, longitudes, edges))
        else:
            diagram = _DIAGRAMS[name]
            for group in combinations(bodies, len(diagram.phases)):
                match = _match_diagram(diagram, group, longitudes, edges)
                if match is not None:
                    found.append((name, match))
    return found

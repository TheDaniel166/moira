"""Source-defined Huber aspect figures and directional orb evidence.

Bruno and Louise Huber and Michael Alexander Huber, *Astrología de la
figura de aspectos* (API Ediciones España, 2003), pp. 58–61 and 445–448,
with the full and incomplete quadrilaterals on pp. 368–372.
The figures use the links drawn in the diagrams, including omitted chords.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations, product
from typing import Iterator, Literal, Mapping

from .constants import Body
from .coordinates import angular_distance


_SOURCE_PDF = (
    "https://www.astrologiaespecial.com/wp-content/uploads/2016/10/"
    "Astrologia_de_la_figura_de_aspectos-Huber.pdf"
)
_ANGLES = (30, 60, 90, 120, 150, 180, 0)
# Shared coloured columns on p. 58: sextile with quincunx, opposition
# with conjunction. These figures require links between distinct vertices.
_PLANET_ORBS = {
    **dict.fromkeys((Body.SUN, Body.MOON), (3, 5, 6, 8, 5, 9, 9)),
    **dict.fromkeys((Body.MERCURY, Body.VENUS, Body.JUPITER), (2, 4, 5, 6, 4, 7, 7)),
    **dict.fromkeys((Body.MARS, Body.SATURN), (1.5, 3, 4, 5, 3, 6, 6)),
    **dict.fromkeys((Body.URANUS, Body.NEPTUNE, Body.PLUTO), (1, 2, 3, 4, 2, 5, 5)),
}
_NORTH_NODE_NAMES = (Body.TRUE_NODE, "North Node", Body.MEAN_NODE)
_SPIRITUAL_POINTS = frozenset((Body.URANUS, Body.NEPTUNE, Body.PLUTO, *_NORTH_NODE_NAMES))
_QUADRILATERAL_SOURCE = f"{_SOURCE_PDF}#page=368"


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
    completeness: Literal["complete", "incomplete", "unclassified"] = "unclassified"
    completeness_reasons: tuple[str, ...] = ()
    completeness_source: str = ""
    vertex_members: tuple[tuple[str, ...], ...] = ()
    vertex_conjunctions: tuple[HuberAspectLink, ...] = ()


@dataclass(frozen=True, slots=True)
class _Diagram:
    """Printed page and ideal phases with intentionally open and optional sides."""

    page: int
    phases: tuple[int, ...]
    omitted: tuple[tuple[int, int], ...] = ()
    optional_pairs: tuple[tuple[int, int], ...] = ()


_DIAGRAMS = {
    "Achievement Triangle": _Diagram(244, (0, 90, 270)),
    "Ambivalence Triangle": _Diagram(256, (0, 60, 240)),
    "Irritation Triangle": _Diagram(291, (0, 30, 210)),
    "Large Talent Triangle": _Diagram(249, (0, 120, 240)),
    "Small Talent Triangle": _Diagram(253, (0, 60, 120)),
    "Search Figure": _Diagram(300, (0, 30, 240)),
    "Dominant Triangle": _Diagram(329, (0, 120, 210)),
    "Projection Figure": _Diagram(305, (0, 150, 210)),
    "Eye": _Diagram(317, (0, 30, 60)),
    "Large Learning Triangle": _Diagram(328, (0, 60, 270)),
    "Medium Learning Triangle": _Diagram(327, (0, 90, 330)),
    "Small Learning Triangle": _Diagram(325, (0, 60, 90)),
    "Achievement Square": _Diagram(235, (0, 90, 180, 270)),
    "Righteousness Rectangle": _Diagram(267, (0, 60, 180, 240)),
    # Louise Huber identifies the form missing one semisextile on p. 419.
    "Irritation Rectangle": _Diagram(293, (0, 30, 180, 210), optional_pairs=((0, 1), (2, 3))),
    "Double Ambivalence Figure": _Diagram(258, (0, 90, 150, 270)),
    "Cradle": _Diagram(280, (0, 60, 120, 180)),
    "Kite": _Diagram(273, (0, 60, 180, 300)),
    "Striving Figure": _Diagram(340, (0, 150, 180, 210)),
    "Trapeze": _Diagram(333, (0, 90, 210, 300)),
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
    "Megaphone": _Diagram(373, (0, 30, 60, 240)),
    "Animated Figure": _Diagram(374, (0, 30, 90, 270)),
    "Provocative Figure": _Diagram(376, (0, 60, 90, 270)),
    "Arena": _Diagram(378, (0, 90, 120, 270)),
    "Streamer": _Diagram(379, (0, 150, 180, 240)),
    "Decorative Figure": _Diagram(381, (0, 60, 240, 270)),
    "Bijou": _Diagram(383, (0, 60, 210, 240)),
    "Detective": _Diagram(386, (0, 60, 90, 120)),
    "Recorder": _Diagram(388, (0, 30, 90, 150)),
    "Model": _Diagram(390, (0, 90, 150, 210)),
    "Representative": _Diagram(392, (0, 30, 120, 240)),
    "Stage": _Diagram(396, (0, 30, 150, 180)),
    "Magic Cap": _Diagram(398, (0, 30, 300, 330)),
    "UFO": _Diagram(401, (0, 60, 270, 330)),
    "Surfer": _Diagram(403, (0, 90, 120, 150)),
    "Oscillo": _Diagram(405, (0, 120, 150, 210)),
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
    return HuberAspectLink(body1, body2, angle, float(separation), float(orb), *limits, state,
                           admitted[0] if state == "one_way" else None)


def _iter_aspect_links(positions: Mapping[str, float]) -> Iterator[HuberAspectLink]:
    """Evaluate each unordered pair in an already selected Huber point set."""
    for first, second in combinations(sorted(positions), 2):
        separation = angular_distance(positions[first], positions[second])
        for angle in _ANGLES:
            yield _edge(first, second, separation, angle)


def _truth(page, phases, vertices, orientation, links, *, quadrilateral=False,
           variant=None, conjunctions=()):
    """Expose link condition separately from the authors' figure classification."""
    one_way = sum(edge.state == "one_way" for edge in links)
    status = "incomplete" if variant else "one_way" if one_way else "full"
    reasons = [variant] if variant else []
    if quadrilateral:
        if 2 <= one_way <= 3:
            reasons.append("two_or_three_one_way_links")
        elif one_way > 3:
            reasons.append("more_than_three_one_way_links")
        if sum(body in _SPIRITUAL_POINTS for vertex in vertices for body in vertex) > 1:
            reasons.append("multiple_spiritual_points")
        if variant or 2 <= one_way <= 3:
            completeness = "incomplete"
        else:
            completeness = "unclassified" if reasons else "complete"
    else:
        if one_way:
            reasons.append("one_way_link")
        completeness = "incomplete" if reasons else "complete"
    rule_source = _QUADRILATERAL_SOURCE if quadrilateral else f"{_SOURCE_PDF}#page=231"
    if variant == "missing_semisextile":
        rule_source = f"{_SOURCE_PDF}#page={418 if page == 293 else 362}"
    return HuberFigureTruth(
        source=f"{_SOURCE_PDF}#page={page - 1}", orb_source=f"{_SOURCE_PDF}#page=57",
        phases_deg=phases, vertex_bodies=tuple(vertex[0] for vertex in vertices),
        orientation=orientation, status=status, links=links,
        completeness=completeness, completeness_reasons=tuple(reasons),
        completeness_source=rule_source,
        vertex_members=vertices, vertex_conjunctions=conjunctions,
    )


def _assignments(vertices):
    """Rotate a circular assignment and check both orientations of the diagram."""
    mirrored = tuple(vertex[::-1] for vertex in vertices[::-1])
    for ordered, direction, orientation in ((vertices, 1, "forward"), (mirrored, -1, "reflected")):
        for start in range(len(ordered)):
            yield ordered[start:] + ordered[:start], direction, orientation


def _oriented_link(first, second, phase, longitudes, edges):
    """Identify the drawn branch, or preserve the measured missing edge."""
    angle = angular_distance(phase, 0)
    link = edges[first, second, angle]
    if link.state != "absent":
        error = angular_distance(longitudes[second] - longitudes[first], phase)
        if abs(error - link.orb_deg) > 1e-9:
            return None
    return link


def _is_quadrilateral(diagram):
    return len(diagram.phases) == 4 and not diagram.omitted


def _match_diagram(diagram, bodies, longitudes, edges):
    diagram_edges = tuple(pair for pair in combinations(range(len(diagram.phases)), 2)
                          if pair not in diagram.omitted)
    quadrilateral = _is_quadrilateral(diagram)
    diagonals = frozenset(((0, 2), (1, 3))) if quadrilateral else frozenset()
    candidates = []
    for assigned, direction, orientation in _assignments(tuple((body,) for body in bodies)):
        if any(
            edges[assigned[i][0], assigned[j][0], angle].state != "absent"
            for i, j in diagram.omitted
            for angle in _ANGLES
        ):
            continue
        links = []
        variant = None
        for i, j in diagram_edges:
            phase = direction * (diagram.phases[j] - diagram.phases[i])
            link = _oriented_link(assigned[i][0], assigned[j][0], phase, longitudes, edges)
            if link is None:
                break
            if link.state == "absent":
                if variant:
                    break
                if (i, j) in diagonals:
                    variant = "missing_diagonal"
                elif (i, j) in diagram.optional_pairs:
                    variant = "missing_semisextile"
                else:
                    break
            links.append(link)
        else:
            one_way = sum(edge.state == "one_way" for edge in links)
            candidates.append((bool(variant), one_way, assigned, orientation, tuple(links), variant))
    if not candidates:
        return None
    _, _, assigned, orientation, links, variant = min(candidates, key=lambda candidate: candidate[:3])
    return _truth(diagram.page, diagram.phases, assigned, orientation, links,
                  quadrilateral=quadrilateral, variant=variant)


def _split_vertex_groups(bodies, longitudes, edges):
    """Enumerate the one- and two-conjunction cases drawn on p. 370."""
    linked = {body for body in bodies
              if any(edges[body, other, angle].state != "absent"
                     for other in bodies if body != other for angle in _ANGLES[:-1])}
    conjunctions = [pair for pair in combinations(bodies, 2)
                    if set(pair) <= linked and edges[(*pair, 0)].state != "absent"]
    for split_count in (1, 2):
        for pairs in combinations(conjunctions, split_count):
            used = {body for pair in pairs for body in pair}
            if len(used) != 2 * split_count:
                continue
            centres = {}
            for first, second in pairs:
                a, b = longitudes[first], longitudes[second]
                signed_gap = (b - a + 180) % 360 - 180
                ordered = (first, second) if signed_gap >= 0 else (second, first)
                centres[ordered] = (a + signed_gap / 2) % 360
            for singles in combinations((body for body in bodies if body in linked and body not in used),
                                        4 - split_count):
                positions = {**centres, **{(body,): longitudes[body] for body in singles}}
                yield tuple(sorted(positions, key=lambda vertex: (positions[vertex], vertex)))


def _split_links(phases, vertices, direction, longitudes, edges):
    """Match a genuinely open corner or a side replaced by two crossed aspects."""
    split = tuple(i for i, vertex in enumerate(vertices) if len(vertex) == 2)
    if len(split) == 2 and split[1] - split[0] not in (1, 3):
        return None
    links = []
    corner_links = []
    for i, j in combinations(range(4), 2):
        first, second = vertices[i], vertices[j]
        phase = direction * (phases[j] - phases[i])
        if (i, j) == split:
            # Along the perimeter the inside endpoints would close the side.
            # The two parallel-index chords interleave and cross.
            facing = (first[-1], second[0]) if j == i + 1 else (first[0], second[-1])
            open_side = _oriented_link(*facing, phase, longitudes, edges)
            crossed = tuple(_oriented_link(a, b, phase, longitudes, edges)
                            for a, b in zip(first, second))
            if (open_side is None or open_side.state != "absent"
                    or any(link is None or link.state == "absent" for link in crossed)):
                return None
            links.extend((open_side, *crossed))
            continue
        candidates = [
            link for a, b in product(first, second)
            if (link := _oriented_link(a, b, phase, longitudes, edges)) is not None
            and link.state != "absent"
        ]
        if not candidates:
            return None
        if len(split) == 1 and split[0] in (i, j):
            corner_links.append({body for link in candidates for body in (link.body1, link.body2)
                                 if body in vertices[split[0]]})
        links.append(min(candidates, key=lambda link: (
            link.state == "one_way", link.orb_deg, link.body1, link.body2,
        )))
    if corner_links and set.intersection(*corner_links):
        return None
    return tuple(links)


def _match_split_diagram(diagram, vertices, longitudes, edges):
    matches = []
    for assigned, direction, orientation in _assignments(vertices):
        links = _split_links(diagram.phases, assigned, direction, longitudes, edges)
        if links is not None:
            matches.append((sum(link.state == "one_way" for link in links),
                            assigned, orientation, links))
    if not matches:
        return None
    _, assigned, orientation, links = min(matches, key=lambda match: match[:2])
    conjunctions = tuple(edges[(*vertex, 0)] for vertex in assigned if len(vertex) == 2)
    variant = "split_vertex" if len(conjunctions) == 1 else "crossed_side"
    return _truth(diagram.page, diagram.phases, assigned, orientation, links,
                  quadrilateral=True, variant=variant, conjunctions=conjunctions)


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
                found.append(_truth(363, phases, tuple((body,) for body in group), "forward", links))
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
    for link in _iter_aspect_links(longitudes):
        first, second, angle = link.body1, link.body2, link.angle_deg
        edges[first, second, angle] = edges[second, first, angle] = link

    split_groups = tuple(_split_vertex_groups(bodies, longitudes, edges)) if any(
        name != "Diamond" and _is_quadrilateral(_DIAGRAMS[name]) for name in names
    ) else ()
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
            if _is_quadrilateral(diagram):
                split_matches = {}
                for vertices in split_groups:
                    match = _match_split_diagram(diagram, vertices, longitudes, edges)
                    if match is not None:
                        members = frozenset(body for vertex in match.vertex_members for body in vertex)
                        rank = (sum(link.state == "one_way" for link in match.links), match.vertex_members)
                        if members not in split_matches or rank < split_matches[members][0]:
                            split_matches[members] = rank, match
                found.extend((name, match) for _, match in split_matches.values())
    return found

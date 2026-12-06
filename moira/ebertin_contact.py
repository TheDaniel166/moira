"""Reinhold Ebertin's contact cosmogram on concentric 90° rings."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations, product
from numbers import Real
from typing import Literal

from .ebertin import (
    EbertinMidpoint, EbertinPosition, _cosmogram_longitudes, _cosmogram_midpoint,
    _degrees, _display_longitude, _factor_identity, _hard_contact,
)

__all__ = [
    "EbertinContact", "EbertinContactCosmogram", "EbertinContactRing", "ebertin_contact_cosmogram",
]

_ANGLES = (0, 90, 180)
_OverlayKind = Literal["transit", "direction"]
_OVERLAY_CEILINGS = {"transit": Fraction(1), "direction": Fraction(1, 2)}
_SOURCES = (
    "https://books.google.com/books/about/Applied_Cosmobiology.html?id=StXHygAACAAJ",
    "https://www.scribd.com/document/810008263/Astrological-Healing-the-History-and-Practice-"
    "of-Ebertin-Reinhold-1989-York-Beach-Me-S-Weiser-9780877287117-A7b8d276081af64ea1a51",
    "https://www.scribd.com/document/929959083/The-Combination-of-Stellar-Influences-Ebertin-Reinhold-Z-Library",
)


@dataclass(frozen=True, slots=True)
class EbertinContactRing:
    """Plot coordinates and midpoint axes from one labelled chart."""

    label: str
    positions: tuple[EbertinPosition, ...]
    midpoints: tuple[EbertinMidpoint, ...]
    node: str | None


@dataclass(frozen=True, slots=True)
class EbertinContact:
    """Contact between two rings, retaining factor and midpoint provenance.

    One factor name identifies a position. Two names identify a midpoint
    within the named ring. ``angle_deg`` and ``separation_deg`` refer to the
    displayed endpoints. ``angle_options_deg`` also includes any equivalent
    angle when opposing midpoint operands make either endpoint eligible.
    """

    first_ring: str
    first_factors: tuple[str, ...]
    second_ring: str
    second_factors: tuple[str, ...]
    angle_deg: int
    angle_options_deg: tuple[int, ...]
    separation_deg: float
    orb_deg: float


@dataclass(frozen=True, slots=True)
class EbertinContactCosmogram:
    """Concentric 90° rings and their cross-ring contacts, closest first."""

    rings: tuple[EbertinContactRing, ...]
    direct_contacts: tuple[EbertinContact, ...]
    midpoint_contacts: tuple[EbertinContact, ...]
    same_pair_contacts: tuple[EbertinContact, ...]
    overlay_ring: str | None
    overlay_contacts: tuple[EbertinContact, ...]
    orb_deg: Fraction
    overlay_orb_deg: Fraction | None
    dial_size_deg: int = 90
    dial_top_deg: int = 0
    sources: tuple[str, ...] = _SOURCES
    overlay_kind: _OverlayKind | None = None


# The working coordinate keeps exact longitude through contact admission.
_Coordinate = tuple[tuple[str, ...], Fraction, bool]


def _compare(
    first_ring: str,
    second_ring: str,
    pairs: Iterable[tuple[_Coordinate, _Coordinate]],
    limit: Fraction,
) -> Iterable[tuple[Fraction, EbertinContact]]:
    for (first_factors, first, first_antipodal), (second_factors, second, second_antipodal) in pairs:
        angle, separation, orb = _hard_contact(first, second, _ANGLES)
        if orb <= limit:
            angles = {angle}
            if first_antipodal or second_antipodal:
                angles.add(180 - angle)
            yield orb, EbertinContact(
                first_ring, first_factors, second_ring, second_factors,
                angle, tuple(sorted(angles)), float(separation), float(orb),
            )


def _closest_first(contacts: list[tuple[Fraction, EbertinContact]]) -> tuple[EbertinContact, ...]:
    return tuple(contact for _, contact in sorted(contacts, key=lambda pair: pair[0]))


def ebertin_contact_cosmogram(
    charts: Mapping[str, Mapping[str, Real]],
    *,
    orb_deg: Real = 1,
    nodes: Mapping[str, str] | None = None,
    overlay_ring: str | None = None,
    overlay_kind: _OverlayKind | None = None,
) -> EbertinContactCosmogram:
    """Compare labelled tropical charts using Ebertin's contact cosmogram.

    Provide two or more natal rings, up to eight rings including an optional
    named ring of supplied transit or directed factors. Mapping order runs
    from the innermost ring out. Use ``nodes`` to select a node per ring when
    multiple conventions are supplied. Omit unavailable chart factors.

    On the 90° dial contacts are conjunctions, squares or oppositions in
    full longitude. Midpoints are calculated within their own chart, and
    positions can contact the other chart's axes in either direction. The
    same named pair, such as Venus/Mars, can also match across natal rings.
    Different ascending Node conventions can match while keeping their names.
    The optional overlay compares its factors with each natal ring's factors
    and midpoint axes. It defaults to a transit overlay. Set ``overlay_kind``
    to ``"direction"`` for directed positions. The overlay uses the smaller
    of ``orb_deg`` and its ceiling of 1° for transits or 0.5° for directions.
    Admission uses a closed orb and unrounded coordinates.
    """
    if not isinstance(charts, Mapping) or not 2 <= len(charts) <= 8:
        raise ValueError("charts must contain two to eight labelled rings")
    if any(not isinstance(label, str) or not label.strip() for label in charts):
        raise ValueError("ring labels must be nonblank strings")
    if overlay_ring is not None and (
        not isinstance(overlay_ring, str) or overlay_ring not in charts or len(charts) < 3
    ):
        raise ValueError("overlay_ring must name a supplied ring alongside at least two natal rings")
    if overlay_kind is not None:
        if not isinstance(overlay_kind, str) or overlay_kind not in _OVERLAY_CEILINGS:
            raise ValueError("overlay_kind must be 'transit' or 'direction'")
        if overlay_ring is None:
            raise ValueError("overlay_kind requires overlay_ring")
    elif overlay_ring is not None:
        overlay_kind = "transit"
    if nodes is not None and (
        not isinstance(nodes, Mapping) or any(label not in charts or not isinstance(node, str)
                                              for label, node in nodes.items())
    ):
        raise ValueError("nodes must map supplied ring labels to node names")
    limit = _degrees(orb_deg, "orb_deg")
    if not 0 <= limit < 45:
        raise ValueError("orb_deg must be nonnegative and less than 45 degrees")
    overlay_limit = min(limit, _OVERLAY_CEILINGS[overlay_kind]) if overlay_kind is not None else None

    rings = []
    positions: dict[str, tuple[_Coordinate, ...]] = {}
    axes: dict[str, dict[tuple[str, ...], _Coordinate]] = {}
    for label, chart in charts.items():
        try:
            longitudes, node = _cosmogram_longitudes(chart, None if nodes is None else nodes.get(label))
        except ValueError as exc:
            raise ValueError(f"ring {label!r}: {exc}") from exc
        positions[label] = tuple(((name,), value, False) for name, value in longitudes.items())
        points = tuple(EbertinPosition(name, _display_longitude(lon, 360), _display_longitude(lon, 90), None)
                       for name, lon in longitudes.items())
        midpoints = []
        axes[label] = {}
        if label != overlay_ring:
            for (a, first), (b, second) in combinations(longitudes.items(), 2):
                middle, midpoint = _cosmogram_midpoint(a, b, first, second)
                axes[label][_factor_identity(a), _factor_identity(b)] = ((a, b), middle, midpoint.antipodal)
                midpoints.append(midpoint)
        rings.append(EbertinContactRing(label, points, tuple(midpoints), node))

    natal = tuple(label for label in charts if label != overlay_ring)
    direct, midpoints, same_pair, overlay = [], [], [], []
    for first, second in combinations(natal, 2):
        direct.extend(_compare(first, second, product(positions[first], positions[second]), limit))
        midpoints.extend(_compare(first, second, product(positions[first], axes[second].values()), limit))
        midpoints.extend(_compare(second, first, product(positions[second], axes[first].values()), limit))
        matching = ((axis, axes[second][pair]) for pair, axis in axes[first].items() if pair in axes[second])
        same_pair.extend(_compare(first, second, matching, limit))
    if overlay_ring is not None and overlay_limit is not None:
        for label in natal:
            targets = (*positions[label], *axes[label].values())
            overlay.extend(_compare(overlay_ring, label, product(positions[overlay_ring], targets), overlay_limit))

    return EbertinContactCosmogram(
        tuple(rings), _closest_first(direct), _closest_first(midpoints), _closest_first(same_pair),
        overlay_ring, _closest_first(overlay), limit, overlay_limit, overlay_kind=overlay_kind,
    )

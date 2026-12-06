"""Reinhold Ebertin's natal structural picture, grouped by focal factor."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from numbers import Real

from .constants import Body
from .ebertin import (
    EbertinAspect, EbertinCosmogram, EbertinMidpointContact, EbertinOrbPolicy,
    EbertinPosition, _degrees, _hard_contact, ebertin_cosmogram,
)
from .midpoints import _midpoint

__all__ = [
    "EbertinStructuralAspect", "EbertinStructuralElement", "EbertinStructuralMidpoint",
    "EbertinStructuralPicture", "ebertin_structural_picture",
]

_SOURCES = (
    "https://www.scribd.com/document/929959083/The-Combination-of-Stellar-Influences-Ebertin-Reinhold-Z-Library",
    "https://www.astro.com/astrologie/hue150302_g.htm?lang=r&nhor=12",
)
_NODE_NAMES = (Body.TRUE_NODE, Body.MEAN_NODE, "North Node")
_FACTOR_ORDER = {name: i for i, name in enumerate((*Body.ALL_PLANETS, "Node", "MC", "Asc"))}


@dataclass(frozen=True, slots=True)
class EbertinStructuralAspect:
    """A focal factor's aspect and its optional pair interpretation."""

    aspect: EbertinAspect
    reference_key: tuple[str, ...]
    note: str | None


@dataclass(frozen=True, slots=True)
class EbertinStructuralMidpoint:
    """A focal factor's direct or indirect half-sum and its interpretation key."""

    contact: EbertinMidpointContact
    reference_key: tuple[str, ...]
    note: str | None


@dataclass(frozen=True, slots=True)
class EbertinStructuralElement:
    """Position, aspects and half-sums gathered around one natal factor."""

    focus: EbertinPosition
    aspects: tuple[EbertinStructuralAspect, ...]
    midpoint_contacts: tuple[EbertinStructuralMidpoint, ...]


@dataclass(frozen=True, slots=True)
class EbertinStructuralPicture:
    """The natal cosmogram and its structural elements in factor order."""

    cosmogram: EbertinCosmogram
    elements: tuple[EbertinStructuralElement, ...]
    sources: tuple[str, ...] = _SOURCES


def _reference_key(factors: tuple[str, ...]) -> tuple[str, ...]:
    canonical = tuple("Node" if name in _NODE_NAMES else name for name in factors)
    focus, pair = (canonical[:1], canonical[1:]) if len(canonical) == 3 else ((), canonical)
    return (*focus, *sorted(pair, key=_FACTOR_ORDER.__getitem__))


def _reference_notes(notes: Mapping[tuple[str, ...], str] | None) -> dict[tuple[str, ...], str]:
    if notes is None:
        return {}
    if not isinstance(notes, Mapping):
        raise ValueError("notes must be a mapping from factor tuples to text")
    result = {}
    for factors, note in notes.items():
        if (not isinstance(factors, tuple) or len(factors) not in (2, 3)
                or any(not isinstance(name, str) or (name not in _FACTOR_ORDER and name not in _NODE_NAMES)
                       for name in factors) or not isinstance(note, str)):
            raise ValueError("notes require two or three cosmogram factor names and text")
        key = _reference_key(factors)
        if len(set(key)) != len(key):
            raise ValueError("notes must name distinct factors")
        if key in result and result[key] != note:
            raise ValueError(f"conflicting notes for {key}")
        result[key] = note
    return result


def _aspect_rows(
    longitudes: Mapping[str, Fraction], limit: Fraction, notes: Mapping[tuple[str, ...], str],
) -> dict[str, list[EbertinStructuralAspect]]:
    rows: dict[str, list[EbertinStructuralAspect]] = {name: [] for name in longitudes}
    admitted = []
    for (first, left), (second, right) in combinations(longitudes.items(), 2):
        angle, separation, orb = _hard_contact(left, right)
        soft_angle = 60 if separation < 90 else 120
        if (soft_orb := abs(separation - soft_angle)) < orb:
            angle, orb = soft_angle, soft_orb
        if orb <= limit:
            admitted.append((orb, first, second, angle, separation))
    for orb, first, second, angle, separation in sorted(admitted, key=lambda hit: hit[0]):
        key = _reference_key((first, second))
        for focus, partner in ((first, second), (second, first)):
            aspect = EbertinAspect(focus, partner, angle, float(separation), float(orb))
            rows[focus].append(EbertinStructuralAspect(aspect, key, notes.get(key)))
    return rows


def _midpoint_orb(contact: EbertinMidpointContact, longitudes: Mapping[str, Fraction]) -> Fraction:
    pair = contact.midpoint
    axis = _midpoint(longitudes[pair.body1], longitudes[pair.body2])
    # The other endpoint has the same orb on the 45-degree grid.
    return _hard_contact(axis, longitudes[contact.focus])[2]


def ebertin_structural_picture(
    planet_longitudes: Mapping[str, Real],
    *,
    orb_policy: EbertinOrbPolicy = EbertinOrbPolicy(),
    node: str | None = None,
    notes: Mapping[tuple[str, ...], str] | None = None,
) -> EbertinStructuralPicture:
    """Build the structural picture from tropical natal positions in degrees.

    Each supplied cosmogram factor has one row. The rows admit conjunction,
    semisquare, sextile, square, trine, sesquiquadrate and opposition between
    factors. Half-sums follow the hard-angle geometry of the natal cosmogram,
    evaluating both ends of the full-zodiac midpoint axis before projection.
    All contacts use the supplied natal orb policy and unrounded inputs.

    Optional notes use ``(factor, partner)`` or ``(focus, midpoint_a,
    midpoint_b)`` keys. The two factors in a pair can be given in either
    order. ``Node`` references the selected ascending lunar node convention.
    """
    annotations = _reference_notes(notes)
    radix = ebertin_cosmogram(planet_longitudes, orb_policy=orb_policy, node=node)
    exact = {position.name: _degrees(planet_longitudes[position.name], f"{position.name} longitude") % 360
             for position in radix.positions}
    aspects = _aspect_rows(exact, _degrees(orb_policy.aspect_orb_deg, "aspect_orb_deg"), annotations)

    midpoints: dict[str, list[EbertinStructuralMidpoint]] = {name: [] for name in exact}
    for contact in sorted(radix.midpoint_contacts, key=lambda hit: _midpoint_orb(hit, exact)):
        key = _reference_key((contact.focus, contact.midpoint.body1, contact.midpoint.body2))
        midpoints[contact.focus].append(EbertinStructuralMidpoint(contact, key, annotations.get(key)))

    return EbertinStructuralPicture(radix, tuple(
        EbertinStructuralElement(focus, tuple(aspects[focus.name]), tuple(midpoints[focus.name]))
        for focus in radix.positions
    ))

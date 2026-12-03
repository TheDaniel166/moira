"""Hamburg School axis profiles from supplied ecliptic longitudes.

The geometry follows Alfred Witte's *Das Planetenbild* (1924), pp. 15–16,
and Ludwig Rudolph's rules 13–16 in *17 Gesetze für Planetenbilder* (1979).
The calculation uses exact arithmetic on the supplied numerical values.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
from math import inf, nextafter
from numbers import Real
from typing import Literal

from .midpoints import _VALID_DIALS, _midpoint

__all__ = [
    "UranianFactor", "UranianLongitudeEvidence", "UranianAxisTerm", "UranianPicture",
    "UranianSensitivePoint", "UranianSensitiveHit", "UranianPictureProfile", "UranianPictureGroup",
    "uranian_sensitive_point", "uranian_picture_profile",
]

_WITTE = "https://www.astrax.de/pdf/31_Das%20Planetenbild_1924%20AstrBlaetter%2015-19.pdf#page=3"
_RUDOLPH = "https://witte-verlag.com/hamburger-hefte/datenbank/823-17-gesetze-fuer-planetenbilder.html"
_Layer = Literal["natal", "progressed", "directed", "transiting"]
_CIRCLE = Fraction(360)


def _degrees(value: float, label: str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{label} must be a finite number in degrees")
    try:
        exact = Fraction(value)
        float(exact)
    except (OverflowError, TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be a finite number in degrees") from exc
    return exact


def _signed_offset(delta: Fraction, period: Fraction) -> Fraction:
    half = period / 2
    return (delta + half) % period - half


def _display_longitude(longitude: Fraction, period: Fraction) -> float:
    return min(float(longitude % period), nextafter(float(period), -inf))


@dataclass(frozen=True, slots=True)
class UranianFactor:
    """A named ecliptic longitude belonging to one chart layer."""

    name: str
    longitude_deg: float
    layer: _Layer = "natal"

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("Uranian factor names must be nonempty")
        if self.layer not in ("natal", "progressed", "directed", "transiting"):
            raise ValueError("Uranian factor layer must be natal, progressed, directed, or transiting")
        _degrees(self.longitude_deg, f"{self.name} longitude")
        object.__setattr__(self, "name", self.name.strip())


@dataclass(frozen=True, slots=True)
class UranianLongitudeEvidence:
    """The full-circle and dial geometry of a term relative to the profile axis.

    A midpoint's source longitude is its shorter-arc result. On the full
    wheel its opposite end may be used for the match. The reported full-circle
    offset refers to the source longitude and the dial offset to the match.
    """

    longitude_deg: float
    matched_longitude_deg: float
    dial_longitude_deg: float
    full_circle_offset_deg: float
    dial_offset_deg: float

    @property
    def orb_deg(self) -> float:
        """Return the magnitude of the signed dial residual."""
        return abs(self.dial_offset_deg)


@dataclass(frozen=True, slots=True)
class UranianAxisTerm:
    """A single factor or a two-factor midpoint admitted at the reference axis."""

    factors: tuple[UranianFactor, ...]
    geometry: UranianLongitudeEvidence


@dataclass(frozen=True, slots=True)
class UranianPicture:
    """Two disjoint terms in a two-, three-, or four-factor picture."""

    left: UranianAxisTerm
    right: UranianAxisTerm
    full_circle_offset_deg: float
    dial_offset_deg: float

    @property
    def factor_count(self) -> int:
        """Count the operands in both terms."""
        return len(self.left.factors) + len(self.right.factors)

    @property
    def orb_deg(self) -> float:
        """Return the dial separation between the terms."""
        return abs(self.dial_offset_deg)


@dataclass(frozen=True, slots=True)
class UranianPictureGroup:
    """Two natal midpoint axes joined by a moving factor or a third midpoint."""

    terms: tuple[UranianAxisTerm, UranianAxisTerm, UranianAxisTerm]
    max_pair_orb_deg: float

    @property
    def factor_count(self) -> int:
        """Count the distinct layer-qualified operands on the common axis."""
        return sum(len(term.factors) for term in self.terms)

    @property
    def activations(self) -> tuple[UranianAxisTerm, ...]:
        """Return terms containing a progressed, directed, or transiting factor."""
        return tuple(term for term in self.terms if any(factor.layer != "natal" for factor in term.factors))


@dataclass(frozen=True, slots=True)
class UranianSensitivePoint:
    """The sensitive longitude A + B − C, with all three source factors."""

    first: UranianFactor
    second: UranianFactor
    subtract: UranianFactor

    @property
    def longitude_deg(self) -> float:
        """Return the full-circle longitude of the formula."""
        return _display_longitude(_sensitive_longitude(self), _CIRCLE)


@dataclass(frozen=True, slots=True)
class UranianSensitiveHit:
    """A supplied sensitive-point formula reached by the reference axis."""

    point: UranianSensitivePoint
    geometry: UranianLongitudeEvidence


@dataclass(frozen=True, slots=True)
class UranianPictureProfile:
    """Admitted equations and longitude evidence around a chosen dial axis."""

    axis_longitude_deg: float
    axis_factor: UranianFactor | None
    dial_deg: float
    orb_deg: float
    terms: tuple[UranianAxisTerm, ...]
    pictures: tuple[UranianPicture, ...]
    sensitive_hits: tuple[UranianSensitiveHit, ...]
    sources: tuple[str, str] = (_WITTE, _RUDOLPH)
    groups: tuple[UranianPictureGroup, ...] = ()


def _sensitive_longitude(point: UranianSensitivePoint) -> Fraction:
    return (
        Fraction(point.first.longitude_deg) + Fraction(point.second.longitude_deg)
        - Fraction(point.subtract.longitude_deg)
    ) % _CIRCLE


def uranian_sensitive_point(
    first: UranianFactor, second: UranianFactor, subtract: UranianFactor,
) -> UranianSensitivePoint:
    """Construct a sensitive point from two addends and a subtrahend."""
    return UranianSensitivePoint(first, second, subtract)


def _factor_key(factor: UranianFactor) -> tuple[_Layer, str]:
    return factor.layer, factor.name.casefold()


def _evidence(
    longitude: Fraction, matched: Fraction, axis: Fraction, dial: Fraction,
) -> UranianLongitudeEvidence:
    return UranianLongitudeEvidence(
        _display_longitude(longitude, _CIRCLE), _display_longitude(matched, _CIRCLE),
        _display_longitude(matched, dial), float(_signed_offset(longitude - axis, _CIRCLE)),
        float(_signed_offset(matched - axis, dial)),
    )


def _picture_groups(
    terms: tuple[UranianAxisTerm, ...], edges: list[dict[int, float]],
) -> tuple[UranianPictureGroup, ...]:
    natal_pairs = [
        i for i, term in enumerate(terms)
        if len(term.factors) == 2 and all(factor.layer == "natal" for factor in term.factors)
    ]
    groups = {}
    for left, right in combinations(natal_pairs, 2):
        if right not in edges[left]:
            continue
        # All three pair equations must hold. A common reference alone can
        # admit two terms on opposite edges of the orb that do not match.
        for third in sorted(edges[left].keys() & edges[right].keys()):
            term = terms[third]
            if len(term.factors) == 1 and term.factors[0].layer == "natal":
                continue
            key = tuple(sorted((left, right, third)))
            if key not in groups:
                groups[key] = UranianPictureGroup(
                    (terms[left], terms[right], term),
                    max(edges[left][right], edges[left][third], edges[right][third]),
                )
    return tuple(groups.values())


def uranian_picture_profile(
    axis: float | UranianFactor,
    factors: Iterable[UranianFactor],
    *,
    dial_deg: float = 90.0,
    orb_deg: float = 1.5,
    sensitive_points: Iterable[UranianSensitivePoint] = (),
) -> UranianPictureProfile:
    """Find all supplied factor and midpoint equations at the reference axis.

    The factors must use a common ecliptic frame. A named axis joins the
    factors if it was not supplied. A name can recur in another chart layer.
    Terms and the gap between picture terms must each meet the inclusive orb
    on the requested dial. On the 360° wheel the end of a midpoint axis
    closest to the reference is used, with ties keeping the shorter-arc result.
    Sensitive formulas are evaluated at their own longitude on the same dial.
    Five-/six-factor groups require two disjoint natal midpoint terms and a
    third disjoint term, with all three pairwise matches inside the same orb.
    """
    dial = _degrees(dial_deg, "Uranian dial")
    if dial not in _VALID_DIALS:
        raise ValueError("Uranian dial must be 360°, 90°, 45°, or 22.5°")
    orb = _degrees(orb_deg, "Uranian orb")
    if orb < 0:
        raise ValueError("Uranian orb must be nonnegative")

    axis_factor = axis if isinstance(axis, UranianFactor) else None
    focus = (_degrees(axis, "Uranian axis") if axis_factor is None else Fraction(axis_factor.longitude_deg)) % _CIRCLE
    supplied: dict[tuple[_Layer, str], UranianFactor] = {}
    for factor in factors:
        key = _factor_key(factor)
        if key in supplied:
            raise ValueError(f"Duplicate Uranian factor {factor.name!r} in the {factor.layer} layer")
        supplied[key] = factor
    if axis_factor is not None:
        key = _factor_key(axis_factor)
        existing = supplied.setdefault(key, axis_factor)
        if Fraction(existing.longitude_deg) % _CIRCLE != focus:
            raise ValueError("The Uranian axis conflicts with the supplied factor in that layer")
        axis_factor = existing

    indexed = tuple(supplied.values())
    longitudes = tuple(Fraction(factor.longitude_deg) % _CIRCLE for factor in indexed)
    admitted: list[tuple[frozenset[int], Fraction, Fraction, UranianAxisTerm]] = []
    for count in (1, 2):
        for indices in combinations(range(len(indexed)), count):
            longitude = longitudes[indices[0]] if count == 1 else _midpoint(
                longitudes[indices[0]], longitudes[indices[1]],
            )
            matched = longitude
            if count == 2 and dial == _CIRCLE and abs(_signed_offset(longitude - focus, _CIRCLE)) > 90:
                matched = (longitude + 180) % _CIRCLE
            offset = _signed_offset(matched - focus, dial)
            if abs(offset) <= orb:
                term = UranianAxisTerm(tuple(indexed[i] for i in indices), _evidence(longitude, matched, focus, dial))
                admitted.append((frozenset(indices), longitude, matched, term))

    pictures = []
    edges: list[dict[int, float]] = [{} for _ in admitted]
    for (i, (left_ids, left_lon, left_match, left)), (j, (right_ids, right_lon, right_match, right)) in combinations(
        enumerate(admitted), 2,
    ):
        if not left_ids.isdisjoint(right_ids):
            continue
        offset = _signed_offset(right_match - left_match, dial)
        if abs(offset) <= orb:
            pictures.append(UranianPicture(left, right, float(_signed_offset(right_lon - left_lon, _CIRCLE)), float(offset)))
            edges[i][j] = edges[j][i] = abs(float(offset))

    sensitive_hits = []
    for point in sensitive_points:
        longitude = _sensitive_longitude(point)
        if abs(_signed_offset(longitude - focus, dial)) <= orb:
            sensitive_hits.append(UranianSensitiveHit(point, _evidence(longitude, longitude, focus, dial)))

    terms = tuple(item[3] for item in admitted)
    return UranianPictureProfile(
        _display_longitude(focus, _CIRCLE), axis_factor, float(dial), float(orb),
        terms, tuple(pictures), tuple(sensitive_hits), groups=_picture_groups(terms, edges),
    )

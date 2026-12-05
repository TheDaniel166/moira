"""Hamburg School axis profiles from supplied ecliptic longitudes.

The geometry follows Alfred Witte's *Das Planetenbild* (1924), pp. 15–16,
and Ludwig Rudolph's rules 13–16 in *17 Gesetze für Planetenbilder* (1979).
The calculation uses exact arithmetic on the supplied numerical values.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import combinations, combinations_with_replacement
from math import inf, nextafter
from numbers import Real
from typing import Literal

from .midpoints import _VALID_DIALS, _midpoint

__all__ = [
    "UranianFactor", "UranianLongitudeEvidence", "UranianAxisTerm", "UranianPicture",
    "UranianSensitivePoint", "UranianSensitiveHit", "UranianPictureProfile", "UranianPictureGroup",
    "UranianDiscoveredAxis", "uranian_sensitive_point", "uranian_picture_profile", "uranian_discover_axes",
    "UranianSumDifferencePoint", "UranianSumDifferenceHit", "UranianSumDifferenceProfile",
    "uranian_sum_difference_profile",
]

_WITTE = "https://www.astrax.de/pdf/31_Das%20Planetenbild_1924%20AstrBlaetter%2015-19.pdf#page=3"
_WITTE_DISCOVERY = "https://www.astrax.de/pdf/44_Direktionen%20und%20Planetenbilder.pdf#page=3"
_WITTE_EARTH = "https://www.astrax.de/pdf/13_Das%20Jahreshoroskop%20der%20Erde%201922.pdf#page=5"
_WITTE_EQUATIONS = "https://www.astrax.de/pdf/16_Das%20Verhaeltnis%20der%20sensitiven%20Punkte%20zueinander.pdf#page=5"
_RUDOLPH = "https://witte-verlag.com/hamburger-hefte/datenbank/823-17-gesetze-fuer-planetenbilder.html"
_Layer = Literal["natal", "progressed", "directed", "transiting"]
_SumDifferenceKind = Literal["sum", "difference"]
_SumDifferenceReference = Literal["aries", "witte_earth"]
_CIRCLE = Fraction(360)


def _degrees(value: float | Fraction, label: str) -> Fraction:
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
    longitude_deg: float | Fraction
    layer: _Layer = "natal"

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("Uranian factor names must be nonempty")
        if self.layer not in ("natal", "progressed", "directed", "transiting"):
            raise ValueError("Uranian factor layer must be natal, progressed, directed, or transiting")
        _degrees(self.longitude_deg, f"{self.name} longitude")
        object.__setattr__(self, "name", self.name.strip())


def _rotate_factors(factors: Iterable[UranianFactor], arc: Fraction) -> tuple[UranianFactor, ...]:
    rotated = []
    for factor in factors:
        longitude = (Fraction(factor.longitude_deg) + arc) % _CIRCLE
        value = longitude if isinstance(factor.longitude_deg, Fraction) else _display_longitude(longitude, _CIRCLE)
        rotated.append(replace(factor, longitude_deg=value))
    return tuple(rotated)


def _weighted_phase_motion(
    before: tuple[Fraction, ...], after: tuple[Fraction, ...], weights: tuple[int, ...],
) -> tuple[Fraction, Fraction]:
    increments = tuple(
        weight * _signed_offset(end - start, _CIRCLE)
        for start, end, weight in zip(before, after, weights, strict=True)
    )
    return sum(increments, Fraction()), sum(map(abs, increments), Fraction())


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
class UranianDiscoveredAxis:
    """A discovered common dial axis and every term on its enclosing arc."""

    axis_deg: float
    dial_deg: float
    orb_deg: float
    span_deg: float
    terms: tuple[UranianAxisTerm, ...]
    sources: tuple[str, str] = (_WITTE_DISCOVERY, _RUDOLPH)

    @property
    def factor_count(self) -> int:
        """Count distinct chart-layer and factor-name combinations."""
        return len({_factor_key(factor) for term in self.terms for factor in term.factors})

    @property
    def operand_count(self) -> int:
        """Count all operand occurrences, including repetitions."""
        return sum(len(term.factors) for term in self.terms)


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
class UranianSumDifferencePoint:
    """A sum A + B − R or an ordered difference R + A − B."""

    first: UranianFactor
    second: UranianFactor
    kind: _SumDifferenceKind
    reference_deg: float | int | Fraction = 0.0

    def __post_init__(self) -> None:
        if not isinstance(self.first, UranianFactor) or not isinstance(self.second, UranianFactor):
            raise ValueError("Uranian sum and difference operands must be UranianFactor instances")
        if self.kind not in ("sum", "difference"):
            raise ValueError("Uranian point kind must be sum or difference")
        _degrees(self.reference_deg, "Uranian point reference")

    def _longitude(self) -> Fraction:
        first = Fraction(self.first.longitude_deg)
        displacement = Fraction(self.second.longitude_deg) - Fraction(self.reference_deg)
        return (first + displacement if self.kind == "sum" else first - displacement) % _CIRCLE

    @property
    def longitude_deg(self) -> float:
        """Return the point's zodiacal longitude before dial folding."""
        return _display_longitude(self._longitude(), _CIRCLE)


@dataclass(frozen=True, slots=True)
class UranianSumDifferenceHit:
    """A sum or difference that meets the reference axis within the dial orb."""

    point: UranianSumDifferencePoint
    geometry: UranianLongitudeEvidence


@dataclass(frozen=True, slots=True)
class UranianSumDifferenceProfile:
    """Sum and difference equations with a supplied longitude, factor, or point."""

    axis_longitude_deg: float
    axis: UranianFactor | UranianSumDifferencePoint | None
    dial_deg: float
    orb_deg: float
    reference: _SumDifferenceReference
    hits: tuple[UranianSumDifferenceHit, ...]
    sources: tuple[str, str] = (_WITTE_EARTH, _WITTE_EQUATIONS)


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


def uranian_sum_difference_profile(
    axis: float | UranianFactor | UranianSumDifferencePoint,
    factors: Iterable[UranianFactor],
    *,
    dial_deg: float = 22.5,
    orb_deg: float = 1.0,
    reference: _SumDifferenceReference = "aries",
    node_name: str = "Mean Node",
) -> UranianSumDifferenceProfile:
    """Match full sums and ordered differences to a fixed axis on a Hamburg dial.

    The Aries reference uses 0° for every pair. Witte's 1922 Earth tables
    place the second factor on 0° Capricorn, 0° Cancer for the Moon, or
    0° Libra for the selected lunar node. A sum uses both orders when the
    references differ. A difference uses both orders for distinct factors.
    Self-pairs retain both occurrences. The exact dial orb is inclusive.
    Only the supplied factors generate candidates.
    """
    dial = _degrees(dial_deg, "Uranian dial")
    if dial not in _VALID_DIALS:
        raise ValueError("Uranian dial must be 360°, 90°, 45°, or 22.5°")
    orb = _degrees(orb_deg, "Uranian orb")
    if orb < 0:
        raise ValueError("Uranian orb must be nonnegative")
    if reference not in ("aries", "witte_earth"):
        raise ValueError("Uranian reference must be aries or witte_earth")
    if not isinstance(node_name, str) or not node_name.strip() or node_name.strip().casefold() == "moon":
        raise ValueError("Uranian node name must be nonempty and distinct from Moon")

    if isinstance(axis, UranianSumDifferencePoint):
        focus = axis._longitude()
    elif isinstance(axis, UranianFactor):
        focus = Fraction(axis.longitude_deg) % _CIRCLE
    else:
        focus = _degrees(axis, "Uranian axis") % _CIRCLE

    keys = set()
    indexed = []
    earth_origins = {"moon": 90, node_name.strip().casefold(): 180}
    for factor in factors:
        if not isinstance(factor, UranianFactor):
            raise ValueError("Uranian sum and difference operands must be UranianFactor instances")
        key = _factor_key(factor)
        if key in keys:
            raise ValueError(f"Duplicate Uranian factor {factor.name!r} in the {factor.layer} layer")
        keys.add(key)
        origin = earth_origins.get(key[1], 270) if reference == "witte_earth" else 0
        indexed.append((factor, origin))

    hits = []
    for (first, first_ref), (second, second_ref) in combinations_with_replacement(indexed, 2):
        points = [
            UranianSumDifferencePoint(first, second, "sum", second_ref),
            UranianSumDifferencePoint(first, second, "difference", second_ref),
        ]
        if first_ref != second_ref:
            points.append(UranianSumDifferencePoint(second, first, "sum", first_ref))
        if first is not second:
            points.append(UranianSumDifferencePoint(second, first, "difference", first_ref))
        for point in points:
            longitude = point._longitude()
            if abs(_signed_offset(longitude - focus, dial)) <= orb:
                hits.append(UranianSumDifferenceHit(point, _evidence(longitude, longitude, focus, dial)))

    axis_term = axis if isinstance(axis, (UranianFactor, UranianSumDifferencePoint)) else None
    return UranianSumDifferenceProfile(
        _display_longitude(focus, _CIRCLE), axis_term, float(dial), float(orb), reference, tuple(hits),
    )


def _midpoint_axis_match(longitude: Fraction, focus: Fraction, dial: Fraction) -> Fraction:
    """Use the nearer end of a distinct-factor midpoint on a full wheel."""
    if dial == _CIRCLE and abs(_signed_offset(longitude - focus, _CIRCLE)) > 90:
        return (longitude + 180) % _CIRCLE
    return longitude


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
            matched = _midpoint_axis_match(longitude, focus, dial) if count == 2 else longitude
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


def uranian_discover_axes(
    factors: Iterable[UranianFactor],
    *,
    pairs: Iterable[tuple[UranianFactor, UranianFactor]] | None = None,
    dial_deg: float = 90.0,
    orb_deg: float = 1.5,
    min_terms: int = 2,
) -> tuple[UranianDiscoveredAxis, ...]:
    """Find all maximal groups of half-sums sharing a common dial axis.

    Generate unordered pairs including A/A, or restrict discovery to supplied
    pairs. The same factor can occur in multiple terms and A/A retains both
    operands. A/B has two ends on the full wheel. A/A contributes the direct
    factor, as in the reference-axis profile.

    Each group fits in an enclosing arc no wider than twice the inclusive
    orb. The midpoint of its extreme terms gives the inferred axis, as in
    Witte's two-term example. This extends the midpoint rule to larger
    groups. Require the orb to be less than a quarter dial so the enclosing
    arc lies within an open semicircle. Report the axis in dial coordinates
    and keep each term's original ecliptic longitude alongside its match.
    """
    return _discover_axes(factors, pairs=pairs, dial_deg=dial_deg, orb_deg=orb_deg, min_terms=min_terms)


def _discover_axes(
    factors: Iterable[UranianFactor],
    *,
    pairs: Iterable[tuple[UranianFactor, UranianFactor]] | None,
    dial_deg: float,
    orb_deg: float,
    min_terms: int,
    exact_longitudes: Mapping[UranianFactor, Fraction] | None = None,
) -> tuple[UranianDiscoveredAxis, ...]:
    """Sweep the dial with optional exact coordinates behind display factors."""
    dial = _degrees(dial_deg, "Uranian dial")
    if dial not in _VALID_DIALS:
        raise ValueError("Uranian dial must be 360°, 90°, 45°, or 22.5°")
    orb = _degrees(orb_deg, "Uranian orb")
    span_limit = 2 * orb
    if not 0 <= span_limit < dial / 2:
        raise ValueError("discovery orb must be nonnegative and smaller than a quarter of the dial")
    if type(min_terms) is not int or min_terms < 2:
        raise ValueError("min_terms must be an integer of at least two")

    supplied = {}
    for factor in factors:
        if not isinstance(factor, UranianFactor):
            raise ValueError("axis discovery requires UranianFactor inputs")
        key = _factor_key(factor)
        if key in supplied:
            raise ValueError(f"Duplicate Uranian factor {factor.name!r} in the {factor.layer} layer")
        supplied[key] = factor
    longitudes = {key: Fraction(factor.longitude_deg) % _CIRCLE for key, factor in supplied.items()}

    if pairs is None:
        keys = combinations_with_replacement(sorted(supplied), 2)
    else:
        selected = set()
        for first, second in pairs:
            operands = []
            for factor in (first, second):
                if not isinstance(factor, UranianFactor):
                    raise ValueError("axis discovery pairs must contain UranianFactor operands")
                key = _factor_key(factor)
                if key not in supplied:
                    raise ValueError(f"Unknown Uranian operand {factor.name!r} in the {factor.layer} layer")
                if Fraction(factor.longitude_deg) % _CIRCLE != longitudes[key]:
                    raise ValueError(f"Uranian operand {factor.name!r} conflicts with its supplied longitude")
                operands.append(key)
            selected.add(tuple(sorted(operands)))
        keys = sorted(selected)

    if exact_longitudes:
        longitudes.update({_factor_key(factor): longitude for factor, longitude in exact_longitudes.items()})

    candidates = []
    for first, second in keys:
        longitude = _midpoint(longitudes[first], longitudes[second])
        operands = (supplied[first], supplied[second])
        candidates.append((longitude % dial, longitude, longitude, operands))
        if first != second and dial == _CIRCLE:
            opposite = (longitude + 180) % _CIRCLE
            candidates.append((opposite, longitude, opposite, operands))

    candidates.sort(key=lambda item: item[0])
    count = len(candidates)
    # Duplicate the ordered coordinates to sweep through the zero seam.
    # An open semicircle cannot include both ends of the same term.
    circular = candidates + [(phase + dial, lon, matched, ops) for phase, lon, matched, ops in candidates]
    end = 0
    discovered = []
    for start, (first_phase, _, _, _) in enumerate(candidates):
        while end < start + count and circular[end][0] - first_phase <= span_limit:
            end += 1
        if end - start < min_terms:
            continue
        last_phase = circular[end - 1][0]
        previous_phase = circular[start + count - 1][0] - dial
        if last_phase - previous_phase <= span_limit:
            continue
        axis = (first_phase + last_phase) / 2 % dial
        terms = tuple(
            UranianAxisTerm(ops, _evidence(lon, matched, axis, dial))
            for _, lon, matched, ops in circular[start:end]
        )
        discovered.append(UranianDiscoveredAxis(
            _display_longitude(axis, dial), float(dial), float(orb), float(last_phase - first_phase), terms,
        ))
    return tuple(sorted(discovered, key=lambda result: result.axis_deg))

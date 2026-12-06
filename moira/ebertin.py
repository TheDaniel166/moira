"""Reinhold Ebertin's natal K 2 cosmogram from supplied tropical positions.

The 360° zodiac, outer 90° ring and five principal aspect angles follow
Ebertin's worked examples in *Kosmopathie* (1981), pp. 112–115, and the
English *Combination of Stellar Influences*, Supplement (pp. 229–231).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from fractions import Fraction
from itertools import combinations
from math import nextafter
from numbers import Real

from .constants import Body
from .declination_aspects import DeclinationAspect, DeclinationEquatorPolicy, _find_declination_aspects
from .midpoints import _midpoint

__all__ = [
    "EbertinAspect", "EbertinCosmogram", "EbertinDeclinationMidpointContact",
    "EbertinMidpoint", "EbertinMidpointContact", "EbertinOrbPolicy", "EbertinPosition",
    "ebertin_cosmogram",
]

_METHOD = "https://www.astro.com/astrologie/hue150302_g.htm?lang=r&nhor=12"
_FEHLING = "https://www.imagomundi.biz/wp-content/uploads/2019/10/PPY9-Kosmopathie.pdf#page=138"
_NODES = (Body.TRUE_NODE, Body.MEAN_NODE, "North Node")
_ANGLES = (0, 45, 90, 135, 180)
_LONGITUDE_ORB_CEILING = Fraction(45, 2)


def _degrees(value: Real, label: str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{label} must be a finite number in degrees")
    try:
        numerator, denominator = Fraction(value).as_integer_ratio()
        # Fraction can retain fixed-width integral components from NumPy.
        exact = Fraction(int(numerator), int(denominator))
        float(exact)
    except (OverflowError, TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be a finite number in degrees") from exc
    return exact


def _display_longitude(value: Fraction, period: int) -> float:
    return min(float(value % period), nextafter(float(period), 0.0))


@dataclass(frozen=True, slots=True)
class EbertinOrbPolicy:
    """Closed degree limits for natal aspects, half-sums and declinations.

    The first two defaults use Ebertin's later one-degree aspect rule and
    the 1°30′ limit for precise midpoint work in the *Combination* supplement
    (p. 231). The declination default is Moira's general parallel orb and is
    also used for contacts on the companion declination scale.
    Each longitude limit must be less than half the 45° spacing between
    adjacent aspect angles, so their closed ranges cannot overlap.
    """

    aspect_orb_deg: float | Fraction = 1.0
    midpoint_orb_deg: float | Fraction = 1.5
    declination_orb_deg: float | Fraction = 1.0

    def __post_init__(self) -> None:
        for name in ("aspect_orb_deg", "midpoint_orb_deg", "declination_orb_deg"):
            limit = _degrees(getattr(self, name), name)
            if limit < 0:
                raise ValueError(f"{name} must be nonnegative")
            if name != "declination_orb_deg" and limit >= _LONGITUDE_ORB_CEILING:
                raise ValueError(f"{name} must be less than 22.5 degrees to avoid overlapping aspect ranges")


@dataclass(frozen=True, slots=True)
class EbertinPosition:
    """A factor's inner zodiac position, outer dial degree and signed declination."""

    name: str
    longitude_deg: float
    dial_90_deg: float
    declination_deg: float | None


@dataclass(frozen=True, slots=True)
class EbertinAspect:
    """An admitted aspect with its actual 360° separation and unsigned orb."""

    body1: str
    body2: str
    angle_deg: int
    separation_deg: float
    orb_deg: float


@dataclass(frozen=True, slots=True)
class EbertinMidpoint:
    """Half-sum axis from the original zodiac, with both endpoints preserved.

    ``longitude_deg`` is the short-arc endpoint. If the operands are antipodal,
    the numerically lower endpoint is reported first and neither is preferred.
    """

    body1: str
    body2: str
    longitude_deg: float
    opposite_longitude_deg: float
    dial_90_deg: float
    antipodal: bool


@dataclass(frozen=True, slots=True)
class EbertinMidpointContact:
    """A third factor on or in a hard aspect to a midpoint axis."""

    focus: str
    midpoint: EbertinMidpoint
    angle_deg: int
    separation_deg: float
    orb_deg: float

    @property
    def is_direct(self) -> bool:
        """Whether the third factor contacts either end of the axis itself."""
        return self.angle_deg in (0, 180)


@dataclass(frozen=True, slots=True)
class EbertinDeclinationMidpointContact:
    """A half-sum contact on the declination disc's shared north/south scale."""

    focus: str
    body1: str
    body2: str
    midpoint_magnitude_deg: float
    orb_deg: float


@dataclass(frozen=True, slots=True)
class EbertinCosmogram:
    """The K 2 chart data and natal contacts under the recorded orb policy.

    The inner ring is anchored at 0° Cancer at the top with increasing zodiac
    longitude counterclockwise. The outer ring has 0° at the same anchor and
    advances in the same direction. All positions are retained for plotting,
    including factors outside one another's orbs.
    The declination equator policy classifies two equatorial factors as
    parallel and pairs with only one equatorial factor as unclassified.
    """

    positions: tuple[EbertinPosition, ...]
    aspects: tuple[EbertinAspect, ...]
    midpoints: tuple[EbertinMidpoint, ...]
    midpoint_contacts: tuple[EbertinMidpointContact, ...]
    declination_aspects: tuple[DeclinationAspect, ...]
    declination_midpoint_contacts: tuple[EbertinDeclinationMidpointContact, ...]
    orb_policy: EbertinOrbPolicy
    node: str | None

    zodiac_top_deg: int = 90
    dial_top_deg: int = 0
    dial_size_deg: int = 90
    sources: tuple[str, str] = (_METHOD, _FEHLING)
    declination_equator_policy: DeclinationEquatorPolicy = field(
        init=False, default=DeclinationEquatorPolicy.PAIRED_EQUATORIAL_PARALLEL,
    )


def _hard_contact(
    first: Fraction, second: Fraction, angles: tuple[int, ...] = _ANGLES,
) -> tuple[int, Fraction, Fraction]:
    distance = abs(first - second)
    separation = min(distance, 360 - distance)
    angle = min(angles, key=lambda target: abs(separation - target))
    return angle, separation, abs(separation - angle)


def _factor_identity(name: str) -> str:
    """Identify the ascending lunar node independently of its selected convention."""
    return "Node" if name in _NODES else name


def _select_node(names: set[str], node: str | None) -> str | None:
    supplied = tuple(name for name in _NODES if name in names)
    if node is not None:
        if node not in supplied:
            raise ValueError("node must name a supplied True Node, Mean Node or North Node")
        return node
    if len(supplied) > 1:
        raise ValueError("choose the node explicitly when multiple node positions are supplied")
    return supplied[0] if supplied else None


def _cosmogram_longitudes(
    planet_longitudes: Mapping[str, Real], node: str | None,
) -> tuple[dict[str, Fraction], str | None]:
    if not isinstance(planet_longitudes, Mapping):
        raise ValueError("planet_longitudes must be a mapping")
    supplied = set(planet_longitudes)
    selected_node = _select_node(supplied, node)
    names = (*Body.ALL_PLANETS, "Asc", "MC", selected_node)
    longitudes = {
        name: _degrees(planet_longitudes[name], f"{name} longitude") % 360
        for name in names if name is not None and name in supplied
    }
    if not longitudes:
        raise ValueError("provide at least one cosmogram factor")
    return longitudes, selected_node


def _cosmogram_midpoint(
    body1: str, body2: str, first: Fraction, second: Fraction,
) -> tuple[Fraction, EbertinMidpoint]:
    middle = _midpoint(first, second)
    opposite = (middle + 180) % 360
    antipodal = abs(first - second) == 180
    if antipodal and opposite < middle:
        middle, opposite = opposite, middle
    return middle, EbertinMidpoint(
        body1, body2, _display_longitude(middle, 360), _display_longitude(opposite, 360),
        _display_longitude(middle, 90), antipodal,
    )


def _longitude_contacts(longitudes: Mapping[str, Fraction], policy: EbertinOrbPolicy) -> tuple[
    tuple[EbertinAspect, ...], tuple[EbertinMidpoint, ...], tuple[EbertinMidpointContact, ...],
]:
    aspects = []
    midpoints = []
    contacts = []
    aspect_limit = _degrees(policy.aspect_orb_deg, "aspect_orb_deg")
    midpoint_limit = _degrees(policy.midpoint_orb_deg, "midpoint_orb_deg")
    for (body1, first), (body2, second) in combinations(longitudes.items(), 2):
        angle, separation, orb = _hard_contact(first, second)
        if orb <= aspect_limit:
            aspects.append(EbertinAspect(body1, body2, angle, float(separation), float(orb)))

        middle, midpoint = _cosmogram_midpoint(body1, body2, first, second)
        midpoints.append(midpoint)
        for focus, longitude in longitudes.items():
            if focus in (body1, body2):
                continue
            angle, separation, orb = _hard_contact(middle, longitude)
            if orb <= midpoint_limit:
                contacts.append(EbertinMidpointContact(focus, midpoint, angle, float(separation), float(orb)))
    return tuple(aspects), tuple(midpoints), tuple(contacts)


def _declination_midpoint_contacts(
    declinations: Mapping[str, Fraction], limit: Fraction,
) -> tuple[EbertinDeclinationMidpointContact, ...]:
    magnitudes = {name: abs(value) for name, value in declinations.items()}
    contacts = []
    for (body1, first), (body2, second) in combinations(magnitudes.items(), 2):
        midpoint = (first + second) / 2
        for focus, value in magnitudes.items():
            if focus in (body1, body2):
                continue
            orb = abs(value - midpoint)
            if orb <= limit:
                contacts.append(EbertinDeclinationMidpointContact(focus, body1, body2, float(midpoint), float(orb)))
    return tuple(contacts)


def ebertin_cosmogram(
    planet_longitudes: Mapping[str, Real],
    *,
    orb_policy: EbertinOrbPolicy = EbertinOrbPolicy(),
    node: str | None = None,
    declinations: Mapping[str, Real] | None = None,
) -> EbertinCosmogram:
    """Build Ebertin's natal cosmogram from tropical longitudes in degrees.

    Supply the available Sun-through-Pluto factors, ``Asc``, ``MC`` and one
    ascending lunar node. Use ``node`` to select a key when a chart carries
    multiple node conventions. Use ``North Node`` for a historically supplied
    node with unspecified convention. Extra factors and house cusps are
    ignored. Optional declinations are signed equatorial degrees in a common
    frame, keyed by the same factor names. Missing values stay absent.

    Longitude contacts are classified on the full wheel before projection.
    Boundary admission uses unrounded inputs, including exact fractions for
    values transcribed from printed degrees and minutes. The declination disc
    shares one display scale for both hemispheres while preserving signs for
    parallels and contraparallels.
    """
    if not isinstance(orb_policy, EbertinOrbPolicy):
        raise ValueError("orb_policy must be an EbertinOrbPolicy")
    if not isinstance(planet_longitudes, Mapping):
        raise ValueError("planet_longitudes must be a mapping")
    if declinations is not None and not isinstance(declinations, Mapping):
        raise ValueError("declinations must be a mapping")
    longitudes, selected_node = _cosmogram_longitudes(planet_longitudes, node)
    return _cosmogram_from_longitudes(longitudes, orb_policy, selected_node, declinations)


def _cosmogram_from_longitudes(
    longitudes: Mapping[str, Fraction],
    orb_policy: EbertinOrbPolicy,
    selected_node: str | None,
    declinations: Mapping[str, Real] | None = None,
) -> EbertinCosmogram:
    """Build the natal result from one admitted set of exact longitudes."""
    supplied_declinations = {} if declinations is None else declinations
    signed = {
        name: _degrees(supplied_declinations[name], f"{name} declination")
        for name in longitudes if name in supplied_declinations
    }
    if any(abs(value) > 90 for value in signed.values()):
        raise ValueError("declinations must lie between -90 and +90 degrees")
    positions = tuple(
        EbertinPosition(
            name, _display_longitude(longitude, 360), _display_longitude(longitude, 90),
            float(signed[name]) if name in signed else None,
        )
        for name, longitude in longitudes.items()
    )
    aspects, midpoints, contacts = _longitude_contacts(longitudes, orb_policy)
    declination_limit = _degrees(orb_policy.declination_orb_deg, "declination_orb_deg")
    return EbertinCosmogram(
        positions, aspects, midpoints, contacts, tuple(_find_declination_aspects(signed, declination_limit)),
        _declination_midpoint_contacts(signed, declination_limit),
        orb_policy, selected_node,
    )

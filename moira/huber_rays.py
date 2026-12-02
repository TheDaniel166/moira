"""The eight chart-derived rays of Bruno and Louise Huber.

The calculation follows *La astrología y los siete rayos* (API Ediciones
España, 2007), pp. 74–80, 88–89, 94–97 and 111–113. Astro-Nex 1.2.3
corroborates the strict one-degree boundary and use of the True North Node.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from math import inf, nextafter
from numbers import Real
from typing import Literal

from .constants import SIGNS, Body

__all__ = [
    "HuberPersonalityRay", "HuberPointRay", "HuberRayAngle", "HuberSevenRays", "huber_seven_rays",
]

_SOURCE = (
    "https://www.astrologiaespecial.com/wp-content/uploads/2016/10/"
    "La_astrologia_y_los_siete_rayos-Huber.pdf#page=75"
)
_MODALITIES = ("cardinal", "fixed", "mutable")
_ELEMENTS = ("fire", "earth", "air", "water")
_MODALITY_RAYS = {"cardinal": 1, "mutable": 2, "fixed": 3}
_ELEMENT_RAYS = {"water": 4, "air": 5, "fire": 6, "earth": 7}
_MIXED_MODALITY_RAYS = {
    frozenset(("cardinal", "fixed")): 4,
    frozenset(("fixed", "mutable")): 5,
    frozenset(("mutable", "cardinal")): 6,
}
_PLANETS = (Body.SUN, Body.MOON, Body.SATURN, Body.URANUS, Body.NEPTUNE, Body.PLUTO)


@dataclass(frozen=True, slots=True)
class HuberRayAngle:
    """An angle's tropical sign, modality and distance to the nearest sign boundary."""

    longitude_deg: float
    sign: str
    modality: str
    sign_boundary_distance_deg: float


@dataclass(frozen=True, slots=True)
class HuberPersonalityRay:
    """Personality ray and the two axes that determine it."""

    ray: int
    basis: Literal["shared_modality", "mixed_modalities", "sign_boundary"]
    ascendant: HuberRayAngle
    midheaven: HuberRayAngle


@dataclass(frozen=True, slots=True)
class HuberPointRay:
    """A planet or node's ray, with the sign and quality used to assign it."""

    ray: int
    point: str
    longitude_deg: float
    sign: str
    basis: Literal["angular_sign_modality", "sign_element", "nodal_sign_modality"]
    quality: str
    matched_angles: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class HuberSevenRays:
    """Eight chart-derived assignments in the order used in the Hubers' examples."""

    personality: HuberPersonalityRay
    mental: HuberPointRay
    emotional: HuberPointRay
    physical: HuberPointRay
    uranus: HuberPointRay
    neptune: HuberPointRay
    pluto: HuberPointRay
    north_node: HuberPointRay
    source: str = _SOURCE

    @property
    def notation(self) -> str:
        """Format the assignments as personality, bodies, spiritual planets and node."""
        bodies = f"{self.mental.ray}{self.emotional.ray}{self.physical.ray}"
        spiritual = f"{self.uranus.ray}{self.neptune.ray}{self.pluto.ray}"
        return f"{self.personality.ray} {bodies} ({spiritual}) {self.north_node.ray}"


def _exact_longitude(value: float, point: str) -> Fraction:
    """Normalize the represented input before making discrete sign and cutoff decisions."""
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{point} longitude must be a finite number in degrees")
    try:
        return Fraction(value) % 360
    except (OverflowError, TypeError, ValueError) as exc:
        raise ValueError(f"{point} longitude must be a finite number in degrees") from exc


def _display_longitude(longitude: Fraction, sign: int) -> float:
    """Round a longitude for display without promoting it into the next sign."""
    return min(float(longitude), nextafter(30.0 * (sign + 1), -inf))


def _boundary_distance(longitude: Fraction, sign: int) -> Fraction:
    """Measure the shorter distance to the sign's two boundaries."""
    return min(longitude - 30 * sign, 30 * (sign + 1) - longitude)


def _personality_ray(ascendant: Fraction, midheaven: Fraction, asc_sign: int, mc_sign: int) -> HuberPersonalityRay:
    """Apply the sign-boundary override, then compare the two axis modalities."""
    asc_distance = _boundary_distance(ascendant, asc_sign)
    mc_distance = _boundary_distance(midheaven, mc_sign)
    asc_modality, mc_modality = _MODALITIES[asc_sign % 3], _MODALITIES[mc_sign % 3]
    if min(asc_distance, mc_distance) < 1:
        ray, basis = 7, "sign_boundary"
    elif asc_modality == mc_modality:
        ray, basis = _MODALITY_RAYS[asc_modality], "shared_modality"
    else:
        ray, basis = _MIXED_MODALITY_RAYS[frozenset((asc_modality, mc_modality))], "mixed_modalities"
    return HuberPersonalityRay(
        ray, basis,
        HuberRayAngle(_display_longitude(ascendant, asc_sign), SIGNS[asc_sign], asc_modality, float(asc_distance)),
        HuberRayAngle(_display_longitude(midheaven, mc_sign), SIGNS[mc_sign], mc_modality, float(mc_distance)),
    )


def _point_ray(point: str, longitude: float, angular_signs: tuple[tuple[str, int], ...]) -> HuberPointRay:
    """Assign a point's ray from its sign and, for planets, its angular matches."""
    exact = _exact_longitude(longitude, point)
    sign = exact // 30
    matches = tuple(angle for angle, angular_sign in angular_signs if sign == angular_sign)
    if point == Body.TRUE_NODE or matches:
        quality = _MODALITIES[sign % 3]
        ray = _MODALITY_RAYS[quality]
        basis = "nodal_sign_modality" if point == Body.TRUE_NODE else "angular_sign_modality"
    else:
        quality = _ELEMENTS[sign % 4]
        ray, basis = _ELEMENT_RAYS[quality], "sign_element"
    return HuberPointRay(ray, point, _display_longitude(exact, sign), SIGNS[sign], basis, quality, matches)


def huber_seven_rays(
    natal_ascendant_deg: float, natal_midheaven_deg: float, planet_longitudes: Mapping[str, float],
) -> HuberSevenRays:
    """Calculate the eight Huber rays from supplied tropical ecliptic longitudes.

    Supply the Ascendant, Midheaven, Sun, Moon, Saturn, Uranus, Neptune, Pluto
    and the True North Node. Opposite angles are derived from the two axes.
    An axis less than one degree from a sign boundary gives Personality Ray 7.
    The Soul Ray is a separate interpretive procedure in the source.
    """
    missing = [point for point in (*_PLANETS, Body.TRUE_NODE) if point not in planet_longitudes]
    if missing:
        raise ValueError(f"Huber Seven Rays requires longitudes for {', '.join(missing)}")
    ascendant = _exact_longitude(natal_ascendant_deg, "Ascendant")
    midheaven = _exact_longitude(natal_midheaven_deg, "Midheaven")
    asc_sign, mc_sign = ascendant // 30, midheaven // 30
    angular_signs = (
        ("Ascendant", asc_sign), ("Descendant", (asc_sign + 6) % 12),
        ("Midheaven", mc_sign), ("Imum Coeli", (mc_sign + 6) % 12),
    )
    return HuberSevenRays(
        _personality_ray(ascendant, midheaven, asc_sign, mc_sign),
        *(_point_ray(point, planet_longitudes[point], angular_signs) for point in _PLANETS),
        _point_ray(Body.TRUE_NODE, planet_longitudes[Body.TRUE_NODE], ()),
    )

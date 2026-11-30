"""Fixed zodiacal aspect and midpoint targets on the Sepharial grid.

Sepharial's Theory of Geodetic Equivalents anchors the tropical MC to
east geographic longitude. The signed phase angles from Ptolemy and the
midpoint axis from Witte supply targets for that grid. The inverse horizon
uses zero-ecliptic-latitude rays and the existing Geodetic forward witness.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from sys import float_info
from typing import Literal

from .aspect_angle_lines import (
    _ANGLES,
    _ASPECTS,
    Angle,
    Status,
    ZodiacalAngleGeometry,
    _equatorial_ray_terms,
    _horizon_arcs,
    _reading_pairs,
    _validate_aspect_angles,
    _zodiacal_angle_geometry,
    _zodiacal_latitude_exclusion,
    _zodiacal_reading_groups,
    _zodiacal_residual,
    _zodiacal_target_terms,
)
from .astrocartography import _direction_longitude
from .geodetic import _POLAR_REFUSAL_MARGIN_DEG, geodetic_geometry, geodetic_mc
from .geodetic_curves import GeodeticCurvePolicy, _geodetic_longitude_from_armc
from .geodetic_inputs import GeodeticBodySnapshot
from .midpoint_angle_lines import (
    ZodiacalMidpointEndpoint,
    _midpoint_angle_groups,
    _midpoint_endpoints,
    _midpoint_from_longitudes,
    _selection,
)

__all__ = [
    "GeodeticAngleReading", "GeodeticFixedAngleLocus", "GeodeticAspectLineSet",
    "GeodeticMidpointAxis", "GeodeticMidpointLineSet", "GeodeticAnglePoint",
    "geodetic_aspect_to_angle_lines", "geodetic_midpoint_to_angle_lines", "geodetic_angle_point_at",
]

_POINT_TOLERANCE_DEG = GeodeticCurvePolicy().round_trip_tolerance_deg
_PointStatus = Status | Literal["polar_refusal", "rising_branch_tie", "ill_conditioned", "forward_branch_mismatch"]


@dataclass(frozen=True, slots=True)
class GeodeticAngleReading:
    """One local angle target with its aspect sign or midpoint endpoint."""

    angle: Angle
    tropical_target_deg: float
    selected_target_deg: float
    signed_aspect_deg: int | None = None
    midpoint_endpoint: ZodiacalMidpointEndpoint | None = None


@dataclass(frozen=True, slots=True)
class GeodeticFixedAngleLocus:
    """An exact grid target, with complementary readings on one branch.

    The underlying ray uses zero GAST to express the local meridian as
    ARMC. The point solver converts ARMC to a geographic grid longitude.
    """

    body_ids: tuple[str, ...]
    ray: ZodiacalAngleGeometry
    readings: tuple[GeodeticAngleReading, ...]

    @property
    def latitude_intervals_deg(self) -> tuple[tuple[float, float], ...]:
        """Closed meridian domain or open horizon candidate intervals."""
        if self.ray.canonical_angle == "MC":
            return ((-90.0, 90.0),)
        limit = 90.0 - _POLAR_REFUSAL_MARGIN_DEG
        clipped = ((max(-limit, lo), min(limit, hi)) for lo, hi in self.ray.latitude_intervals_deg)
        return tuple((lo, hi) for lo, hi in clipped if lo < hi)


@dataclass(frozen=True, slots=True)
class GeodeticAspectLineSet:
    """Geodetic aspect loci for the available bodies in one fixed snapshot."""

    snapshot: GeodeticBodySnapshot
    obliquity_deg: float
    loci: tuple[GeodeticFixedAngleLocus, ...]


@dataclass(frozen=True, slots=True)
class GeodeticMidpointAxis:
    """The two endpoint identities, opposition status and Geodetic loci."""

    pair: tuple[str, str]
    status: Literal["oriented", "exact_opposition", "unavailable"]
    endpoints: tuple[ZodiacalMidpointEndpoint, ...]
    loci: tuple[GeodeticFixedAngleLocus, ...]


@dataclass(frozen=True, slots=True)
class GeodeticMidpointLineSet:
    """Geodetic midpoint axes for explicit pairs in one fixed snapshot."""

    snapshot: GeodeticBodySnapshot
    obliquity_deg: float
    axes: tuple[GeodeticMidpointAxis, ...]


@dataclass(frozen=True, slots=True)
class GeodeticAnglePoint:
    """A forward-checked geographic point or a domain diagnostic.

    Rising rate is d(sin altitude)/d(ARMC radians) for the canonical ASC.
    The opposite DSC ray has the negative of this rate.
    """

    latitude_deg: float
    longitude_deg: float | None
    status: _PointStatus
    residual_deg: float | None = None
    rising_rate: float | None = None


def _validate_grid(snapshot: GeodeticBodySnapshot, obliquity: float) -> None:
    if not isinstance(snapshot, GeodeticBodySnapshot):
        raise TypeError("snapshot must be GeodeticBodySnapshot")
    if not 22.0 <= obliquity <= 25.0:
        raise ValueError("obliquity must be in [22, 25]")


def _selected_target(terms: tuple[int, float], snapshot: GeodeticBodySnapshot) -> float:
    cardinal, offset = terms
    return geodetic_mc(_direction_longitude(cardinal, snapshot.ayanamsa_deg, shift=offset))


def geodetic_aspect_to_angle_lines(
    snapshot: GeodeticBodySnapshot,
    *,
    obliquity: float,
    aspects: Sequence[int] = _ASPECTS,
    angles: Sequence[Angle] = _ANGLES,
) -> GeodeticAspectLineSet:
    """Invert the signed sextile, square and trine targets of one snapshot.

    The body's tropical longitude determines the geometry. Signed offsets
    measure the local angle minus the body. A selected zodiac displacement
    affects the labels alone, and matching angle readings share a branch.
    """
    _validate_grid(snapshot, obliquity)
    _validate_aspect_angles(aspects, angles)
    loci = []
    for body in snapshot.positions:
        longitude = Fraction(body.tropical_longitude_deg)
        readings = _reading_pairs(body.body_id, 0.0, aspects, angles)
        for (canonical, offset), aliases in _zodiacal_reading_groups(readings).items():
            signed, terms, side = _zodiacal_target_terms(longitude + offset)
            ray = _zodiacal_angle_geometry(
                signed, canonical, 0.0, obliquity, longitude_terms_deg=terms, longitude_offset_sign=side,
            )
            targets = []
            for alias in aliases:
                value, parts, _ = _zodiacal_target_terms(longitude + alias.signed_offset_deg)
                targets.append(GeodeticAngleReading(
                    alias.angle, geodetic_mc(value), _selected_target(parts, snapshot), alias.signed_offset_deg,
                ))
            loci.append(GeodeticFixedAngleLocus((body.body_id,), ray, tuple(targets)))
    return GeodeticAspectLineSet(snapshot, obliquity, tuple(loci))


def geodetic_midpoint_to_angle_lines(
    snapshot: GeodeticBodySnapshot,
    pairs: Sequence[tuple[str, str]],
    *,
    obliquity: float,
    angles: Sequence[Angle] = _ANGLES,
) -> GeodeticMidpointLineSet:
    """Invert both rays of each explicit pair of bodies in one fixed snapshot.

    Pair names are canonical snapshot identities. Exact opposition produces
    two unoriented endpoints. A known source failure leaves its pair
    unavailable while unrelated pairs retain their lines.
    """
    _validate_grid(snapshot, obliquity)
    selected, angles = _selection(pairs, angles)
    longitudes = {body.body_id: Fraction(body.tropical_longitude_deg) for body in snapshot.positions}
    known = longitudes.keys() | {failure.body_id for failure in snapshot.failures}
    if missing := sorted({name for pair in selected for name in pair} - known):
        raise ValueError(f"pair identities absent from snapshot: {', '.join(missing)}")

    axes = []
    for first, second in selected:
        pair = (first, second)
        if first not in longitudes or second not in longitudes:
            axes.append(GeodeticMidpointAxis(pair, "unavailable", (), ()))
            continue
        midpoint, opposition = _midpoint_from_longitudes(longitudes[first], longitudes[second])
        endpoints = _midpoint_endpoints(midpoint, opposition)
        loci = []
        for canonical, target, aliases in _midpoint_angle_groups(endpoints, angles):
            ray = _zodiacal_angle_geometry(
                target.signed_longitude_deg, canonical, 0.0, obliquity,
                longitude_terms_deg=target.longitude_terms_deg, longitude_offset_sign=target.longitude_offset_sign,
            )
            readings = tuple(
                GeodeticAngleReading(
                    alias.angle, alias.endpoint.longitude_deg, _selected_target(alias.endpoint.longitude_terms_deg, snapshot),
                    midpoint_endpoint=alias.endpoint,
                )
                for alias in aliases
            )
            loci.append(GeodeticFixedAngleLocus(pair, ray, readings))
        axes.append(GeodeticMidpointAxis(pair, "exact_opposition" if opposition else "oriented", endpoints, tuple(loci)))
    return GeodeticMidpointLineSet(snapshot, obliquity, tuple(axes))


def _cardinal_terms(longitude: float) -> tuple[int, float]:
    cardinal = 90 * round(longitude / 90.0)
    return ((cardinal + 180) % 360 - 180), longitude - cardinal


def _horizon_grid_longitude(ray: ZodiacalAngleGeometry, latitude: float, day: float, night: float) -> float:
    """Invert the rising ARMC through the grid, retaining cardinal offsets."""
    ra_cardinal, ra_offset = ray.right_ascension_terms_deg or _cardinal_terms(ray.right_ascension_deg)
    if day <= 45.0:
        hour_cardinal, hour_offset = 0, -day
    elif night <= 45.0:
        hour_cardinal, hour_offset = -180, night
    else:
        # H = -90° + asin(-tan(latitude) tan(declination)). Keep the
        # offset separate so a small latitude still moves a solstice ray
        # across Greenwich when RA and the cardinal hour angle cancel.
        tangent = math.tan(math.radians(ray.declination_deg))
        phi = math.radians(latitude)
        hour_cardinal = -90
        if abs(phi) < float_info.min:
            hour_offset = -latitude * tangent
        else:
            hour_offset = math.degrees(math.asin(-math.tan(phi) * tangent))
    cardinal = (ra_cardinal + hour_cardinal + 180) % 360 - 180
    offset = math.fsum((ra_offset, hour_offset))
    angle = math.radians(offset)
    cos_eps = math.cos(math.radians(ray.obliquity_deg))
    if abs(angle) < float_info.min:
        geo_offset = offset * cos_eps if abs(cardinal) == 90 else offset / cos_eps
    elif abs(cardinal) == 90:
        geo_offset = math.degrees(math.atan2(math.sin(angle) * cos_eps, math.cos(angle)))
    else:
        geo_offset = _geodetic_longitude_from_armc(angle, cos_eps)
    return _direction_longitude(cardinal, 0.0, shift=geo_offset)


def _target_residual(ray: ZodiacalAngleGeometry, forward: float) -> float:
    cardinal, offset = ray.target_longitude_terms_deg or (ray.target_signed_ecliptic_longitude_deg, 0.0)
    return _direction_longitude(forward, cardinal, -offset)


def geodetic_angle_point_at(locus: GeodeticFixedAngleLocus, latitude_deg: float) -> GeodeticAnglePoint:
    """Evaluate a fixed branch against the forward tropical Geodetic angle.

    MC is the east longitude on this grid. On a horizon branch the
    rising hour angle fixes ARMC and its inverse gives the Geodetic MC.
    Forward checks use the geographic coordinate that will be returned.
    """
    if not -90.0 <= latitude_deg <= 90.0:
        raise ValueError("latitude_deg must lie in [-90, 90]")
    ray = locus.ray
    if ray.canonical_angle == "MC":
        longitude = ray.target_signed_ecliptic_longitude_deg
        residual = _target_residual(ray, geodetic_mc(longitude))
        return GeodeticAnglePoint(latitude_deg, longitude, "regular", residual)

    if abs(latitude_deg) >= 90.0 - _POLAR_REFUSAL_MARGIN_DEG:
        return GeodeticAnglePoint(latitude_deg, None, "polar_refusal")
    exclusion = _zodiacal_latitude_exclusion(ray, latitude_deg)
    if exclusion is not None:
        return GeodeticAnglePoint(latitude_deg, None, exclusion)
    status, arcs = _horizon_arcs(latitude_deg, ray.declination_deg)
    if arcs is None:
        # A rounded derived declination can put the computed horizon
        # exactly at grazing even when the true branch just clears it.
        if status == "horizon_tangent":
            status = "indeterminate_geometry"
        return GeodeticAnglePoint(latitude_deg, None, status)
    longitude = _horizon_grid_longitude(ray, latitude_deg, *arcs)
    point = _geodetic_horizon_point(ray, latitude_deg, longitude)
    if point.status not in ("forward_branch_mismatch", "rising_branch_tie"):
        return point

    # Test the adjacent representable longitudes when rounding straddles
    # a steep change in the forward angle. Every candidate gets both checks.
    west = math.nextafter(180.0 if longitude == -180.0 else longitude, -math.inf)
    east = _direction_longitude(math.nextafter(longitude, math.inf), 0.0)
    candidates = (_geodetic_horizon_point(ray, latitude_deg, candidate) for candidate in (west, east))
    valid = [candidate for candidate in candidates if candidate.longitude_deg is not None]
    if valid:
        return min(valid, key=lambda candidate: abs(candidate.residual_deg))
    return point


def _geodetic_horizon_point(
    ray: ZodiacalAngleGeometry, latitude_deg: float, longitude: float,
) -> GeodeticAnglePoint:
    witness = geodetic_geometry(longitude, latitude_deg, ray.obliquity_deg)
    if witness.asc_deg is None:
        return GeodeticAnglePoint(latitude_deg, None, witness.status)

    armc_terms, _ = _equatorial_ray_terms(_cardinal_terms(longitude), ray.obliquity_deg)
    residual = _zodiacal_residual(ray, latitude_deg, armc_terms[1], meridian_anchor_deg=armc_terms[0])
    if residual is None:
        return GeodeticAnglePoint(latitude_deg, None, "indeterminate_geometry")
    error = max((residual, _target_residual(ray, witness.asc_deg)), key=abs)
    if abs(error) > _POINT_TOLERANCE_DEG:
        return GeodeticAnglePoint(latitude_deg, None, "forward_branch_mismatch", error, witness.rising_rate)
    return GeodeticAnglePoint(latitude_deg, longitude, witness.status, residual, witness.rising_rate)

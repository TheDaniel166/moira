"""Exact spatial queries for fixed-direction geometric angular lines.

The sphere represents geodetic up directions, as in Moira's birth-moment
parans and Local Space alignment. In the body-relative longitude frame,
ERFA hd2ae gives the horizon plane from the up component and distinguishes
rising from setting by the sign of the east component. Culmination uses
the two halves of the meridian plane. All four branches are open semicircles.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from .astrocartography import _direction_longitude
from .coordinates import Vec3
from .local_space import (
    _geographic_coordinates,
    _latitude_sin_cos,
)
from .paran_contacts import _dot, _sincos_degrees

__all__ = [
    "FixedDirectionAngularLine",
    "AngularLinePoint",
    "NearestAngularLinePoint",
    "LocalSpaceAngularContact",
    "LocalSpaceAngularCrossings",
    "nearest_angular_line_point",
    "local_space_angular_crossings",
]

_Angle = Literal["MC", "IC", "ASC", "DSC"]
_Path = Literal["forward", "reverse", "both"]
_PathPosition = Literal["forward", "reverse", "origin", "antipode"]
_NearestStatus = Literal["nearest", "limiting_boundary", "all_points_tied", "undefined_line", "ill_conditioned"]
_CrossingStatus = Literal["resolved", "coincident", "undefined_line", "undefined_origin_bearing", "ill_conditioned"]
_ROUNDOFF = 8.0 * math.ulp(1.0)
_RESIDUAL_LIMIT_DEG = 1e-8
_POSITION_LIMIT_RAD = math.radians(1e-8)


@dataclass(frozen=True, slots=True)
class FixedDirectionAngularLine:
    """One body and one angle in a shared equatorial frame with matching GAST.

    All angular inputs are degrees. The body is a fixed direction for
    every site, including when the caller supplies the Moon's direction.
    The horizon is geometric and uses the center of the body.
    """

    body: str
    angle: _Angle
    right_ascension_deg: float
    declination_deg: float
    gast_deg: float

    def __post_init__(self) -> None:
        if not isinstance(self.body, str) or not self.body.strip():
            raise ValueError("body must be a nonempty string")
        if self.angle not in ("MC", "IC", "ASC", "DSC"):
            raise ValueError("angle must be MC, IC, ASC, or DSC")
        if not math.isfinite(self.right_ascension_deg) or not math.isfinite(self.gast_deg):
            raise ValueError("right ascension and GAST must be finite")
        if not math.isfinite(self.declination_deg) or abs(self.declination_deg) > 90.0:
            raise ValueError("declination must be finite and in [-90, 90]")


@dataclass(frozen=True, slots=True)
class AngularLinePoint:
    """Geodetic degrees, with east longitude in [-180, 180) or absent at a pole."""

    latitude_deg: float
    longitude_deg: float | None


@dataclass(frozen=True, slots=True)
class NearestAngularLinePoint:
    """An attained minimum, boundary infimum, tie, or unresolved query.

    Boundary points are excluded from the open angular branch. When every
    point is tied, the distance is attained but no individual point is chosen.
    """

    line: FixedDirectionAngularLine
    status: _NearestStatus
    angular_distance_deg: float | None
    distance_km: float | None
    closest_point: AngularLinePoint | None
    limiting_points: tuple[AngularLinePoint, ...]
    sphere_radius_km: float | None


@dataclass(frozen=True, slots=True)
class LocalSpaceAngularContact:
    """One isolated contact, with signed plane residuals in degrees.

    Distance is measured from the origin down the stated semicircle.
    At the two shared path endpoints the distance is zero or 180 degrees.
    """

    point: AngularLinePoint
    path_position: _PathPosition
    path_distance_deg: float
    path_distance_km: float | None
    angular_residual_deg: float
    local_space_residual_deg: float


@dataclass(frozen=True, slots=True)
class LocalSpaceAngularCrossings:
    """Isolated intersections and excluded angular endpoints.

    Coincidence describes the supporting planes. In that case
    `has_overlap` says whether the requested path contains an open
    interval of the angular branch. The finite point lists are empty.
    """

    line: FixedDirectionAngularLine
    origin: tuple[float, float]
    azimuth_deg: float
    path: _Path
    status: _CrossingStatus
    crossings: tuple[LocalSpaceAngularContact, ...]
    boundary_contacts: tuple[LocalSpaceAngularContact, ...]
    has_overlap: bool | None
    sphere_radius_km: float | None
    polar_reference_meridian_deg: float | None


@dataclass(frozen=True, slots=True)
class _Branch:
    """Orthonormal basis of the angular branch in the body meridian frame."""

    middle: Vec3
    endpoint: Vec3
    normal: Vec3


def _branch(line: FixedDirectionAngularLine) -> _Branch | None:
    sd, cd = _latitude_sin_cos(line.declination_deg)
    if cd == 0.0:
        # A celestial pole has no unique meridian and no rising/setting side.
        return None
    if line.angle in ("MC", "IC"):
        sign = 1.0 if line.angle == "MC" else -1.0
        return _Branch((sign, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, sign, 0.0))
    sign = -1.0 if line.angle == "ASC" else 1.0
    return _Branch((0.0, sign, 0.0), (-sd, 0.0, cd), (cd, 0.0, sd))


def _hour_angle_terms(
    line: FixedDirectionAngularLine, longitude: float, shift: float = 0.0,
) -> tuple[int, float]:
    # Reduce around a cardinal hour angle before rounding the difference.
    # A polar compass bearing can participate in this same cancellation.
    terms = (
        longitude,
        -math.remainder(line.right_ascension_deg, 360.0),
        math.remainder(line.gast_deg, 360.0),
        shift,
    )
    quadrant = round(math.fsum(terms) / 90.0)
    return quadrant % 4, math.fsum((*terms, -90.0 * quadrant))


def _hour_angle_sincos(quadrant: int, offset: float) -> tuple[float, float]:
    sine, cosine = _sincos_degrees(offset)
    return ((sine, cosine), (cosine, -sine), (-sine, -cosine), (-cosine, sine))[quadrant]


def _site(latitude: float, longitude: float, line: FixedDirectionAngularLine) -> Vec3:
    sh, ch = _hour_angle_sincos(*_hour_angle_terms(line, longitude))
    sp, cp = _latitude_sin_cos(latitude)
    return cp * ch, cp * sh, sp


def _angle_underflows(angle: float) -> bool:
    return angle != 0.0 and math.radians(angle) == 0.0


def _roundoff(terms: tuple[float, ...]) -> float:
    scale = math.fsum(map(abs, terms))
    # Subnormal components have fixed spacing. A relative error estimate
    # alone can round to zero even when their ratio is poorly determined.
    return max(_ROUNDOFF * scale, 8.0 * math.ulp(scale)) if scale else 0.0


def _from_terms(terms: tuple[float, ...]) -> float | None:
    """Use a sign only when cancellation leaves it resolved in binary64."""
    value = math.fsum(terms)
    error = _roundoff(terms)
    return None if error != 0.0 and abs(value) <= error else value


def _direction_resolved(a: float, b: float, a_error: float, b_error: float) -> bool:
    """Check ray direction as well as the signs used to select its branch."""
    return math.hypot(a_error, b_error) <= _POSITION_LIMIT_RAD * math.hypot(a, b)


def _project(
    latitude: float, longitude: float, line: FixedDirectionAngularLine, branch: _Branch,
) -> tuple[float, tuple[float, ...], tuple[float, ...]] | None:
    """Return the middle component and the endpoint and normal summands."""
    sp, cp = _latitude_sin_cos(latitude)
    sd, cd = branch.normal[2], branch.normal[0]
    if sp == 0.0 and latitude != 0.0:
        return None
    if branch.middle[1] != 0.0 and sd == 0.0 and line.declination_deg != 0.0:
        return None
    if cp == 0.0:
        # Longitude labels the compass at a pole. It has no effect on the site.
        return 0.0, (sp if branch.middle[0] else sp * cd,), (sp * sd,)

    quadrant, offset = _hour_angle_terms(line, longitude)
    if _angle_underflows(offset):
        return None
    sh, ch = _hour_angle_sincos(quadrant, offset)
    x, y = cp * ch, cp * sh
    if (x == 0.0 and ch != 0.0) or (y == 0.0 and sh != 0.0):
        return None
    if branch.middle[0] != 0.0:
        return branch.middle[0] * x, (sp,), (branch.normal[1] * y,)

    if quadrant % 2 == 0:
        # The meridian term avoids subtracting large products near the
        # body normal. Keep the hour-angle correction separate to detect
        # cancellation when it decides between opposite grazing endpoints.
        opposite = quadrant == 2
        declination_term = line.declination_deg if opposite else -line.declination_deg
        meridian_arc = latitude + declination_term
        sign = math.copysign(1.0, meridian_arc)
        if abs(meridian_arc) > 90.0:
            defect = math.fsum((latitude, declination_term, -sign * 180.0))
            north = -_sincos_degrees(defect)[0]
        else:
            north = _sincos_degrees(meridian_arc)[0]
        half_offset_sine = math.sin(math.radians(offset) / 2.0)
        cosine_defect = 2.0 * half_offset_sine**2
        north_correction = sd * cp * cosine_defect
        edge_terms = (north, -north_correction if opposite else north_correction)

        gap = math.fsum((90.0, -sign * latitude, -sign * declination_term))
        up = _sincos_degrees(gap)[0]
        up_correction = cd * cp * cosine_defect
        across_terms = (-up, up_correction) if opposite else (up, -up_correction)
    else:
        edge_terms = (-sd * x, cd * sp)
        across_terms = (cd * x, sd * sp)
    return branch.middle[1] * y, edge_terms, across_terms


def _point(vector: Vec3, line: FixedDirectionAngularLine) -> AngularLinePoint:
    x, y, z = vector
    horizontal = math.hypot(x, y)
    latitude = math.degrees(math.atan2(z, horizontal))
    if horizontal == 0.0:
        return AngularLinePoint(latitude, None)

    # Reduce relative longitude around a cardinal direction while the
    # smaller component is still available. Preserve it in the final sum.
    if abs(x) >= abs(y):
        quadrant = 0.0 if x > 0.0 else 180.0
        shift = math.degrees(math.atan(y / x))
    else:
        quadrant = 90.0 if y > 0.0 else -90.0
        shift = -math.degrees(math.atan(x / y))
    longitude = _direction_longitude(line.right_ascension_deg, line.gast_deg, quadrant, shift=shift)
    return AngularLinePoint(latitude, longitude)


def _branch_point(branch: _Branch, along: float, edge: float) -> Vec3:
    return tuple(a * along + b * edge for a, b in zip(branch.middle, branch.endpoint, strict=True))


def _boundary_point(sign: float, line: FixedDirectionAngularLine) -> AngularLinePoint:
    if line.angle in ("MC", "IC") or line.declination_deg == 0.0:
        return AngularLinePoint(sign * 90.0, None)
    latitude = sign * (90.0 - abs(line.declination_deg))
    offset = 180.0 if sign * line.declination_deg > 0.0 else 0.0
    return AngularLinePoint(latitude, _direction_longitude(line.right_ascension_deg, line.gast_deg, offset))


def _usable_point(point: AngularLinePoint, line: FixedDirectionAngularLine, branch: _Branch) -> bool:
    if point.longitude_deg is None or abs(point.latitude_deg) == 90.0:
        return False
    projection = _project(point.latitude_deg, point.longitude_deg, line, branch)
    if projection is None:
        return False
    along, edge_terms, across_terms = projection
    edge, across = math.fsum(edge_terms), math.fsum(across_terms)
    return along > 0.0 and abs(math.degrees(math.atan2(across, math.hypot(along, edge)))) <= _RESIDUAL_LIMIT_DEG


def _check_radius(radius: float | None) -> None:
    if radius is not None and (not math.isfinite(radius) or radius <= 0.0):
        raise ValueError("sphere_radius_km must be finite and positive")


def _kilometres(distance: float, radius: float | None) -> float | None:
    if radius is None:
        return None
    result = distance * radius
    if not math.isfinite(result):
        raise ValueError("sphere_radius_km gives an unrepresentable distance")
    return result


def nearest_angular_line_point(
    line: FixedDirectionAngularLine,
    site: tuple[float, float],
    *,
    sphere_radius_km: float | None = None,
) -> NearestAngularLinePoint:
    """Minimize spherical separation from a site to one open angular branch.

    Site coordinates are (geodetic latitude, east longitude) in degrees.
    The site projected onto the angular plane gives the full-circle foot.
    A foot on the complementary branch leaves one or both endpoints as
    limiting minimizers. Optional kilometres use the supplied sphere radius.
    """
    latitude, longitude = _geographic_coordinates(site, "site")
    _check_radius(sphere_radius_km)
    branch = _branch(line)
    if branch is None:
        return NearestAngularLinePoint(line, "undefined_line", None, None, None, (), sphere_radius_km)

    projection = _project(latitude, longitude, line, branch)
    if projection is None:
        return NearestAngularLinePoint(line, "ill_conditioned", None, None, None, (), sphere_radius_km)
    along, edge_terms, across_terms = projection
    edge, across = math.fsum(edge_terms), math.fsum(across_terms)
    edge_error = _roundoff(edge_terms)
    unresolved = (
        (along <= 0.0 and edge_error != 0.0 and abs(edge) <= edge_error)
        or (along > 0.0 and not _direction_resolved(along, edge, _roundoff((along,)), edge_error))
    )
    if unresolved:
        return NearestAngularLinePoint(line, "ill_conditioned", None, None, None, (), sphere_radius_km)
    closest = None
    limits = ()
    if along > 0.0:
        closest = _point(_branch_point(branch, along, edge), line)
        if not _usable_point(closest, line, branch):
            return NearestAngularLinePoint(line, "ill_conditioned", None, None, None, (), sphere_radius_km)
        distance = math.atan2(abs(across), math.hypot(along, edge))
        status = "nearest"
    elif along == edge == 0.0:
        distance = math.pi / 2.0
        status = "all_points_tied"
    else:
        signs = (-1.0, 1.0) if edge == 0.0 else (math.copysign(1.0, edge),)
        limits = tuple(_boundary_point(sign, line) for sign in signs)
        distance = math.atan2(math.hypot(along, across), abs(edge))
        status = "limiting_boundary"
    return NearestAngularLinePoint(
        line, status, math.degrees(distance), _kilometres(distance, sphere_radius_km),
        closest, limits, sphere_radius_km,
    )


def _path_coefficients(
    line: FixedDirectionAngularLine, branch: _Branch, north: Vec3, east: Vec3,
    sin_az: float, cos_az: float, azimuth: float, origin_across: float,
) -> tuple[float, float] | None:
    # The path pole is sin(az) * north - cos(az) * east. The endpoint
    # coefficient decides which antipode lies in the open angular branch.
    x_terms = (sin_az * north[0], -cos_az * east[0])
    z = sin_az * north[2]
    if z == 0.0 and sin_az != 0.0 and north[2] != 0.0:
        return None
    if branch.middle[0] != 0.0:
        a_terms = tuple(branch.middle[0] * value for value in x_terms)
        b_terms = (z,)
    else:
        a_terms = (branch.middle[1] * sin_az * north[1], -branch.middle[1] * cos_az * east[1])
        if east[0] == 0.0:
            # At H=0 or 180, b uses the same meridian term as altitude.
            b_terms = (sin_az * east[1] * origin_across,)
        elif north[1] == 0.0 and north[2] == 1.0 and abs(east[0]) == 1.0 and east[1] == 0.0:
            # At an equatorial origin a quarter turn from the meridian,
            # b is sin(az +/- dec).
            offset = east[0] * line.declination_deg
            b_terms = (_sincos_degrees(_direction_longitude(azimuth, -offset))[0],)
        else:
            b_terms = (
                branch.endpoint[0] * x_terms[0],
                branch.endpoint[0] * x_terms[1],
                branch.endpoint[2] * z,
            )

    b = _from_terms(b_terms)
    if b is None:
        return None
    if b == 0.0:
        # The roots are exactly the two excluded endpoints unless a also
        # vanishes. Only the distinction from coincidence matters here.
        a = _from_terms(a_terms)
        return None if a is None else (a, b)
    a = math.fsum(a_terms)
    # Close to plane coincidence a small plane residual can accompany a
    # large position error. Bound the change in the direction of (b, -a).
    if not _direction_resolved(a, b, _roundoff(a_terms), _roundoff(b_terms)):
        return None
    return a, b


def _contact(
    vector: Vec3,
    line: FixedDirectionAngularLine,
    branch: _Branch,
    origin_vector: Vec3,
    tangent: Vec3,
    path_normal: Vec3,
    origin_across_terms: tuple[float, ...],
    radius: float | None,
    *,
    boundary: bool,
) -> LocalSpaceAngularContact | None:
    point = _boundary_point(math.copysign(1.0, vector[2]), line) if boundary else _point(vector, line)
    if not boundary and not _usable_point(point, line, branch):
        return None
    cosine = _dot(vector, origin_vector)
    sine = _dot(vector, tangent)
    if abs(sine) <= _POSITION_LIMIT_RAD:
        # Position uncertainty can reverse the path side near an endpoint.
        # Use A cos(s) + B sin(s) = 0 to recover the sign from the origin's
        # forward residual before admitting a contact on either semicircle.
        origin_across = _from_terms(origin_across_terms)
        if origin_across is None:
            return None
        tangent_across = _dot(tangent, branch.normal)
        if origin_across == 0.0:
            sine = 0.0
        elif abs(tangent_across) > _ROUNDOFF:
            sine = -origin_across * cosine / tangent_across
        else:
            return None
    if sine == 0.0:
        position = "origin" if cosine > 0.0 else "antipode"
    else:
        position = "forward" if sine > 0.0 else "reverse"
    distance = math.atan2(abs(sine), cosine)
    reported = vector if point.longitude_deg is None else _site(point.latitude_deg, point.longitude_deg, line)
    angular = math.degrees(math.asin(max(-1.0, min(1.0, _dot(reported, branch.normal)))))
    local = math.degrees(math.asin(max(-1.0, min(1.0, _dot(reported, path_normal)))))
    if max(abs(angular), abs(local)) > _RESIDUAL_LIMIT_DEG:
        return None
    return LocalSpaceAngularContact(
        point, position, math.degrees(distance), _kilometres(distance, radius), angular, local,
    )


def local_space_angular_crossings(
    line: FixedDirectionAngularLine,
    origin: tuple[float, float],
    planetary_azimuth_deg: float,
    *,
    path: _Path = "both",
    sphere_radius_km: float | None = None,
    polar_reference_meridian_deg: float | None = None,
) -> LocalSpaceAngularCrossings:
    """Intersect a Local Space great circle with one fixed angular branch.

    Forward and reverse each span the closed origin-to-antipode semicircle.
    The path endpoints have no initial bearing of their own. Angular
    grazing and geographic poles are excluded from the angular branch and
    reported separately. A polar origin needs an explicit compass meridian.
    """
    latitude, longitude = _geographic_coordinates(origin, "origin")
    _check_radius(sphere_radius_km)
    if not math.isfinite(planetary_azimuth_deg):
        raise ValueError("planetary_azimuth_deg must be finite")
    if path not in ("forward", "reverse", "both"):
        raise ValueError("path must be forward, reverse, or both")
    azimuth = math.remainder(planetary_azimuth_deg, 360.0)
    polar = abs(latitude) == 90.0
    if polar_reference_meridian_deg is not None:
        if not polar or not math.isfinite(polar_reference_meridian_deg):
            raise ValueError("polar_reference_meridian_deg must be finite and used at a polar origin")
        longitude = math.remainder(polar_reference_meridian_deg, 360.0)
        polar_reference_meridian_deg = longitude

    def result(status, crossings=(), boundary_contacts=(), overlap=None):
        return LocalSpaceAngularCrossings(
            line, (latitude, longitude), azimuth, path, status, crossings,
            boundary_contacts, overlap, sphere_radius_km, polar_reference_meridian_deg,
        )

    branch = _branch(line)
    if branch is None:
        return result("undefined_line")
    if polar and polar_reference_meridian_deg is None:
        return result("undefined_origin_bearing")

    sp, cp = _latitude_sin_cos(latitude)
    projection = _project(latitude, longitude, line, branch)
    if projection is None:
        return result("ill_conditioned")
    origin_along, _, origin_across_terms = projection
    if polar:
        # In the limiting compass frame at the pole, the path is a
        # meridian. Combine the bearing with H in degrees before taking
        # sine and cosine so a true coincidence stays exact.
        phase, offset = _hour_angle_terms(line, longitude, shift=-sp * azimuth)
        if _angle_underflows(offset):
            return result("ill_conditioned")
        sh, ch = _hour_angle_sincos(phase, offset)
        origin_vector = (0.0, 0.0, sp)
        tangent = (-sp * ch, -sp * sh, 0.0)
        path_normal = (sh, -ch, 0.0)
        a, b = _dot(path_normal, branch.middle), _dot(path_normal, branch.endpoint)
        if b == 0.0 and sh != 0.0 and branch.endpoint[0] != 0.0:
            return result("ill_conditioned")
        if b != 0.0 and not _direction_resolved(a, b, _roundoff((a,)), _roundoff((b,))):
            return result("ill_conditioned")
    else:
        if _angle_underflows(azimuth):
            return result("ill_conditioned")
        sh, ch = _hour_angle_sincos(*_hour_angle_terms(line, longitude))
        origin_vector = (cp * ch, cp * sh, sp)
        north = (-sp * ch, -sp * sh, cp)
        east = (-sh, ch, 0.0)
        sa, ca = _sincos_degrees(azimuth)
        tangent = tuple(math.fsum((ca * n, sa * e)) for n, e in zip(north, east, strict=True))
        path_normal = tuple(math.fsum((sa * n, -ca * e)) for n, e in zip(north, east, strict=True))
        coefficients = _path_coefficients(line, branch, north, east, sa, ca, azimuth, math.fsum(origin_across_terms))
        if coefficients is None:
            return result("ill_conditioned")
        a, b = coefficients

    # In the angular plane x = middle*u + endpoint*v. The path plane
    # imposes a*u + b*v = 0 and the open branch requires u > 0.
    if a == b == 0.0:
        faces = _dot(tangent, branch.middle)
        overlap = path == "both" or origin_along != 0.0 or ((faces > 0.0) == (path == "forward"))
        return result("coincident", overlap=overlap)
    if b == 0.0:
        candidates = tuple(_branch_point(branch, 0.0, sign) for sign in (-1.0, 1.0))
    else:
        length = math.hypot(a, b)
        candidates = (_branch_point(branch, abs(b) / length, -math.copysign(1.0, b) * (a / length)),)

    contacts = []
    unresolved = False
    for candidate in candidates:
        contact = _contact(
            candidate, line, branch, origin_vector, tangent, path_normal,
            origin_across_terms, sphere_radius_km, boundary=b == 0.0,
        )
        if contact is None:
            unresolved = True
        elif path == "both" or contact.path_position in (path, "origin", "antipode"):
            contacts.append(contact)
    ordered = tuple(sorted(contacts, key=lambda contact: contact.path_distance_deg))
    status = "ill_conditioned" if unresolved else "resolved"
    if b == 0.0:
        return result(status, boundary_contacts=ordered)
    return result(status, crossings=ordered)

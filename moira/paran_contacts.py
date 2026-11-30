"""Birth-moment contacts of angular loci at a fixed astronomical epoch.

This is the spatial intersection of two angular loci at one epoch. The
birth-day event-time search lives in :mod:`moira.parans`.

The unknown is the observer's geodetic up direction in the true equator and
equinox of date. ERFA hd2ae supplies the governing horizon convention. For a
unit body direction s, up direction n and altitude h, sin(h) = s dot n.
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from itertools import combinations, product
from typing import Literal

from ._paran_lunar import _isolate_circle_roots, _lunar_horizon_branch
from .constants import Body
from .coordinates import Vec3, vec_add, vec_scale, vec_unit
from .geoutils import wrap_longitude_deg

__all__ = [
    "BirthMomentParanContact",
    "BirthMomentParanDiagnostic",
    "BirthMomentParanResult",
    "fixed_direction_paran_contacts",
    "finite_distance_moon_paran_contacts",
]

_Angle = Literal["ASC", "DSC", "MC", "IC", "horizon_tangent", "stationary_horizon"]
_LocusKind = Literal["horizon", "meridian"]
_DiagnosticKind = Literal[
    "coincident", "ill_conditioned", "polar_contact", "undefined_meridian",
    "lunar_interval_unresolved", "lunar_branch_unresolved",
]
_ROUNDOFF = 8.0 * math.ulp(1.0)


@dataclass(frozen=True, slots=True)
class BirthMomentParanContact:
    """Isolated contact, with east-positive geodetic coordinates in degrees.

    Each residual is in degrees. On a horizon it is altitude minus the
    adopted threshold, and on a meridian it is hour angle relative to the
    selected branch. The intersection sine measures how well separated the
    fixed locus tangents are. For a finite lunar horizon the arc bracket
    width bounds the uncertainty along the other body's fixed circle.
    """

    body1: str
    angle1: _Angle
    body2: str
    angle2: _Angle
    latitude_deg: float
    longitude_deg: float
    residual1_deg: float
    residual2_deg: float
    status: Literal["crossing", "tangent"]
    intersection_sine: float | None
    arc_bracket_width_deg: float | None = None


@dataclass(frozen=True, slots=True)
class BirthMomentParanDiagnostic:
    """A locus pair whose common set lacks a unique, resolved map point.

    For coincident loci the common circle belongs to the indicated families
    and can contain several angular branches. At a geographic pole only the
    latitude is meaningful. An ill-conditioned intersection was unresolved
    at binary64 precision. Unresolved lunar intervals retain their bracket
    in radians along the other body's angular circle.
    """

    body1: str
    locus1: _LocusKind
    body2: str
    locus2: _LocusKind
    status: _DiagnosticKind
    latitude_deg: float | None = None
    longitude_deg: float | None = None
    parameter_interval_rad: tuple[float, float] | None = None


@dataclass(frozen=True, slots=True)
class BirthMomentParanResult:
    """Contacts and diagnostics at one UT1 epoch in a declared horizon model."""

    jd_ut1: float
    gast_deg: float
    horizon_altitude_deg: float
    contacts: tuple[BirthMomentParanContact, ...]
    diagnostics: tuple[BirthMomentParanDiagnostic, ...]
    direction_model: Literal[
        "fixed_apparent_equatorial_of_date", "acg_finite_distance_moon"
    ] = "fixed_apparent_equatorial_of_date"

    @property
    def coverage_complete(self) -> bool:
        """Whether all angular loci were resolved or classified."""
        return all(row.status not in {
            "ill_conditioned", "lunar_interval_unresolved", "lunar_branch_unresolved",
        } for row in self.diagnostics)


@dataclass(frozen=True, slots=True)
class _Locus:
    """Plane normal and level for an angular locus on the up-vector sphere."""

    body: str
    kind: _LocusKind
    normal: Vec3 | None
    level: float
    declination_deg: float | None = None


def _dot(a: Vec3, b: Vec3) -> float:
    return math.fsum(x * y for x, y in zip(a, b, strict=True))


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _sincos_degrees(angle: float) -> tuple[float, float]:
    # Reduce before converting to radians so cardinal directions retain
    # exact zero components. Opposite cardinal directions then share a plane.
    reduced = math.remainder(angle, 360.0)
    quadrant = round(reduced / 90.0)
    local = math.radians(reduced - 90.0 * quadrant)
    sine, cosine = math.sin(local), math.cos(local)
    return ((sine, cosine), (cosine, -sine), (-sine, -cosine), (-cosine, sine))[quadrant % 4]


def _body_loci(body: str, ra_deg: float, dec_deg: float, level: float) -> tuple[_Locus, _Locus]:
    if not math.isfinite(ra_deg) or not math.isfinite(dec_deg) or abs(dec_deg) > 90.0:
        raise ValueError(f"{body}: RA must be finite and declination must lie in [-90, 90]")
    sin_ra, cos_ra = _sincos_degrees(ra_deg)
    sin_dec, cos_dec = _sincos_degrees(dec_deg)
    direction = (cos_dec * cos_ra, cos_dec * sin_ra, sin_dec)
    meridian = (-sin_ra, cos_ra, 0.0) if cos_dec != 0.0 else None
    return _Locus(body, "horizon", direction, level, dec_deg), _Locus(body, "meridian", meridian, 0.0)


def _diagnostic(
    first: _Locus, second: _Locus, status: _DiagnosticKind, latitude: float | None = None
) -> BirthMomentParanDiagnostic:
    return BirthMomentParanDiagnostic(first.body, first.kind, second.body, second.kind, status, latitude)


def _plane_intersections(
    a: Vec3, c: float, b: Vec3, d: float, horizon: float,
) -> tuple[tuple[Vec3, ...], Literal["coincident", "ill_conditioned"] | None]:
    if a == b:
        return (), "coincident" if c == d else None
    if a == vec_scale(b, -1.0):
        return (), "coincident" if c == -d else None
    axis = _cross(a, b)
    separation = math.hypot(*axis)
    if separation <= _ROUNDOFF:
        return (), "ill_conditioned"

    # In the orthonormal basis (u, w × u, w), the planes fix the first
    # two coordinates of the closest point p. The free coordinate along w
    # supplies the two sides of the line's intersection with the sphere.
    a_length = math.hypot(*a)
    u = vec_scale(a, 1.0 / a_length)
    w = vec_scale(axis, 1.0 / separation)
    v = _cross(w, u)
    along_u = c / a_length
    along_v = (d - _dot(b, u) * along_u) / _dot(b, v)
    p = vec_add(vec_scale(u, along_u), vec_scale(v, along_v))
    radius = math.hypot(*p)
    if radius > 2.0:
        return (), None

    # Cancellation in the plane solve grows inversely with the angle
    # between the normals. A narrow roundoff band may contain a tangent.
    tolerance = _ROUNDOFF / separation
    if radius > 1.0 + tolerance:
        return (), None
    if abs(radius - 1.0) <= tolerance:
        if tolerance > 4.0 * _ROUNDOFF:
            return (), "ill_conditioned"
        # Check the limiting altitude in angle units as well. Doubled
        # roots just inside or outside tangency can be indistinguishable
        # in the radius calculation while still having a distinct angle.
        if c == d:
            # For equal horizon levels the optimum is on the bisector.
            limit = math.atan2(math.hypot(*vec_add(a, b)), math.hypot(*vec_add(a, vec_scale(b, -1.0))))
        else:
            # For a horizon and meridian the optimum is the projection
            # of the horizon normal onto the meridian plane.
            limit = math.atan2(separation, abs(_dot(a, b)))
        if math.degrees(limit) != abs(horizon):
            return (), "ill_conditioned"
        return (vec_scale(p, 1.0 / radius),), None
    offset = vec_scale(w, math.sqrt((1.0 - radius) * (1.0 + radius)))
    return (vec_add(p, offset), vec_add(p, vec_scale(offset, -1.0))), None


def _branch(
    locus: _Locus, n: Vec3, horizontal: float, horizon: float,
) -> tuple[_Angle, float]:
    assert locus.normal is not None
    x, y, _ = locus.normal
    across = _dot(locus.normal, n)
    along = y * n[0] - x * n[1]
    if locus.kind == "meridian":
        angle: _Angle = "MC" if along > 0.0 else "IC"
        signed = across if angle == "MC" else -across
        return angle, math.degrees(math.atan2(signed, abs(along)))
    slope = along / horizontal
    if x == y == 0.0:
        angle = "stationary_horizon"
    elif abs(slope) <= _ROUNDOFF:
        angle = "horizon_tangent"
    else:
        angle = "ASC" if slope > 0.0 else "DSC"
    return angle, math.degrees(math.atan2(across, math.hypot(*_cross(locus.normal, n)))) - horizon


def _geographic(n: Vec3, gast: float) -> tuple[float, float]:
    latitude = math.degrees(math.atan2(n[2], math.hypot(n[0], n[1])))
    longitude = wrap_longitude_deg(math.degrees(math.atan2(n[1], n[0])) - gast)
    return latitude, longitude


def _fixed_locus_contacts(
    first: _Locus, second: _Locus, gast: float, horizon: float,
    contacts: list[BirthMomentParanContact], diagnostics: list[BirthMomentParanDiagnostic],
) -> None:
    if first.normal is None or second.normal is None:
        diagnostics.append(_diagnostic(first, second, "undefined_meridian"))
        return
    roots, issue = _plane_intersections(first.normal, first.level, second.normal, second.level, horizon)
    if issue is not None:
        diagnostics.append(_diagnostic(first, second, issue))
        return
    plane_axis = _cross(first.normal, second.normal)
    for n in roots:
        horizontal = math.hypot(n[0], n[1])
        if horizontal <= _ROUNDOFF:
            pole_sign = math.copysign(1.0, n[2])
            # At a geographic pole the altitude is signed declination.
            # Distinct angles can have the same rounded sine.
            exact_pole = all(
                locus.declination_deg is None or pole_sign * locus.declination_deg == horizon
                for locus in (first, second)
            )
            status = "polar_contact" if exact_pole else "ill_conditioned"
            diagnostics.append(_diagnostic(first, second, status, 90.0 * pole_sign if exact_pole else None))
            continue
        latitude, longitude = _geographic(n, gast)
        angle1, residual1 = _branch(first, n, horizontal, horizon)
        angle2, residual2 = _branch(second, n, horizontal, horizon)
        is_tangent = len(roots) == 1 or "horizon_tangent" in (angle1, angle2)
        # Project the two plane normals onto the tangent plane of the sphere.
        # Their determinant is n · (a × b); the projection lengths normalize it.
        divisor = math.hypot(*_cross(n, first.normal)) * math.hypot(*_cross(n, second.normal))
        if divisor == 0.0 or max(abs(residual1), abs(residual2)) > 1e-8:
            diagnostics.append(_diagnostic(first, second, "ill_conditioned"))
            continue
        intersection_sine = min(1.0, abs(_dot(n, plane_axis)) / divisor)
        contacts.append(BirthMomentParanContact(
            first.body, angle1, second.body, angle2,
            latitude, longitude, residual1, residual2,
            "tangent" if is_tangent else "crossing", intersection_sine,
        ))


def _input_loci(
    planet_ra_dec: Mapping[str, tuple[float, float]], jd_ut1: float, gast_deg: float, horizon_altitude_deg: float,
) -> tuple[float, list[tuple[_Locus, _Locus]]]:
    if not math.isfinite(jd_ut1) or not math.isfinite(gast_deg):
        raise ValueError("jd_ut1 and gast_deg must be finite")
    if not math.isfinite(horizon_altitude_deg) or abs(horizon_altitude_deg) >= 90.0:
        raise ValueError("horizon_altitude_deg must lie strictly between -90 and 90")
    if any(not isinstance(body, str) or not body.strip() for body in planet_ra_dec):
        raise ValueError("body identities must be nonempty strings")
    gast = gast_deg % 360.0
    level = math.sin(math.radians(horizon_altitude_deg))
    if 1.0 - abs(level) <= _ROUNDOFF:
        raise ValueError("horizon_altitude_deg is too close to a vertical direction")
    loci = [_body_loci(body, *planet_ra_dec[body], level) for body in sorted(planet_ra_dec)]
    return gast, loci


def fixed_direction_paran_contacts(
    planet_ra_dec: Mapping[str, tuple[float, float]],
    *,
    jd_ut1: float,
    gast_deg: float,
    horizon_altitude_deg: float = 0.0,
) -> BirthMomentParanResult:
    """Find all pairwise angular contacts of fixed apparent directions.

    Key the directions by distinct body identities, with (RA, declination)
    degrees in the true equator and equinox of date. Supply the common Julian
    day in UT1 and Greenwich apparent sidereal angle in degrees. The horizon
    is a geometric center-altitude threshold. Use -0.5667 degrees for the
    standard-refraction ACG convention.

    This direct calculation holds every supplied direction fixed, including
    any direction labelled Moon. It includes both horizon branches, both
    meridian branches, non-isolated sets, and numerical diagnostics. Output
    order is deterministic by body identity, independent of mapping order.
    """
    gast, loci = _input_loci(planet_ra_dec, jd_ut1, gast_deg, horizon_altitude_deg)
    contacts: list[BirthMomentParanContact] = []
    diagnostics: list[BirthMomentParanDiagnostic] = []
    for first_loci, second_loci in combinations(loci, 2):
        for first, second in product(first_loci, second_loci):
            _fixed_locus_contacts(first, second, gast, horizon_altitude_deg, contacts, diagnostics)
    return BirthMomentParanResult(
        jd_ut1, gast, horizon_altitude_deg, tuple(contacts), tuple(diagnostics)
    )


def _lunar_locus_contacts(
    first: _Locus,
    second: _Locus,
    vector: Vec3,
    jd_ut1: float,
    gast: float,
    horizon: float,
    contacts: list[BirthMomentParanContact],
    diagnostics: list[BirthMomentParanDiagnostic],
) -> None:
    from .astrocartography import _lunar_horizon_sightline

    moon_first = first.body == Body.MOON
    moon, fixed = (first, second) if moon_first else (second, first)
    if fixed.normal is None:
        diagnostics.append(_diagnostic(first, second, "undefined_meridian"))
        return
    axis = vec_unit(fixed.normal)
    level = fixed.level / math.hypot(*fixed.normal)
    center = vec_scale(axis, level)
    radius = math.sqrt((1.0 - level) * (1.0 + level))
    reference: Vec3 = (0.0, 0.0, 1.0) if abs(axis[2]) < 0.8 else (1.0, 0.0, 0.0)
    u = vec_unit(_cross(axis, reference))
    v = _cross(axis, u)

    def normal(phase: float) -> Vec3:
        return vec_add(center, vec_add(
            vec_scale(u, radius * math.cos(phase)),
            vec_scale(v, radius * math.sin(phase)),
        ))

    def moon_altitude_sine(n: Vec3, latitude: float, longitude: float) -> float:
        sightline = _lunar_horizon_sightline(vector, latitude, longitude, gast, jd_ut1)
        return _dot(n, sightline) / math.hypot(*sightline)

    def evaluate(phase: float) -> float:
        n = normal(phase)
        latitude, longitude = _geographic(n, gast)
        return moon_altitude_sine(n, latitude, longitude) - moon.level

    roots, unresolved = _isolate_circle_roots(evaluate)
    for box in unresolved:
        diagnostics.append(BirthMomentParanDiagnostic(
            first.body, first.kind, second.body, second.kind, "lunar_interval_unresolved",
            parameter_interval_rad=(box.start, box.end),
        ))
    for box in roots:
        n = normal(box.midpoint)
        horizontal = math.hypot(n[0], n[1])
        latitude, longitude = _geographic(n, gast)
        if horizontal <= _ROUNDOFF:
            # The bracket midpoint cannot establish pole ownership or a local branch.
            diagnostics.append(BirthMomentParanDiagnostic(
                first.body, first.kind, second.body, second.kind, "lunar_branch_unresolved",
                parameter_interval_rad=(box.start, box.end),
            ))
            continue
        # The midpoint is precise enough for the angular residual covenant.
        # Carry a coarser or unclassifiable bracket as a diagnostic.
        arc_width_deg = math.degrees(box.end - box.start)
        if arc_width_deg > 1e-6:
            diagnostics.append(BirthMomentParanDiagnostic(
                first.body, first.kind, second.body, second.kind, "lunar_interval_unresolved",
                latitude_deg=latitude, longitude_deg=longitude,
                parameter_interval_rad=(box.start, box.end),
            ))
            continue

        def east(offset: float) -> float:
            sine, cosine = math.sin(offset), math.cos(offset)
            rotated = (n[0] * cosine - n[1] * sine, n[0] * sine + n[1] * cosine, n[2])
            return moon_altitude_sine(rotated, latitude, wrap_longitude_deg(longitude + math.degrees(offset)))

        moon_angle = _lunar_horizon_branch(east)
        if moon_angle is None:
            diagnostics.append(BirthMomentParanDiagnostic(
                first.body, first.kind, second.body, second.kind, "lunar_branch_unresolved",
                latitude_deg=latitude, longitude_deg=longitude,
                parameter_interval_rad=(box.start, box.end),
            ))
            continue
        moon_residual = math.degrees(math.asin(east(0.0))) - horizon
        fixed_angle, fixed_residual = _branch(fixed, n, horizontal, horizon)
        if max(abs(moon_residual), abs(fixed_residual)) > 1e-8:
            diagnostics.append(_diagnostic(first, second, "ill_conditioned"))
            continue
        angle1, angle2 = (moon_angle, fixed_angle) if moon_first else (fixed_angle, moon_angle)
        residual1, residual2 = (moon_residual, fixed_residual) if moon_first else (fixed_residual, moon_residual)
        contacts.append(BirthMomentParanContact(
            first.body, angle1, second.body, angle2,
            latitude, longitude, residual1, residual2,
            "tangent" if fixed_angle == "horizon_tangent" else "crossing",
            None, arc_width_deg,
        ))


def finite_distance_moon_paran_contacts(
    planet_ra_dec: Mapping[str, tuple[float, float]],
    *,
    jd_ut1: float,
    gast_deg: float,
    horizon_altitude_deg: float = 0.0,
    reader=None,
) -> BirthMomentParanResult:
    """Find contacts in the ACG model with a finite-distance lunar horizon.

    Supply the same values as for fixed_direction_paran_contacts, including
    the canonical Moon key. The supplied directions define all meridians and
    the other horizons. Lunar horizon directions use the reader's apparent
    lunar vector, sea-level WGS-84 observer, epoch polar motion and diurnal
    aberration, as in acg_lines. Supply GAST for the same epoch and frame.

    Intervals with a possible lunar root or an unresolved angular branch
    are carried in the diagnostics. Coverage is complete only when there
    are no such intervals or other unresolved numerical outcomes.
    """
    from .planets import planet_at

    gast, loci = _input_loci(planet_ra_dec, jd_ut1, gast_deg, horizon_altitude_deg)
    if Body.MOON not in planet_ra_dec:
        raise ValueError(f"finite-distance geometry requires the {Body.MOON!r} direction")
    moon = planet_at(Body.MOON, jd_ut1, reader=reader, frame="cartesian")
    vector = (moon.x, moon.y, moon.z)
    distance = math.hypot(*vector)
    if not math.isfinite(distance) or distance < 250_000.0:
        raise ValueError("lunar vector is outside the distance domain of the contact solver")
    # On either search path ||n'|| and ||n''|| are <= 1. The WGS-84 station
    # is S normalize(S n), with axes in S and a fixed orthogonal frame
    # rotation. Its distance, speed and acceleration are bounded by 6379,
    # 6500 and 26000 km in radian parameter units. Normalizing the
    # Moon-minus-station vector gives bounds 0.027 and 0.110 on its
    # first and second derivatives at the minimum admitted lunar distance.
    # The aberration beta, beta' and beta'' are < 1.6e-6, 1.6e-6 and
    # 6.4e-6 respectively (earth angular velocity times station bounds/c).
    # Applying the relativistic aberration numerator and normalizing gives
    # conservative sightline derivative bounds 0.028 and 0.12. Consequently
    # |(n dot sightline_unit)''| <= 1 + 2*0.028 + 0.12 < 2 per radian squared.
    contacts: list[BirthMomentParanContact] = []
    diagnostics: list[BirthMomentParanDiagnostic] = []
    for first_loci, second_loci in combinations(loci, 2):
        for first, second in product(first_loci, second_loci):
            if any(locus.body == Body.MOON and locus.kind == "horizon" for locus in (first, second)):
                _lunar_locus_contacts(
                    first, second, vector, jd_ut1, gast, horizon_altitude_deg, contacts, diagnostics,
                )
            else:
                _fixed_locus_contacts(first, second, gast, horizon_altitude_deg, contacts, diagnostics)
    return BirthMomentParanResult(
        jd_ut1, gast, horizon_altitude_deg, tuple(contacts), tuple(diagnostics),
        "acg_finite_distance_moon",
    )

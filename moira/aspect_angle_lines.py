"""Exact celestial aspect-to-angle loci for a fixed apparent geocentric sky.

Zodiacal offsets follow Ptolemy, Tetrabiblos I.13 and I.24, and the signed
longitude arithmetic in Lilly, Christian Astrology III. Placidian mundane
offsets follow Primum Mobile, Cooper (1814), Canons XXVII and XXVIII.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from fractions import Fraction
from sys import float_info
from typing import Literal

from .astrocartography import _direction_longitude
from .coordinates import ecliptic_to_equatorial, normalize_degrees
from .primary_directions.placidus import _mundane_fraction_hour_angle
from .spk_reader import KernelReader

__all__ = [
    "AspectAngleReading", "AspectAngleLocus", "AspectAngleBoundary",
    "AspectAngleLineSet", "AspectAngleEpoch", "AspectAnglePoint", "AspectAngleSamples",
    "ZodiacalAngleGeometry",
    "zodiacal_aspect_to_angle_lines", "placidian_aspect_to_angle_lines",
    "aspect_to_angle_lines_at", "aspect_angle_point_at", "sample_aspect_angle_locus",
]

Angle = Literal["MC", "IC", "ASC", "DSC"]
Geometry = Literal["zodiacal", "placidian_mundane"]
Status = Literal[
    "regular", "geographic_pole", "celestial_pole", "ecliptic_pole",
    "horizon_tangent", "coincident_planes", "always_above", "always_below",
    "all_day_horizon", "indeterminate_geometry",
]

_ANGLES: tuple[Angle, ...] = ("MC", "IC", "ASC", "DSC")
_ASPECTS = (60, 90, 120)
_PHASE = {"MC": 0, "DSC": 90, "IC": 180, "ASC": -90}
_GEOMETRY_GUARD = 64.0 * math.ulp(1.0)
_RESIDUAL_TOLERANCE_DEG = 1e-8


@dataclass(frozen=True, slots=True)
class AspectAngleReading:
    """One aspect reading. The sign measures angle minus body in the selected model."""

    angle: Angle
    signed_offset_deg: int


@dataclass(frozen=True, slots=True)
class AspectAngleBoundary:
    """A limiting latitude or isolated undefined site, rounded if needed."""

    latitude_deg: float
    status: Status
    latitude_is_exact: bool = True


@dataclass(frozen=True, slots=True)
class ZodiacalAngleGeometry:
    """Shared meridian or horizon geometry for one zero-latitude zodiacal ray."""

    gast_deg: float
    right_ascension_deg: float
    declination_deg: float
    canonical_angle: Literal["MC", "ASC"]
    target_ecliptic_longitude_deg: float
    target_signed_ecliptic_longitude_deg: float
    obliquity_deg: float
    latitude_intervals_deg: tuple[tuple[float, float], ...]
    boundaries: tuple[AspectAngleBoundary, ...]
    target_longitude_terms_deg: tuple[int, float] | None = None
    right_ascension_terms_deg: tuple[int, float] | None = None


@dataclass(frozen=True, slots=True)
class AspectAngleLocus:
    """One exact branch with the readings it carries and its limiting latitudes.

    In zodiacal mode the RA and declination describe the target degree and
    the canonical angle is MC or ASC. In Placidian mode they describe the
    actual body and the target is its normalized quadrant phase in degrees.
    Latitude intervals are open, with outward-rounded grazing limits when
    needed. Both zodiacal target representations are in degrees. The signed
    target retains offsets that the [0, 360) representation cannot express.
    """

    body: str
    geometry: Geometry
    gast_deg: float
    right_ascension_deg: float
    declination_deg: float
    readings: tuple[AspectAngleReading, ...]
    latitude_intervals_deg: tuple[tuple[float, float], ...]
    boundaries: tuple[AspectAngleBoundary, ...]
    canonical_angle: Literal["MC", "ASC"] | None = None
    target_ecliptic_longitude_deg: float | None = None
    target_signed_ecliptic_longitude_deg: float | None = None
    obliquity_deg: float | None = None
    target_mundane_phase_deg: float | None = None


@dataclass(frozen=True, slots=True)
class AspectAngleEpoch:
    """UT1 and TT in Julian days and the source of the fixed apparent direction."""

    jd_ut1: float
    jd_tt: float
    ephemeris: str
    lunar_ephemeris: str | None


@dataclass(frozen=True, slots=True)
class AspectAngleLineSet:
    """Geographic loci for one body in the true equator and equinox of date."""

    body: str
    geometry: Geometry
    gast_deg: float
    loci: tuple[AspectAngleLocus, ...]
    source_status: Status = "regular"
    epoch: AspectAngleEpoch | None = None


@dataclass(frozen=True, slots=True)
class AspectAnglePoint:
    """A forward-checked point or the reason its longitude is undefined.

    Longitude and residual are in degrees. Semi-arcs are reported in degrees
    of hour angle where evaluated.
    """

    latitude_deg: float
    longitude_deg: float | None
    status: Status
    residual_deg: float | None = None
    day_semi_arc_deg: float | None = None
    night_semi_arc_deg: float | None = None


@dataclass(frozen=True, slots=True)
class AspectAngleSamples:
    """Continuous sampled runs with unwrapped east longitudes.

    Gaps denote evaluated latitudes without a reliable longitude. Completeness
    refers to the requested sampling policy and work limit. Evaluations
    count distinct latitude solves. The source locus describes the exact
    geometry and its excluded boundaries.
    """

    locus: AspectAngleLocus
    runs: tuple[tuple[AspectAnglePoint, ...], ...]
    gaps: tuple[AspectAnglePoint, ...]
    evaluations: int
    complete: bool


def _reading_pairs(body, gast_deg, aspects, angles):
    if not isinstance(body, str) or not body.strip():
        raise ValueError("body must be a nonempty identity")
    if not math.isfinite(gast_deg):
        raise ValueError("gast_deg must be finite")
    _validate_aspect_angles(aspects, angles)
    return (
        AspectAngleReading(angle, sign * aspect)
        for angle in _ANGLES if angle in angles
        for aspect in _ASPECTS if aspect in aspects
        for sign in (-1, 1)
    )


def _validate_aspect_angles(aspects: Sequence[int], angles: Sequence[Angle]) -> None:
    if not aspects or len(set(aspects)) != len(aspects) or any(a not in _ASPECTS for a in aspects):
        raise ValueError("aspects must select distinct values from 60, 90, and 120")
    if not angles or len(set(angles)) != len(angles) or any(a not in _ANGLES for a in angles):
        raise ValueError("angles must select distinct members of MC, IC, ASC, and DSC")


def _zodiacal_target_terms(value: Fraction) -> tuple[float, tuple[int, float], int]:
    """Round a target while keeping its exact side of the adjacent cardinal."""
    value %= 360
    signed = float((value + 180) % 360 - 180)
    quadrant = round(value / 90)
    cardinal = (90 * quadrant + 180) % 360 - 180
    offset = value - 90 * quadrant
    return (-180.0 if signed == 180.0 else signed), (cardinal, float(offset)), (offset > 0) - (offset < 0)


def _zodiacal_reading_groups(readings: Iterable[AspectAngleReading]):
    """Group complementary readings by canonical angle and exact offset."""
    groups = {}
    for reading in readings:
        meridian = reading.angle in ("MC", "IC")
        opposite = reading.angle in ("IC", "DSC")
        offset = (reading.signed_offset_deg + (180 if opposite else 0)) % 360
        groups.setdefault(("MC" if meridian else "ASC", offset), []).append(reading)
    return groups


def _zodiac_target_longitude(longitude: float, offset: float) -> float:
    return _direction_longitude(longitude, 0.0, offset)


def _latitude_domain(declination, *, meridian=False, coincident_latitudes=(), obliquity=None):
    if meridian:
        return ((-90.0, 90.0),), (
            AspectAngleBoundary(-90.0, "geographic_pole"), AspectAngleBoundary(90.0, "geographic_pole"),
        )
    rounded_limit = 90.0 - abs(declination)
    margin = math.fsum((90.0, -rounded_limit, -abs(declination)))
    # Open intervals must include the rounded latitude when the true
    # boundary lies between it and the next float toward the pole.
    limit = math.nextafter(rounded_limit, math.inf) if margin > 0.0 else rounded_limit
    cuts = sorted(lat for lat in coincident_latitudes if abs(lat) < limit)
    ends = (-limit, *cuts, limit)
    boundaries = []
    for latitude in sorted({-rounded_limit, rounded_limit, *cuts}):
        if abs(latitude) == 90.0 and declination == 0.0:
            status, exact = "all_day_horizon", True
        elif latitude in coincident_latitudes:
            status = "coincident_planes"
            exact = math.fsum((90.0, -abs(latitude), -obliquity)) == 0.0
        else:
            status, exact = "horizon_tangent", margin == 0.0
        boundaries.append(AspectAngleBoundary(latitude, status, exact))
    return tuple(zip(ends, ends[1:])), tuple(boundaries)


def zodiacal_aspect_to_angle_lines(
    body: str,
    ecliptic_longitude_deg: float,
    gast_deg: float,
    *,
    obliquity_deg: float,
    aspects: Sequence[int] = _ASPECTS,
    angles: Sequence[Angle] = _ANGLES,
) -> AspectAngleLineSet:
    """Find geographic loci of exact zodiacal aspects to the local four angles.

    Supply the body's defined apparent tropical longitude and matching true
    obliquity and GAST. Each signed target lies at zero ecliptic latitude.
    Complementary readings share the geometry of one canonical MC or ASC.
    """
    readings = tuple(_reading_pairs(body, gast_deg, aspects, angles))
    if not math.isfinite(ecliptic_longitude_deg):
        raise ValueError("ecliptic_longitude_deg must be finite")
    if not math.isfinite(obliquity_deg) or not 0.0 < obliquity_deg < 90.0:
        raise ValueError("obliquity_deg must be in (0, 90)")
    loci = []
    for (angle, offset), aliases in _zodiacal_reading_groups(readings).items():
        ray = _zodiacal_angle_geometry(
            _zodiac_target_longitude(ecliptic_longitude_deg, offset), angle, gast_deg, obliquity_deg,
        )
        loci.append(AspectAngleLocus(
            body, "zodiacal", gast_deg, ray.right_ascension_deg, ray.declination_deg, tuple(aliases),
            ray.latitude_intervals_deg, ray.boundaries, canonical_angle=angle,
            target_ecliptic_longitude_deg=ray.target_ecliptic_longitude_deg,
            target_signed_ecliptic_longitude_deg=ray.target_signed_ecliptic_longitude_deg,
            obliquity_deg=obliquity_deg,
        ))
    return AspectAngleLineSet(body, "zodiacal", gast_deg, tuple(loci))


def _equatorial_ray_terms(
    longitude_terms: tuple[int, float], obliquity: float,
) -> tuple[tuple[int, float], float]:
    """Rotate a zodiacal ray while retaining offsets from cardinal angles."""
    cardinal, offset = longitude_terms
    tilt_cos = math.sin(math.radians(90.0 - obliquity))
    tilt_sin = math.sin(math.radians(obliquity))
    angle = math.radians(offset)
    if abs(angle) < float_info.min:
        # Higher powers of this angle are beyond binary64 resolution.
        # Work in degrees so subnormal radians do not erase the offset.
        if abs(cardinal) == 90:
            return (cardinal, offset / tilt_cos), math.copysign(obliquity, cardinal)
        z_offset = tilt_sin * (offset if cardinal == 0 else -offset)
        return (cardinal, tilt_cos * offset), z_offset
    sine, cosine = math.sin(angle), math.cos(angle)
    if abs(cardinal) == 90:
        ra_offset = math.degrees(math.atan2(sine, tilt_cos * cosine))
        z = math.copysign(tilt_sin * cosine, cardinal)
        horizontal = math.hypot(sine, tilt_cos * cosine)
    else:
        ra_offset = math.degrees(math.atan2(tilt_cos * sine, cosine))
        z = tilt_sin * sine if cardinal == 0 else -tilt_sin * sine
        horizontal = math.hypot(cosine, tilt_cos * sine)
    dec = math.degrees(math.atan2(z, horizontal))
    return (cardinal, ra_offset), math.copysign(min(obliquity, abs(dec)), dec)


def _zodiacal_angle_geometry(
    signed_target: float, angle: Literal["MC", "ASC"], gast_deg: float, obliquity_deg: float,
    *, longitude_terms_deg: tuple[int, float] | None = None, longitude_offset_sign: int = 0,
) -> ZodiacalAngleGeometry:
    target = normalize_degrees(signed_target)
    ra_terms = None
    rounded_solstice = False
    if longitude_terms_deg is None:
        # Reflect the positive ecliptic branch so the standard rotation
        # cannot round a small negative RA to the [0, 360) seam.
        ra, dec = ecliptic_to_equatorial(abs(signed_target), 0.0, obliquity_deg)
        if signed_target < 0.0:
            ra, dec = -ra, -dec
        if abs(signed_target) in (0.0, 90.0, 180.0):
            ra = signed_target
            dec = math.copysign(obliquity_deg, signed_target) if abs(signed_target) == 90.0 else 0.0
        east_component_sign = 90.0 - abs(signed_target)
    else:
        ra_terms, dec = _equatorial_ray_terms(longitude_terms_deg, obliquity_deg)
        ra = _direction_longitude(ra_terms[0], 0.0, ra_terms[1])
        cardinal, _ = longitude_terms_deg
        if abs(cardinal) == 90:
            east_component_sign = -longitude_offset_sign if cardinal == 90 else longitude_offset_sign
            rounded_solstice = longitude_offset_sign != 0 and abs(dec) == obliquity_deg
        else:
            east_component_sign = 1.0 if cardinal == 0 else -1.0

    # At the northern ecliptic-pole zenith the local east vector is +X.
    # At the southern pole it is -X. Solstitial rays graze at both sites.
    critical = 90.0 - obliquity_deg
    if east_component_sign == 0.0:
        coincident = (-critical, critical)
    else:
        coincident = (critical,) if east_component_sign > 0.0 else (-critical,)
    domains, boundaries = _latitude_domain(
        dec, meridian=angle == "MC", coincident_latitudes=coincident, obliquity=obliquity_deg,
    )
    if angle == "ASC" and rounded_solstice:
        # The true grazing limit is poleward of the critical latitude.
        # Rounded declination can otherwise claim exact tangency there.
        boundaries = tuple(
            replace(boundary, status="indeterminate_geometry", latitude_is_exact=False)
            if boundary.status == "horizon_tangent" else boundary
            for boundary in boundaries
        )
    return ZodiacalAngleGeometry(
        gast_deg, ra, dec, angle, target, signed_target, obliquity_deg, domains, boundaries,
        longitude_terms_deg, ra_terms,
    )

def placidian_aspect_to_angle_lines(
    body: str,
    right_ascension_deg: float,
    declination_deg: float,
    gast_deg: float,
    *,
    aspects: Sequence[int] = _ASPECTS,
    angles: Sequence[Angle] = _ANGLES,
) -> AspectAngleLineSet:
    """Find exact Placidian aspects using a fixed geocentric equatorial direction.

    Phase is measured westward from upper culmination in four 90-degree
    quadrants. A latitude requires distinct rising and setting events.
    Exact celestial-pole directions have undefined phase and return a
    source diagnostic.
    """
    readings = tuple(_reading_pairs(body, gast_deg, aspects, angles))
    if not math.isfinite(right_ascension_deg) or not -90.0 <= declination_deg <= 90.0:
        raise ValueError("right ascension must be finite and declination in [-90, 90]")
    if abs(declination_deg) == 90.0:
        return AspectAngleLineSet(body, "placidian_mundane", gast_deg, (), "celestial_pole")
    groups = {}
    for reading in readings:
        phase = (_PHASE[reading.angle] - reading.signed_offset_deg + 180) % 360 - 180
        groups.setdefault(phase, []).append(reading)
    domains, boundaries = _latitude_domain(declination_deg)
    loci = tuple(
        AspectAngleLocus(
            body, "placidian_mundane", gast_deg, right_ascension_deg, declination_deg, tuple(aliases),
            domains, boundaries, target_mundane_phase_deg=phase,
        )
        for phase, aliases in groups.items()
    )
    return AspectAngleLineSet(body, "placidian_mundane", gast_deg, loci)


def _horizon_arcs(latitude: float, declination: float) -> tuple[Status, tuple[float, float] | None]:
    """Return a classified horizon and separate, stable day and night semi-arcs."""
    p, d = abs(latitude), abs(declination)
    same_hemisphere = (latitude > 0.0) == (declination > 0.0)
    if p == 90.0:
        return ("all_day_horizon" if d == 0.0 else "geographic_pole"), None
    margin = math.fsum((90.0, -p, -d))
    if margin < 0.0:
        return ("always_above" if same_hemisphere else "always_below"), None
    if margin == 0.0:
        return "horizon_tangent", None
    if p == 0.0 or d == 0.0:
        return "regular", (90.0, 90.0)
    # The altitude sines at upper and lower culmination are A+B and A-B.
    # Compute their magnitudes by complementary angles before forming the
    # half-angle tangent. This preserves both arcs next to grazing.
    wide = math.fsum((90.0, -max(p, d), min(p, d)))
    small, large = (math.sqrt(math.sin(math.radians(x))) for x in (margin, wide))
    above, below = (large, small) if same_hemisphere else (small, large)
    day = 2.0 * math.degrees(math.atan2(above, below))
    night = 2.0 * math.degrees(math.atan2(below, above))
    return "regular", (day, night)


def _zodiacal_residual(
    locus: AspectAngleLocus | ZodiacalAngleGeometry, latitude: float, longitude: float,
    *, meridian_anchor_deg: float | None = None,
) -> float | None:
    anchor = locus.gast_deg if meridian_anchor_deg is None else meridian_anchor_deg
    theta = _direction_longitude(anchor, 0.0, longitude)
    eps = locus.obliquity_deg
    cos_eps = math.sin(math.radians(90.0 - eps))
    if locus.canonical_angle == "MC":
        angle = math.radians(theta)
        longitude_at_angle = math.atan2(math.sin(angle), math.cos(angle) * cos_eps)
    else:
        # Project local up on the ecliptic plane, measuring the sidereal
        # angle from the nearer meridian that can make the planes coincide.
        side = math.copysign(1.0, theta)
        offset = math.radians(_direction_longitude(anchor, side * 90.0, longitude))
        sin_theta = side * math.cos(offset)
        cos_theta = -side * math.sin(offset)
        cos_phi = math.sin(math.radians(90.0 - abs(latitude)))
        x = cos_phi * cos_theta
        # y = cos(phi) sin(theta) cos(eps) + sin(phi) sin(eps). Expand
        # cos(offset) - 1 by its half angle and combine the latitude and
        # obliquity before radians conversion to preserve the small terms.
        angle_sign = math.copysign(1.0, latitude - side * eps)
        pole_offset = math.fsum((90.0, -angle_sign * latitude, angle_sign * side * eps))
        y = side * (math.sin(math.radians(pole_offset))
                    - 2.0 * cos_phi * cos_eps * math.sin(offset / 2.0)**2)
        length = math.hypot(x, y)
        if length <= _GEOMETRY_GUARD:
            return None
        east = y * sin_theta + x * cos_theta * cos_eps
        if abs(east) <= _GEOMETRY_GUARD * length:
            return None
        longitude_at_angle = math.atan2(x, -y) if east > 0.0 else math.atan2(-x, y)
    if isinstance(locus, ZodiacalAngleGeometry) and locus.target_longitude_terms_deg is not None:
        cardinal, offset = locus.target_longitude_terms_deg
        return _direction_longitude(math.degrees(longitude_at_angle), cardinal, -offset)
    return _direction_longitude(math.degrees(longitude_at_angle), locus.target_signed_ecliptic_longitude_deg)


def _mundane_residual(locus: AspectAngleLocus, longitude: float, day: float, night: float) -> float:
    upper = _direction_longitude(locus.gast_deg, locus.right_ascension_deg, longitude)
    lower = _direction_longitude(locus.gast_deg, locus.right_ascension_deg, longitude, shift=180.0)
    above = abs(upper) <= day if day <= 90.0 else abs(lower) >= night
    target = locus.target_mundane_phase_deg
    if above:
        return _direction_longitude(90.0 * (upper / day), target)
    # A small geographic error at the IC can be lost in a rounded
    # |hour angle| near 180°, then amplified by a short night semi-arc.
    side = math.copysign(1.0, -lower)
    return _direction_longitude(side * 180.0, target, 90.0 * (lower / night))


def aspect_angle_point_at(locus: AspectAngleLocus, latitude_deg: float) -> AspectAnglePoint:
    """Evaluate a branch at a geodetic latitude and check its forward residual."""
    return _angle_point_at(locus, latitude_deg)


def _zodiacal_line_longitude(locus: AspectAngleLocus | ZodiacalAngleGeometry, hour: float = 0.0) -> float:
    if isinstance(locus, ZodiacalAngleGeometry) and locus.right_ascension_terms_deg is not None:
        cardinal, offset = locus.right_ascension_terms_deg
        return _direction_longitude(cardinal, locus.gast_deg, hour, shift=offset)
    return _direction_longitude(locus.right_ascension_deg, locus.gast_deg, hour)


def _zodiacal_latitude_exclusion(
    locus: AspectAngleLocus | ZodiacalAngleGeometry, latitude_deg: float,
) -> Status | None:
    for boundary in locus.boundaries:
        if boundary.latitude_deg == latitude_deg and boundary.status in ("coincident_planes", "indeterminate_geometry"):
            return boundary.status if boundary.latitude_is_exact else "indeterminate_geometry"
    return None


def _angle_point_at(
    locus: AspectAngleLocus | ZodiacalAngleGeometry, latitude_deg: float,
) -> AspectAnglePoint:
    if not -90.0 <= latitude_deg <= 90.0:
        raise ValueError("latitude_deg must lie in [-90, 90]")
    exclusion = _zodiacal_latitude_exclusion(locus, latitude_deg)
    if exclusion is not None:
        return AspectAnglePoint(latitude_deg, None, exclusion)
    if locus.canonical_angle == "MC":
        if abs(latitude_deg) == 90.0:
            return AspectAnglePoint(latitude_deg, None, "geographic_pole")
        longitude = _zodiacal_line_longitude(locus)
        residual = _zodiacal_residual(locus, latitude_deg, longitude)
        day = night = None
    else:
        status, arcs = _horizon_arcs(latitude_deg, locus.declination_deg)
        if arcs is None:
            return AspectAnglePoint(latitude_deg, None, status)
        day, night = arcs
        if isinstance(locus, ZodiacalAngleGeometry) or locus.geometry == "zodiacal":
            longitude = _zodiacal_line_longitude(locus, -day)
            residual = _zodiacal_residual(locus, latitude_deg, longitude)
        else:
            phase = locus.target_mundane_phase_deg
            hour = _mundane_fraction_hour_angle(phase / 90.0, day, night)
            longitude = _direction_longitude(locus.right_ascension_deg, locus.gast_deg, hour)
            residual = _mundane_residual(locus, longitude, day, night)
    if residual is None or abs(residual) > _RESIDUAL_TOLERANCE_DEG:
        return AspectAnglePoint(latitude_deg, None, "indeterminate_geometry", residual, day, night)
    return AspectAnglePoint(latitude_deg, longitude, "regular", residual, day, night)


def sample_aspect_angle_locus(
    locus: AspectAngleLocus,
    *,
    latitude_step_deg: float = 2.0,
    longitude_step_deg: float = 10.0,
    max_evaluations: int = 4096,
) -> AspectAngleSamples:
    """Sample valid latitude intervals with bounded refinement and unwrapped longitude.

    Split at excluded sites and at failed forward checks. A result with
    complete=False may cover only a prefix of the analytic latitude domain.
    """
    return AspectAngleSamples(locus, *_sample_angle_locus(
        locus, latitude_step_deg, longitude_step_deg, max_evaluations,
    ))


def _sample_angle_locus(
    locus: AspectAngleLocus | ZodiacalAngleGeometry,
    latitude_step_deg: float, longitude_step_deg: float, max_evaluations: int,
) -> tuple[tuple[tuple[AspectAnglePoint, ...], ...], tuple[AspectAnglePoint, ...], int, bool]:
    for step in (latitude_step_deg, longitude_step_deg):
        if not 0.1 <= step <= 30.0:
            raise ValueError("sample steps must be in [0.1, 30] degrees")
    if type(max_evaluations) is not int or max_evaluations < 2:
        raise ValueError("max_evaluations must be an integer of at least 2")
    evaluate = _angle_point_at if isinstance(locus, ZodiacalAngleGeometry) else aspect_angle_point_at
    runs, gaps = [], []
    evaluated = {}
    complete = True
    for lower, upper in locus.latitude_intervals_deg:
        start = math.nextafter(lower, upper)
        end = math.nextafter(upper, lower)
        if start > end:
            complete = False
            continue
        count = math.ceil((end - start) / latitude_step_deg)
        points = [start + (end - start) * i / count for i in range(count)] + [end]
        pending = list(reversed(points))
        run = []
        while pending:
            latitude = pending[-1]
            if latitude not in evaluated:
                if len(evaluated) == max_evaluations:
                    break
                evaluated[latitude] = evaluate(locus, latitude)
            point = evaluated[pending.pop()]
            if point.longitude_deg is None:
                gaps.append(point)
                complete = False
                if run:
                    runs.append(tuple(run))
                    run = []
                continue
            if run:
                previous = run[-1]
                delta = _direction_longitude(point.longitude_deg, previous.longitude_deg)
                if abs(delta) > longitude_step_deg:
                    middle = (previous.latitude_deg + latitude) / 2.0
                    if previous.latitude_deg < middle < latitude:
                        pending.extend((latitude, middle))
                        continue
                    complete = False
                    runs.append(tuple(run))
                    run = []
                else:
                    turn = round((previous.longitude_deg - point.longitude_deg) / 360.0)
                    point = replace(point, longitude_deg=point.longitude_deg + 360.0 * turn)
            run.append(point)
        if run:
            runs.append(tuple(run))
        if pending:
            complete = False
            break
    return tuple(runs), tuple(gaps), len(evaluated), complete


def aspect_to_angle_lines_at(
    body: str,
    jd_ut1: float,
    *,
    geometry: Geometry,
    reader: KernelReader | None = None,
    aspects: Sequence[int] = _ASPECTS,
    angles: Sequence[Angle] = _ANGLES,
) -> AspectAngleLineSet:
    """Capture one apparent geocentric direction with matched TT and GAST."""
    from .planets import planet_at

    if geometry not in ("zodiacal", "placidian_mundane"):
        raise ValueError("geometry must be zodiacal or placidian_mundane")
    _reading_pairs(body, 0.0, aspects, angles)
    reader, source, gast, eps = _angle_epoch(jd_ut1, reader)
    direction = planet_at(body, jd_ut1, reader=reader, jd_tt=source.jd_tt, frame="cartesian")
    xyz = (direction.x, direction.y, direction.z)
    if geometry == "zodiacal":
        longitude, status = _ecliptic_ray_longitude(xyz, eps)
        if longitude is None:
            result = AspectAngleLineSet(body, geometry, gast, (), status)
        else:
            result = zodiacal_aspect_to_angle_lines(body, longitude, gast, obliquity_deg=eps,
                                                    aspects=aspects, angles=angles)
    else:
        vector_length = math.hypot(*xyz)
        horizontal = math.hypot(*xyz[:2])
        dec = math.degrees(math.atan2(xyz[2], horizontal))
        if not math.isfinite(vector_length) or vector_length == 0.0 or (horizontal != 0.0 and abs(dec) == 90.0):
            result = AspectAngleLineSet(body, geometry, gast, (), "indeterminate_geometry")
        else:
            ra = math.degrees(math.atan2(xyz[1], xyz[0]))
            result = placidian_aspect_to_angle_lines(body, ra, dec, gast, aspects=aspects, angles=angles)
    return replace(result, epoch=source)


def _angle_epoch(
    jd_ut1: float, reader: KernelReader | None,
) -> tuple[KernelReader, AspectAngleEpoch, float, float]:
    """Bind one clock, apparent sidereal time and obliquity for zodiacal maps."""
    from ._ephemeris_time import _bind_ephemeris_time
    from .julian import apparent_sidereal_time
    from .obliquity import nutation, true_obliquity
    from .spk_reader import get_reader

    if not math.isfinite(jd_ut1):
        raise ValueError("jd_ut1 must be finite")
    reader = get_reader() if reader is None else reader
    epoch = _bind_ephemeris_time(jd_ut1, reader)
    tt = epoch.epoch_tt
    dpsi, _ = nutation(tt)
    eps = true_obliquity(tt)
    gast = apparent_sidereal_time(jd_ut1, dpsi, eps, tt)
    identity = epoch.identity
    source = AspectAngleEpoch(jd_ut1, tt, identity.planetary_ephemeris or identity.summary_label,
                             identity.lunar_ephemeris)
    return reader, source, gast, eps


def _ecliptic_ray_longitude(
    xyz: tuple[float, float, float], eps: float,
) -> tuple[float | None, Literal["regular", "ecliptic_pole", "indeterminate_geometry"]]:
    """Return the longitude of a finite apparent ecliptic direction."""
    projection, status = _ecliptic_ray_projection(xyz, eps)
    if projection is None:
        return None, status
    x, y = projection
    return math.degrees(math.atan2(y, x)), "regular"


def _ecliptic_ray_projection(
    xyz: tuple[float, float, float], eps: float,
) -> tuple[tuple[float, float], Literal["regular"]] | tuple[None, Literal["ecliptic_pole", "indeterminate_geometry"]]:
    """Project a finite apparent equatorial direction onto the ecliptic."""
    from .coordinates import mat_vec_mul, rot_x_axis

    vector_length = math.hypot(*xyz)
    if not math.isfinite(vector_length) or vector_length == 0.0:
        return None, "indeterminate_geometry"
    x, y, _ = mat_vec_mul(rot_x_axis(math.radians(eps)), xyz)
    horizontal = math.hypot(x, y)
    if horizontal <= _GEOMETRY_GUARD * vector_length:
        return None, "ecliptic_pole" if horizontal == 0.0 else "indeterminate_geometry"
    return (x, y), "regular"

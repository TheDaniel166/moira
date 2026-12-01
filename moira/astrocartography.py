"""
Moira - Astrocartography Engine
=================================

Archetype: Engine

Purpose
-------
Governs computation of Astro*Carto*Graphy (ACG) lines - the geographic
curves and meridians showing where each natal planet was on the MC, IC,
Ascendant, or Descendant at the birth moment.

Boundary declaration
--------------------
Owns: MC/IC meridian computation, ASC/DSC curve sampling, and the
      ``ACGLine`` result vessel.
Delegates: apparent RA/Dec retrieval to ``moira.planets.sky_position_at``,
           Greenwich Apparent Sidereal Time to ``moira.julian``,
           nutation to ``moira.obliquity``.

Import-time side effects: None

External dependency assumptions
--------------------------------
No Qt main thread required. No database access. Requires caller to supply
apparent geocentric equatorial coordinates (RA/Dec) and GMST, or a
``ChartContext`` for the convenience wrapper.

Public surface
--------------
``ACGLine``        - vessel for a single ACG line (one planet, one line type).
``acg_lines``      - compute all four ACG lines for a dict of bodies.
``acg_from_chart`` - convenience wrapper for a ``ChartContext``.
"""

from __future__ import annotations


import inspect
import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

from .constants import DEG2RAD, Body
from .coordinates import Vec3

# WGS-84 first eccentricity squared: e^2 = 1 - (b/a)^2 ~= 0.006694379990
# Used by the subplanetary surface-coordinate conversion.  The local horizon
# uses the geodetic surface normal directly, never the geocentric radius.
_WGS84_E2 = 0.00669437999014

__all__ = [
    "ACGLine",
    "SubPlanetaryPoint",
    "FixedStarAstrocartographySubject",
    "FixedStarAstrocartographyTruth",
    "FixedStarAstrocartographyResult",
    "acg_lines",
    "acg_from_chart",
    "ZenithNadirPoint",
    "PrimeVerticalRun",
    "PrimeVerticalLocus",
    "zenith_nadir_points",
    "prime_vertical_loci",
    "subplanetary_points",
    "subplanetary_from_chart",
    "fixed_star_equatorial_subject",
    "fixed_star_astrocartography",
    "fixed_star_astrocartography_from_chart",
]


@dataclass(slots=True)
class ACGLine:
    """
    RITE: The Geographic Vessel - a planet's line of power across the Earth.

    THEOREM: Holds the planet name, line type (MC/IC/ASC/DSC), and either
    a single meridian longitude or a list of sampled (latitude, longitude)
    curve points representing one ACG line.

    RITE OF PURPOSE:
        Serves the Astrocartography Engine as the canonical result vessel for
        ACG line data. Each planet produces four primary geographic features;
        without this vessel, callers would have no structured representation
        of the curves and meridians needed for map rendering.

    LAW OF OPERATION:
        Responsibilities:
            - Store the planet name and line type string.
            - For MC/IC lines: store the single geographic longitude.
            - For ASC/DSC lines: store sampled (latitude, longitude) curve points.
        Non-responsibilities:
            - Does not compute lines (delegated to ``acg_lines``).
            - Does not render or project lines onto a map.
        Dependencies:
            - Populated by ``acg_lines()`` or ``acg_from_chart()``.
        Structural invariants:
            - For MC/IC: ``longitude`` is set, ``points`` is empty.
            - For ASC/DSC: ``points`` is non-empty, ``longitude`` is None.
        Succession stance: terminal.

    Canon: Lewis, "Astro*Carto*Graphy" (1976);
           Meeus, "Astronomical Algorithms" Ch. 24.

    [MACHINE_CONTRACT v1]
    {
        "scope": "class",
        "id": "moira.astrocartography.ACGLine",
        "risk": "medium",
        "api": {"frozen": ["planet", "line_type", "longitude", "points"], "internal": []},
        "state": {"mutable": false, "owners": []},
        "effects": {"signals_emitted": [], "io": [], "mutation": "none"},
        "concurrency": {"thread": "pure_computation", "cross_thread_calls": "safe_read_only"},
        "failures": {"policy": "raise"},
        "succession": {"stance": "terminal"},
        "agent": {"autofix": "allowed", "requires_human_for": ["api_change"]}
    }
    [/MACHINE_CONTRACT]
    """

    planet: str
    line_type: str
    longitude: float | None = None
    points: list[tuple[float, float]] = field(default_factory=list)

    def __repr__(self) -> str:
        if self.line_type in ("MC", "IC"):
            return (
                f"ACGLine({self.planet!r}, {self.line_type!r}, "
                f"lon={self.longitude:.4f}deg)"
            )
        return (
            f"ACGLine({self.planet!r}, {self.line_type!r}, "
            f"{len(self.points)} points)"
        )


@dataclass(slots=True)
class SubPlanetaryPoint:
    """
    Typed vessel for a body's zenith or nadir geographic point on Earth.

    The governing object is the terrestrial surface point whose local zenith
    (or nadir) is collinear with the body's apparent geocentric equatorial
    direction at a given epoch.
    """

    planet: str
    point_type: str
    latitude: float
    longitude: float

    def __repr__(self) -> str:
        return (
            f"SubPlanetaryPoint({self.planet!r}, {self.point_type!r}, "
            f"lat={self.latitude:.4f}deg, lon={self.longitude:.4f}deg)"
        )


@dataclass(frozen=True, slots=True)
class FixedStarAstrocartographySubject:
    """One source-resolved fixed star in true-of-date equatorial geometry."""

    requested_name: str
    canonical_name: str
    nomenclature: str
    constellation: str | None
    source_kind: str
    lookup_kind: str
    hipparcos_name: str | None
    source_mode: str
    gaia_match_status: str
    gaia_source_index: int | None
    merge_state: str
    observer_mode: str
    relation_kind: str
    relation_basis: str
    true_position: bool
    dedup_applied: bool
    is_topocentric: bool
    longitude: float
    latitude: float
    right_ascension: float
    declination: float
    magnitude: float
    position_source: str = "moira.stars.star_at:ecliptic_to_equatorial"

    def __post_init__(self) -> None:
        if not all(
            isinstance(value, str) and value.strip()
            for value in (
                self.requested_name,
                self.canonical_name,
                self.nomenclature,
                self.source_kind,
                self.lookup_kind,
                self.source_mode,
                self.gaia_match_status,
                self.merge_state,
                self.observer_mode,
                self.relation_kind,
                self.relation_basis,
                self.position_source,
            )
        ):
            raise ValueError("fixed-star astrocartography identity fields must not be empty")
        coordinates = (
            self.longitude,
            self.latitude,
            self.right_ascension,
            self.declination,
            self.magnitude,
        )
        if not all(math.isfinite(value) for value in coordinates):
            raise ValueError("fixed-star astrocartography coordinates must be finite")
        object.__setattr__(self, "longitude", self.longitude % 360.0)
        object.__setattr__(self, "right_ascension", self.right_ascension % 360.0)
        if not -90.0 <= self.latitude <= 90.0:
            raise ValueError("fixed-star ecliptic latitude must lie in [-90, 90]")
        if not -90.0 <= self.declination <= 90.0:
            raise ValueError("fixed-star declination must lie in [-90, 90]")
        if not all(
            isinstance(value, bool)
            for value in (
                self.true_position,
                self.dedup_applied,
                self.is_topocentric,
            )
        ):
            raise ValueError("fixed-star provenance flags must be boolean")


@dataclass(frozen=True, slots=True)
class FixedStarAstrocartographyTruth:
    """Epoch, frame, and source receipt for one fixed-star ACG result."""

    requested_names: tuple[str, ...]
    canonical_names: tuple[str, ...]
    jd_ut: float
    jd_tt: float
    apparent_sidereal_time_deg: float
    true_obliquity_deg: float
    nutation_longitude_deg: float
    lat_step: float
    refraction: bool
    coordinate_frame: str = "true_equator_and_equinox_of_date"
    star_position_source: str = "moira.stars.star_at:true_ecliptic_of_date"
    equatorial_conversion_source: str = "moira.coordinates.ecliptic_to_equatorial"
    line_geometry_source: str = "moira.astrocartography.acg_lines"
    point_geometry_source: str = "moira.astrocartography.subplanetary_points"
    interpretation: str = "none_geometry_only"

    def __post_init__(self) -> None:
        if not self.requested_names or not self.canonical_names:
            raise ValueError("fixed-star astrocartography name sets must not be empty")
        if len(self.requested_names) != len(self.canonical_names):
            raise ValueError("fixed-star requested and canonical name counts must match")
        if len(set(self.requested_names)) != len(self.requested_names):
            raise ValueError("fixed-star requested names must be unique")
        if len(set(self.canonical_names)) != len(self.canonical_names):
            raise ValueError("fixed-star canonical names must be unique")
        values = (
            self.jd_ut,
            self.jd_tt,
            self.apparent_sidereal_time_deg,
            self.true_obliquity_deg,
            self.nutation_longitude_deg,
            self.lat_step,
        )
        if not all(math.isfinite(value) for value in values):
            raise ValueError("fixed-star astrocartography truth values must be finite")
        if self.lat_step <= 0.0 or self.lat_step > 178.0:
            raise ValueError("fixed-star astrocartography lat_step must lie in (0, 178]")
        if not isinstance(self.refraction, bool):
            raise ValueError("fixed-star astrocartography refraction must be bool")


@dataclass(frozen=True, slots=True)
class FixedStarAstrocartographyResult:
    """Fixed-star MC/IC/ASC/DSC lines and zenith/nadir points at one epoch."""

    subjects: tuple[FixedStarAstrocartographySubject, ...]
    lines: tuple[ACGLine, ...]
    subplanetary_points: tuple[SubPlanetaryPoint, ...]
    computation_truth: FixedStarAstrocartographyTruth

    def __post_init__(self) -> None:
        names = tuple(subject.canonical_name for subject in self.subjects)
        if names != self.computation_truth.canonical_names:
            raise ValueError("fixed-star subjects must match computation truth")
        expected_line_keys = {
            (name, line_type)
            for name in names
            for line_type in ("MC", "IC", "ASC", "DSC")
        }
        line_keys = [(line.planet, line.line_type) for line in self.lines]
        if len(line_keys) != len(expected_line_keys) or set(line_keys) != expected_line_keys:
            raise ValueError(
                "fixed-star ACG result must carry exactly one MC/IC/ASC/DSC line per star"
            )
        expected_point_keys = {
            (name, point_type)
            for name in names
            for point_type in ("Zenith", "Nadir")
        }
        point_keys = [
            (point.planet, point.point_type)
            for point in self.subplanetary_points
        ]
        if (
            len(point_keys) != len(expected_point_keys)
            or set(point_keys) != expected_point_keys
        ):
            raise ValueError(
                "fixed-star ACG result must carry exactly one zenith/nadir point per star"
            )


def _wrap_longitude_deg(longitude_deg: float) -> float:
    """Normalize an east longitude into [-180, 180)."""
    wrapped = (longitude_deg + 180.0) % 360.0 - 180.0
    if wrapped == -180.0 and longitude_deg > 0.0:
        return 180.0
    return wrapped


def fixed_star_equatorial_subject(
    name: str,
    jd_tt: float,
    obliquity_deg: float,
    *,
    reader=None,
) -> FixedStarAstrocartographySubject:
    """Resolve one star and convert its true-of-date ecliptic position to RA/Dec."""

    from .coordinates import ecliptic_to_equatorial
    from .stars import star_at

    if not isinstance(name, str) or not name.strip():
        raise ValueError("fixed-star astrocartography name must not be empty")
    if (
        isinstance(jd_tt, bool)
        or isinstance(obliquity_deg, bool)
        or not isinstance(jd_tt, (int, float))
        or not isinstance(obliquity_deg, (int, float))
        or not math.isfinite(jd_tt)
        or not math.isfinite(obliquity_deg)
    ):
        raise ValueError("fixed-star astrocartography epoch and obliquity must be finite")
    # Apparent, like the planets' lines (FIXED_STARS_BACKEND_STANDARD.md,
    # Section 5).
    star = star_at(name, jd_tt, product="apparent", reader=reader)
    right_ascension, declination = ecliptic_to_equatorial(
        star.longitude,
        star.latitude,
        obliquity_deg,
    )
    truth = star.computation_truth
    classification = star.classification
    relation = star.relation
    if truth is None or classification is None or relation is None:
        raise ValueError("fixed-star astrocartography requires authoritative star provenance")
    return FixedStarAstrocartographySubject(
        requested_name=name,
        canonical_name=star.name,
        nomenclature=star.nomenclature,
        constellation=star.constellation,
        source_kind=classification.source_kind,
        lookup_kind=truth.lookup_kind,
        hipparcos_name=truth.hipparcos_name,
        source_mode=truth.source_mode,
        gaia_match_status=truth.gaia_match_status,
        gaia_source_index=truth.gaia_source_index,
        merge_state=classification.merge_state,
        observer_mode=classification.observer_mode,
        relation_kind=relation.kind,
        relation_basis=relation.basis,
        true_position=truth.true_position,
        dedup_applied=truth.dedup_applied,
        is_topocentric=truth.is_topocentric,
        longitude=star.longitude,
        latitude=star.latitude,
        right_ascension=right_ascension,
        declination=declination,
        magnitude=star.magnitude,
    )


def fixed_star_astrocartography(
    star_names: list[str] | tuple[str, ...],
    jd_ut: float,
    jd_tt: float,
    *,
    lat_step: float = 2.0,
    refraction: bool = False,
    reader=None,
) -> FixedStarAstrocartographyResult:
    """Compute fixed-star ACG lines and subplanetary points at one epoch.

    ``jd_ut`` and ``jd_tt`` are both explicit so the function never guesses a
    clock conversion or silently binds a historical Delta-T basis.
    """

    from .julian import apparent_sidereal_time
    from .obliquity import nutation, true_obliquity

    if isinstance(star_names, (str, bytes)):
        raise ValueError("fixed-star astrocartography requires a sequence of names")
    names = tuple(star_names)
    if not names or any(not isinstance(name, str) or not name.strip() for name in names):
        raise ValueError("fixed-star astrocartography requires non-empty star names")
    if len(set(names)) != len(names):
        raise ValueError("fixed-star astrocartography requested names must be unique")
    if (
        isinstance(jd_ut, bool)
        or isinstance(jd_tt, bool)
        or not isinstance(jd_ut, (int, float))
        or not isinstance(jd_tt, (int, float))
        or not math.isfinite(jd_ut)
        or not math.isfinite(jd_tt)
    ):
        raise ValueError("fixed-star astrocartography jd_ut and jd_tt must be finite")
    if (
        isinstance(lat_step, bool)
        or not isinstance(lat_step, (int, float))
        or not math.isfinite(lat_step)
        or not 0.0 < lat_step <= 178.0
    ):
        raise ValueError("fixed-star astrocartography lat_step must lie in (0, 178]")
    if not isinstance(refraction, bool):
        raise ValueError("fixed-star astrocartography refraction must be bool")

    nutation_longitude, _ = nutation(jd_tt)
    obliquity = true_obliquity(jd_tt)
    sidereal_time = apparent_sidereal_time(jd_ut, nutation_longitude, obliquity, jd_tt)
    subjects = tuple(
        fixed_star_equatorial_subject(name, jd_tt, obliquity, reader=reader)
        for name in names
    )
    canonical_names = tuple(subject.canonical_name for subject in subjects)
    if len(set(canonical_names)) != len(canonical_names):
        raise ValueError("fixed-star aliases resolve to duplicate canonical identities")
    star_ra_dec = {
        subject.canonical_name: (subject.right_ascension, subject.declination)
        for subject in subjects
    }
    lines = tuple(
        acg_lines(
            star_ra_dec,
            sidereal_time,
            lat_step=lat_step,
            jd_ut=jd_ut,
            refraction=refraction,
        )
    )
    points = tuple(subplanetary_points(star_ra_dec, sidereal_time))
    truth = FixedStarAstrocartographyTruth(
        requested_names=names,
        canonical_names=canonical_names,
        jd_ut=jd_ut,
        jd_tt=jd_tt,
        apparent_sidereal_time_deg=sidereal_time,
        true_obliquity_deg=obliquity,
        nutation_longitude_deg=nutation_longitude,
        lat_step=lat_step,
        refraction=refraction,
    )
    return FixedStarAstrocartographyResult(
        subjects=subjects,
        lines=lines,
        subplanetary_points=points,
        computation_truth=truth,
    )


def fixed_star_astrocartography_from_chart(
    chart,
    star_names: list[str] | tuple[str, ...],
    *,
    lat_step: float = 2.0,
    refraction: bool = False,
    reader=None,
) -> FixedStarAstrocartographyResult:
    """Compute fixed-star ACG geometry from a chart's explicit UT1/TT pair."""

    jd_ut = getattr(chart, "jd_ut", None)
    jd_tt = getattr(chart, "jd_tt", None)
    if jd_ut is None or jd_tt is None:
        raise TypeError("fixed-star ACG chart must expose explicit jd_ut and jd_tt")
    return fixed_star_astrocartography(
        star_names,
        jd_ut,
        jd_tt,
        lat_step=lat_step,
        refraction=refraction,
        reader=reader,
    )


def _geodetic_latitude_from_declination(declination_deg: float) -> float:
    """
    Convert a geocentric declination to the matching WGS-84 geodetic latitude.

    Governing object:
        The zenith point is the surface location whose ellipsoidal normal is
        parallel to the body's geocentric apparent direction.
    """
    if not -90.0 <= declination_deg <= 90.0:
        raise ValueError(
            f"declination must lie in [-90, 90] degrees, got {declination_deg!r}"
        )
    if abs(abs(declination_deg) - 90.0) < 1e-12:
        return declination_deg
    declination_r = declination_deg * DEG2RAD
    return math.degrees(math.atan(math.tan(declination_r) / (1.0 - _WGS84_E2)))


def _compute_acg_curve_samples(
    ra: float,
    dec: float,
    gmst_deg: float,
    lats: list[float],
    horizon_altitude_deg: float,
    *,
    ra_offset: float = 0.0,
) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """Solve the geodetic horizon for a fixed equatorial direction.

    ERFA hd2ae defines latitude by the adopted zenith (normally geodetic).
    The altitude limits occur at upper and lower culmination. Compare
    the angular gaps before evaluating the hour angle, so a tangent and
    the nearest representable circumpolar latitude remain distinct.
    """
    if abs(dec) == 90.0:
        return [], []
    asc_pts: list[tuple[float, float]] = []
    dsc_pts: list[tuple[float, float]] = []
    horizon_rad = horizon_altitude_deg * DEG2RAD

    for phi in lats:
        upper_sign = 1.0 if phi >= dec else -1.0
        lower_sign = 1.0 if phi >= -dec else -1.0
        above = math.fsum((90.0, -upper_sign * phi, upper_sign * dec, -horizon_altitude_deg))
        below = math.fsum((90.0, -lower_sign * phi, -lower_sign * dec, horizon_altitude_deg))
        if above < 0.0 or below < 0.0:
            continue

        # Differences of sines give sin²(H/2) and cos²(H/2) up to
        # a common factor. Using the angular gaps avoids cancellation.
        half_above = above * DEG2RAD / 2.0
        half_below = below * DEG2RAD / 2.0
        sin_term = math.cos(horizon_rad + half_above) * math.sin(half_above)
        cos_term = math.cos(horizon_rad - half_below) * math.sin(half_below)
        ha_deg = math.degrees(2.0 * math.atan2(math.sqrt(sin_term), math.sqrt(cos_term)))
        asc_pts.append((phi, _direction_longitude(ra, gmst_deg, -ha_deg, shift=ra_offset, unsigned=True)))
        dsc_pts.append((phi, _direction_longitude(ra, gmst_deg, ha_deg, shift=ra_offset, unsigned=True)))

    return asc_pts, dsc_pts


def _longitude_extremum(function, left: float, right: float, *, maximum: bool) -> float:
    """Locate one smooth horizon extremum within its meridian half-circle."""
    ratio = (math.sqrt(5.0) - 1.0) / 2.0
    a = right - ratio * (right - left)
    b = left + ratio * (right - left)
    fa, fb = function(a), function(b)
    for _ in range(52):
        if (fa < fb) == maximum:
            left, a, fa = a, b, fb
            b = left + ratio * (right - left)
            fb = function(b)
        else:
            right, b, fb = b, a, fa
            a = right - ratio * (right - left)
            fa = function(a)
    return (left + right) / 2.0


def _lunar_horizon_sightline(
    vector: Vec3, latitude: float, longitude: float, gast: float, jd_ut1: float,
) -> Vec3:
    """Use the surface observer and diurnal correction from the ACG lunar model."""
    from .corrections import apply_diurnal_aberration, topocentric_correction

    sidereal = gast + longitude
    sightline = topocentric_correction(
        vector, latitude, longitude, sidereal,
        jd_ut=jd_ut1, observer_frame="equatorial_of_date",
    )
    return apply_diurnal_aberration(
        sightline, latitude, longitude, sidereal,
        jd_ut=jd_ut1, observer_frame="equatorial_of_date",
    )


def _compute_lunar_curve_samples(
    jd_ut: float,
    gmst_deg: float,
    lats: list[float],
    sin_h0: float,
    reader,
) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """Intersect the finite-distance lunar sightline with each local horizon.

    The object is (Moon vector - WGS-84 observer vector) dotted with the
    geodetic zenith, divided by sightline length.  The admitted planetary
    pipeline owns the apparent vector, parallax and diurnal aberration.
    Refraction remains the caller's constant geometric-altitude threshold.

    The exterior Moon has one upper and one lower horizon extremum around
    Earth.  Locate those extrema in their geocentric meridian half-circles,
    reject latitudes whose altitude range excludes the horizon, then bracket
    the increasing (ASC) and decreasing (DSC) crossings separately.  A limiting
    tangent is a shared endpoint; no point is invented beyond that domain.
    """
    from .planets import planet_at

    moon = planet_at(Body.MOON, jd_ut, reader=reader, frame="cartesian")
    vector = (moon.x, moon.y, moon.z)
    meridian = math.degrees(math.atan2(moon.y, moon.x)) - gmst_deg
    asc_pts: list[tuple[float, float]] = []
    dsc_pts: list[tuple[float, float]] = []
    contact_tolerance = 2e-14  # sine altitude, approximately 1e-12 degrees

    for latitude in lats:
        phi = latitude * DEG2RAD
        sin_phi, cos_phi = math.sin(phi), math.cos(phi)

        def horizon_residual(longitude: float) -> float:
            sidereal = gmst_deg + longitude
            sightline = _lunar_horizon_sightline(vector, latitude, longitude, gmst_deg, jd_ut)
            theta = sidereal * DEG2RAD
            up = (cos_phi * math.cos(theta), cos_phi * math.sin(theta), sin_phi)
            projection = sum(component * normal for component, normal in zip(sightline, up))
            return projection / math.sqrt(sum(component * component for component in sightline)) - sin_h0

        upper = _longitude_extremum(horizon_residual, meridian - 90, meridian + 90, maximum=True)
        lower = _longitude_extremum(horizon_residual, meridian + 90, meridian + 270, maximum=False)
        maximum, minimum = horizon_residual(upper), horizon_residual(lower)
        if maximum < -contact_tolerance or minimum > contact_tolerance:
            continue
        if abs(maximum) <= contact_tolerance or abs(minimum) <= contact_tolerance:
            contact = upper if abs(maximum) <= contact_tolerance else lower
            asc_pts.append((latitude, contact % 360))
            dsc_pts.append((latitude, contact % 360))
            continue

        for increasing, left, right, points in (
            (True, lower - 360, upper, asc_pts),
            (False, upper, lower, dsc_pts),
        ):
            for _ in range(48):
                middle = (left + right) / 2.0
                if (horizon_residual(middle) < 0.0) == increasing:
                    left = middle
                else:
                    right = middle
            points.append((latitude, ((left + right) / 2.0) % 360))

    return asc_pts, dsc_pts


def acg_lines(
    planet_ra_dec: dict[str, tuple[float, float]],
    gmst_deg: float,
    lat_step: float = 2.0,
    jd_ut: float | None = None,
    refraction: bool = False,
    reader=None,
) -> list[ACGLine]:
    """
    Compute ACG lines for all planets given their RA/Dec and GMST at birth.

    Parameters
    ----------
    planet_ra_dec : dict of body name -> (RA degrees, Dec degrees).
                    RA and Dec are typically apparent geocentric equatorial
                    coordinates.
    gmst_deg      : Greenwich Apparent Sidereal Time at the birth moment (deg).
    lat_step      : latitude sampling resolution for ASC/DSC curves (degrees).
    jd_ut         : Julian Day (UT1). Required for topocentric lunar correction.
    refraction    : If True, apply atmospheric refraction (~34') to the horizon.
    reader        : Optional explicit ephemeris reader used by the lunar
                    topocentric curve refinement. Other bodies do not consume it.

    Returns
    -------
    list[ACGLine] - four lines per planet (MC, IC, ASC, DSC).
    """
    return _acg_lines(planet_ra_dec, gmst_deg, lat_step, jd_ut, refraction, reader)


def _acg_lines(
    planet_ra_dec: dict[str, tuple[float, float]],
    gmst_deg: float,
    lat_step: float,
    jd_ut: float | None = None,
    refraction: bool = False,
    reader=None,
    *,
    ra_offsets: Mapping[str, float] | None = None,
) -> list[ACGLine]:
    """Retain fixed-ray RA offsets from cardinal degrees through the map reduction."""
    if not math.isfinite(gmst_deg):
        raise ValueError(f"gmst_deg must be finite, got {gmst_deg!r}")
    if not math.isfinite(lat_step) or not 0.0 < lat_step <= 178.0:
        raise ValueError(f"lat_step must be finite and in (0, 178], got {lat_step!r}")

    lines: list[ACGLine] = []
    h0 = -0.5667 if refraction else 0.0
    sin_h0 = math.sin(h0 * DEG2RAD)
    lats = [
        -89.0 + i * lat_step
        for i in range(int(178.0 / lat_step) + 1)
        if -89.0 + i * lat_step <= 89.0
    ]

    for body, (ra_geo, dec_geo) in planet_ra_dec.items():
        if not math.isfinite(ra_geo) or not math.isfinite(dec_geo):
            raise ValueError(f"RA/Dec for {body!r} must be finite")
        if not -90.0 <= dec_geo <= 90.0:
            raise ValueError(
                f"declination for {body!r} must lie in [-90, 90] degrees, got {dec_geo!r}"
            )
        ra_offset = 0.0 if ra_offsets is None else ra_offsets[body]
        lon_mc = _direction_longitude(ra_geo, gmst_deg, shift=ra_offset, unsigned=True)
        lon_ic = _direction_longitude(ra_geo, gmst_deg, 180.0, shift=ra_offset, unsigned=True)

        lines.append(ACGLine(planet=body, line_type="MC", longitude=lon_mc))
        lines.append(ACGLine(planet=body, line_type="IC", longitude=lon_ic))

        if body != Body.MOON or jd_ut is None:
            asc_points, dsc_points = _compute_acg_curve_samples(
                ra_geo, dec_geo, gmst_deg, lats, h0, ra_offset=ra_offset,
            )
        else:
            asc_points, dsc_points = _compute_lunar_curve_samples(
                jd_ut, gmst_deg, lats, sin_h0, reader,
            )

        lines.append(ACGLine(planet=body, line_type="ASC", points=asc_points))
        lines.append(ACGLine(planet=body, line_type="DSC", points=dsc_points))

    return lines


def acg_from_chart(
    chart,
    bodies: list[str] | None = None,
    lat_step: float = 2.0,
    refraction: bool = False,
    reader=None,
) -> list[ACGLine]:
    """
    Convenience wrapper: compute ACG lines directly from a Moira ChartContext.

    Extracts apparent RA/Dec for each requested body via
    ``moira.planets.sky_position_at()`` and GMST from ``chart.jd_ut``.

    Parameters
    ----------
    chart       : a ``ChartContext`` instance (from ``moira.chart``).
    bodies      : list of body names to include. Defaults to all bodies
                  present in ``chart.planets``.
    lat_step    : latitude sampling step passed through to :func:`acg_lines`.
    refraction  : if True, apply atmospheric refraction to horizon curves.
    reader      : optional explicit ephemeris reader for all position calls.

    Returns
    -------
    list[ACGLine] - four lines per planet.
    """
    from .planets import sky_position_at
    from .julian import apparent_sidereal_time
    from .obliquity import nutation, true_obliquity

    if bodies is None:
        bodies = list(chart.planets.keys())

    jd_tt = chart.jd_tt
    dpsi, _ = nutation(jd_tt)
    obliq = true_obliquity(jd_tt)
    gmst_deg = apparent_sidereal_time(chart.jd_ut, dpsi, obliq, jd_tt)

    planet_ra_dec: dict[str, tuple[float, float]] = {}
    for body in bodies:
        sky = sky_position_at(
            body,
            chart.jd_ut,
            observer_lat=chart.latitude,
            observer_lon=chart.longitude,
            reader=reader,
            refraction=refraction,
        )
        planet_ra_dec[body] = (sky.right_ascension, sky.declination)

    params = inspect.signature(acg_lines).parameters
    kwargs: dict[str, object] = {"lat_step": lat_step}
    if "jd_ut" in params:
        kwargs["jd_ut"] = chart.jd_ut
    if "refraction" in params:
        kwargs["refraction"] = refraction
    if "reader" in params:
        kwargs["reader"] = reader
    return acg_lines(planet_ra_dec, gmst_deg, **kwargs)


@dataclass(frozen=True, slots=True)
class ZenithNadirPoint:
    """Fixed-direction overhead or underfoot point in geodetic coordinates.

    Coordinates are degrees, east-positive. Longitude is undefined at a pole.
    """

    planet: str
    point_type: Literal["Zenith", "Nadir"]
    latitude: float
    longitude: float | None


@dataclass(frozen=True, slots=True)
class PrimeVerticalRun:
    """One continuous prime-vertical branch in the local geodetic frame.

    Interior points lie west (VX) or east (AVX). Endpoints may be poles,
    zenith, or nadir where the east/west distinction is undefined. Longitudes
    are unwrapped east-positive degrees for continuity within each run.
    """

    planet: str
    branch: Literal["VX", "AVX"]
    coordinates: tuple[tuple[float, float | None], ...]


@dataclass(frozen=True, slots=True)
class PrimeVerticalLocus:
    """Runs for one fixed direction, or two poles with indeterminate branch."""

    planet: str
    runs: tuple[PrimeVerticalRun, ...]
    indeterminate_poles: tuple[float, ...] = ()


def _validate_fixed_direction(body: str, ra: float, dec: float) -> None:
    if not (math.isfinite(ra) and math.isfinite(dec) and -90.0 <= dec <= 90.0):
        raise ValueError(f"RA must be finite and declination in [-90, 90] for {body!r}")


def _direction_longitude(
    ra: float, gast: float, offset: float = 0.0, *, shift: float = 0.0, unsigned: bool = False,
) -> float:
    """Preserve small longitudes when RA, GAST and whole turns cancel."""
    right_ascension = math.remainder(ra, 360.0)
    sidereal = math.remainder(gast, 360.0)
    terms = (right_ascension, -sidereal, offset, shift)
    turns = round(math.fsum(terms) / 360.0)
    longitude = math.fsum((*terms, -360.0 * turns))
    if abs(longitude) > 180.0:
        # The provisional quotient can round to a half turn on the wrong
        # side of the date line. Repeat the reduction at the adjacent turn.
        turns += 1 if longitude > 0.0 else -1
        longitude = math.fsum((*terms, -360.0 * turns))
    if unsigned:
        if longitude < 0.0:
            # Round the published turn from the original terms, once.
            longitude = math.fsum((*terms, -360.0 * (turns - 1)))
        return 0.0 if longitude == 360.0 else longitude
    return -180.0 if longitude == 180.0 else longitude


def zenith_nadir_points(
    planet_ra_dec: Mapping[str, tuple[float, float]],
    gast_deg: float,
) -> tuple[ZenithNadirPoint, ...]:
    """Find where an apparent geocentric direction is along the surface normal.

    Use true-equator, true-equinox RA and declination with matching GAST.
    Directions are fixed across sites. Finite-distance topocentric parallax
    is outside this model. Horizontal coordinates follow ERFA iauHd2ae.
    """
    if not math.isfinite(gast_deg):
        raise ValueError("gast_deg must be finite")
    points = []
    for body, (ra, dec) in planet_ra_dec.items():
        _validate_fixed_direction(body, ra, dec)
        pole = abs(dec) == 90.0
        points.extend((
            ZenithNadirPoint(body, "Zenith", dec, None if pole else _direction_longitude(ra, gast_deg)),
            ZenithNadirPoint(body, "Nadir", -dec, None if pole else _direction_longitude(ra, gast_deg, 180.0)),
        ))
    return tuple(points)


def _prime_vertical_run(lon, dec, start, stop, step):
    """Sample one quadrant, explicitly evaluating the limiting pole."""
    count = math.ceil(90.0 / step)
    if abs(dec) > 45.0:
        colatitude = math.radians(90.0 - abs(dec))
        sin_dec, cos_dec = math.copysign(math.cos(colatitude), dec), math.sin(colatitude)
    else:
        declination = math.radians(dec)
        sin_dec, cos_dec = math.sin(declination), math.cos(declination)
    near = abs((start + stop) / 2.0) < 90.0
    signed_dec = dec if near else -dec
    vertices = []
    for i in range(count + 1):
        offset = start + (stop - start) * i / count
        if abs(offset) == 90.0:
            point = (math.copysign(90.0, signed_dec), None)
        elif offset in (0.0, -180.0, 180.0):
            point = (signed_dec, lon + offset)
        else:
            lat = math.degrees(math.atan2(
                sin_dec if near else -sin_dec,
                cos_dec * abs(math.cos(math.radians(offset))),
            ))
            # Only H = ±90° reaches the pole. A distinct interior point
            # can otherwise round to 90° near a polar declination.
            if abs(lat) == 90.0:
                lat = math.nextafter(lat, 0.0)
            point = (lat, lon + offset)
        vertices.append((offset, point))

    # Keep latitude itself for the inverse samples. Near zero declination,
    # distinct latitudes can have the same representable hour angle.
    for i in range(1, count):
        latitude = abs(dec) + (90.0 - abs(dec)) * i / count
        if not abs(dec) < latitude < 90.0:
            continue
        ratio = (abs(sin_dec) * math.cos(math.radians(latitude))
                 / (cos_dec * math.sin(math.radians(latitude))))
        hour_angle = math.degrees(math.acos(min(1.0, max(0.0, ratio))))
        if not near:
            hour_angle = 180.0 - hour_angle
        offset = math.copysign(hour_angle, start + stop)
        vertices.append((offset, (math.copysign(latitude, signed_dec), lon + offset)))
    toward_pole = abs(stop) == 90.0
    vertices.sort(key=lambda vertex: (vertex[0], abs(vertex[1][0]) * (1 if toward_pole else -1)))
    return tuple(dict.fromkeys(point for _, point in vertices))


def prime_vertical_loci(
    planet_ra_dec: Mapping[str, tuple[float, float]],
    gast_deg: float,
    *,
    sample_step_deg: float = 2.0,
) -> tuple[PrimeVerticalLocus, ...]:
    """Sample the geographic loci where the body's geodetic north component is zero.

    Use apparent true-equator, true-equinox directions and matching GAST.
    The local east component selects VX (west) or AVX (east). At zero
    declination the locus contains the equator and two complete meridians.
    Exactly polar directions give only the two branch-indeterminate poles.
    Samples are split at geographic poles and at zenith and nadir.
    """
    if not math.isfinite(gast_deg):
        raise ValueError("gast_deg must be finite")
    if not math.isfinite(sample_step_deg) or not 0.1 <= sample_step_deg <= 30.0:
        raise ValueError("sample_step_deg must be in [0.1, 30]")
    loci = []
    for body, (ra, dec) in planet_ra_dec.items():
        _validate_fixed_direction(body, ra, dec)
        lon = _direction_longitude(ra, gast_deg)
        if abs(dec) == 90.0:
            loci.append(PrimeVerticalLocus(body, (), (-90.0, 90.0)))
            continue
        runs = []
        if dec == 0.0:
            count = math.ceil(180.0 / sample_step_deg)
            for branch, start, offset in (("AVX", -180.0, -90.0), ("VX", 0.0, 90.0)):
                equator = tuple((0.0, lon + start + 180.0 * i / count) for i in range(count + 1))
                meridian = (
                    (-90.0, None),
                    *((-90.0 + 180.0 * i / count, lon + offset) for i in range(1, count)),
                    (90.0, None),
                )
                runs.extend((PrimeVerticalRun(body, branch, equator), PrimeVerticalRun(body, branch, meridian)))
        else:
            for start, stop in ((-180., -90.), (-90., 0.), (0., 90.), (90., 180.)):
                branch = "AVX" if stop <= 0.0 else "VX"
                runs.append(PrimeVerticalRun(body, branch, _prime_vertical_run(lon, dec, start, stop, sample_step_deg)))
        loci.append(PrimeVerticalLocus(body, tuple(runs)))
    return tuple(loci)


def subplanetary_points(
    planet_ra_dec: dict[str, tuple[float, float]],
    gmst_deg: float,
) -> list[SubPlanetaryPoint]:
    """
    Return antipodal intersections of Earth-centered rays with WGS-84.

    The legacy Zenith and Nadir labels identify the two radial intersections.
    For fixed-direction overhead/underfoot geometry, see zenith_nadir_points.

    Parameters
    ----------
    planet_ra_dec : dict of body name -> (RA degrees, Dec degrees).
                    Coordinates are interpreted as apparent geocentric
                    equatorial positions in the true equator of date.
    gmst_deg      : Greenwich Apparent Sidereal Time at the epoch (deg).

    Returns
    -------
    list[SubPlanetaryPoint] - two points per body: Zenith and Nadir.
    """
    if not math.isfinite(gmst_deg):
        raise ValueError(f"gmst_deg must be finite, got {gmst_deg!r}")
    points: list[SubPlanetaryPoint] = []
    for body, (right_ascension, declination) in planet_ra_dec.items():
        if not math.isfinite(right_ascension) or not math.isfinite(declination):
            raise ValueError(f"RA/Dec for {body!r} must be finite")
        zenith_latitude = _geodetic_latitude_from_declination(declination)
        zenith_longitude = _wrap_longitude_deg(right_ascension - gmst_deg)
        points.append(
            SubPlanetaryPoint(
                planet=body,
                point_type="Zenith",
                latitude=zenith_latitude,
                longitude=zenith_longitude,
            )
        )
        points.append(
            SubPlanetaryPoint(
                planet=body,
                point_type="Nadir",
                latitude=-zenith_latitude,
                longitude=_wrap_longitude_deg(zenith_longitude + 180.0),
            )
        )
    return points


def subplanetary_from_chart(
    chart,
    bodies: list[str] | None = None,
) -> list[SubPlanetaryPoint]:
    """
    Compute legacy radial WGS-84 sub-planetary points from a chart.

    Uses the admitted apparent geocentric ecliptic surface, then converts the
    result into true-of-date equatorial RA/Dec so the geographic points remain
    globally defined for the epoch itself and inherit the existing small-body
    admission path.
    """
    from .coordinates import ecliptic_to_equatorial
    from .julian import apparent_sidereal_time, utc_to_tt, utc_to_ut1
    from .obliquity import nutation, true_obliquity
    from .planets import planet_at

    if bodies is None:
        bodies = list(chart.planets.keys())

    # ``moira.chart.ChartContext`` stores a true UT1/TT pair, while the
    # compatibility facade ``Chart`` intentionally stores its civil UTC JD in
    # ``jd_ut`` and has no ``jd_tt`` field.  Resolve either vessel without
    # changing its public shape.
    chart_jd_tt = getattr(chart, "jd_tt", None)
    if chart_jd_tt is None:
        jd_ut1 = utc_to_ut1(chart.jd_ut)
        jd_tt = utc_to_tt(chart.jd_ut)
    else:
        jd_ut1 = chart.jd_ut
        jd_tt = chart_jd_tt
    dpsi, _ = nutation(jd_tt)
    obliquity = true_obliquity(jd_tt)
    gmst_deg = apparent_sidereal_time(jd_ut1, dpsi, obliquity, jd_tt)

    planet_ra_dec: dict[str, tuple[float, float]] = {}
    for body in bodies:
        position = planet_at(body, jd_ut1, jd_tt=jd_tt)
        right_ascension, declination = ecliptic_to_equatorial(
            position.longitude,
            position.latitude,
            obliquity,
        )
        planet_ra_dec[body] = (right_ascension, declination)

    return subplanetary_points(planet_ra_dec, gmst_deg)

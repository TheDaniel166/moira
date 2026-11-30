"""
Moira — Local Space Engine
===========================

Archetype: Engine

Purpose
-------
Governs computation of horizon-based azimuth and altitude positions for
celestial bodies as seen from a terrestrial observer, producing a Local
Space chart where each body is plotted by its compass direction and
elevation above or below the horizon.

Boundary declaration
--------------------
Owns: azimuth/altitude computation, 8-point compass labelling, and the
      ``LocalSpacePosition`` result vessel, and spherical destination alignment.
Delegates: apparent RA/Dec retrieval to ``moira.planets.sky_position_at``,
           Local Sidereal Time computation to ``moira.julian``,
           nutation to ``moira.obliquity``.

Import-time side effects: None

External dependency assumptions
--------------------------------
No Qt main thread required. No database access. Requires caller to supply
apparent geocentric equatorial coordinates (RA/Dec) and Local Sidereal Time,
or a ``ChartContext`` for the convenience wrapper.

Public surface
--------------
``LocalSpacePosition``    — vessel for a body's horizon-based position.
``local_space_positions`` — compute azimuth/altitude for a dict of bodies.
``local_space_from_chart``— convenience wrapper for a ``ChartContext``.
``local_space_destination_alignment`` — compare a destination with a known bearing.
"""

from __future__ import annotations


import math
from dataclasses import dataclass
from typing import Literal

from .constants import DEG2RAD, RAD2DEG

__all__ = [
    "LocalSpacePosition",
    "local_space_positions",
    "local_space_from_chart",
    "LocalSpaceDestinationAlignment",
    "local_space_destination_alignment",
]

# ---------------------------------------------------------------------------
# Data structure
# ---------------------------------------------------------------------------

@dataclass(slots=True)
class LocalSpacePosition:
    """
    RITE: The Horizon Vessel — a body's place in the compass of the sky.

    THEOREM: Holds the azimuth, altitude, and above-horizon flag for a single
    celestial body as seen from a terrestrial observer at a specific moment.

    RITE OF PURPOSE:
        Serves the Local Space Engine as the canonical result vessel for
        horizon-based chart positions. Without this vessel, callers would
        receive raw azimuth/altitude floats with no compass context or
        visibility flag, making relocation analysis and directional display
        impossible.

    LAW OF OPERATION:
        Responsibilities:
            - Store the body name, azimuth (0–360°, North = 0°), altitude
              (signed degrees), and above-horizon boolean.
            - Expose ``compass_direction()`` for an 8-point compass label.
        Non-responsibilities:
            - Does not compute azimuth/altitude (delegated to
              ``local_space_positions``).
            - Does not apply atmospheric refraction corrections.
        Dependencies:
            - Populated by ``local_space_positions()`` or
              ``local_space_from_chart()``.
        Structural invariants:
            - ``azimuth`` is always in [0, 360).
            - ``altitude`` is in [−90, +90].
            - ``is_above`` is always ``altitude >= 0``.
        Succession stance: terminal — not designed for subclassing.

    Canon: None (No applicable canon)

    [MACHINE_CONTRACT v1]
    {
        "scope": "class",
        "id": "moira.local_space.LocalSpacePosition",
        "risk": "medium",
        "api": {
            "public_methods": ["compass_direction", "__repr__"],
            "public_attributes": ["body", "azimuth", "altitude", "is_above"]
        },
        "state": {
            "mutable": false,
            "fields": ["body", "azimuth", "altitude", "is_above"]
        },
        "effects": {
            "io": [],
            "signals_emitted": [],
            "db_writes": []
        },
        "concurrency": {
            "thread": "pure_computation",
            "cross_thread_calls": "safe_read_only"
        },
        "failures": {
            "raises": [],
            "policy": "caller ensures valid RA/Dec/lat/LST before construction"
        },
        "succession": {
            "stance": "terminal",
            "override_points": []
        },
        "agent": "kiro"
    }
    [/MACHINE_CONTRACT]

    Attributes
    ----------
    body      : name of the celestial body.
    azimuth   : compass bearing in degrees, North = 0°/360°, East = 90°,
                South = 180°, West = 270°.
    altitude  : elevation above (+) or below (−) the horizon, degrees.
    is_above  : ``True`` when ``altitude >= 0`` (body is visible above horizon).
    """

    body:     str
    azimuth:  float   # 0–360°, North = 0, East = 90
    altitude: float   # −90 to +90  (negative = below horizon)
    is_above: bool    # True if altitude >= 0

    # ------------------------------------------------------------------
    # Derived helpers
    # ------------------------------------------------------------------

    def compass_direction(self) -> str:
        """
        Return an approximate 8-point compass label for the azimuth.

        The mapping is:

        ======  ============
        Range   Label
        ======  ============
        337.5–360 or 0–22.5   N
        22.5–67.5             NE
        67.5–112.5            E
        112.5–157.5           SE
        157.5–202.5           S
        202.5–247.5           SW
        247.5–292.5           W
        292.5–337.5           NW
        ======  ============
        """
        az = self.azimuth % 360.0
        labels = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
        # Each octant spans 45°; offset by half-octant (22.5°) so North is centred.
        index = int((az + 22.5) / 45.0) % 8
        return labels[index]

    def __repr__(self) -> str:
        above = "above" if self.is_above else "below"
        return (
            f"LocalSpacePosition({self.body!r}, "
            f"az={self.azimuth:.4f}° [{self.compass_direction()}], "
            f"alt={self.altitude:+.4f}° [{above} horizon])"
        )


# ---------------------------------------------------------------------------
# Core computation
# ---------------------------------------------------------------------------

def local_space_positions(
    planet_ra_dec: dict[str, tuple[float, float]],
    latitude: float,
    lst_deg: float,
) -> list[LocalSpacePosition]:
    """
    Compute Local Space azimuth/altitude for each planet.

    Parameters
    ----------
    planet_ra_dec : dict of body name → (RA degrees, Dec degrees).
                    RA and Dec must be apparent geocentric equatorial
                    coordinates (matching the supplied LST).
    latitude      : observer's geographic latitude (degrees, signed;
                    positive = North).
    lst_deg       : Local (Apparent) Sidereal Time at the birth moment
                    (degrees).

    Returns
    -------
    list[LocalSpacePosition] sorted by azimuth (0° → 360°).

    Notes
    -----
    The standard spherical-astronomy transformation is used::

        H = LST − RA                              (hour angle, degrees)

        sin(alt) = sin(φ)·sin(δ) + cos(φ)·cos(δ)·cos(H)

        az  = atan2(sin(H)·cos(δ),
                    cos(H)·cos(δ)·sin(φ) − sin(δ)·cos(φ))  + 180°

    The +180° offset converts from the traditional astronomical azimuth
    (South = 0°) to the navigational convention (North = 0°, East = 90°).
    """
    _validate_local_space_inputs(planet_ra_dec, latitude, lst_deg)

    lat_r = latitude * DEG2RAD

    results: list[LocalSpacePosition] = []

    for body, (ra, dec) in planet_ra_dec.items():
        dec_r = dec * DEG2RAD

        # Hour angle — positive when the body is west of the meridian.
        ha_deg = (lst_deg - ra) % 360.0
        if ha_deg > 180.0:
            ha_deg -= 360.0
        ha_r = ha_deg * DEG2RAD

        # Altitude
        sin_alt = (
            math.sin(lat_r) * math.sin(dec_r)
            + math.cos(lat_r) * math.cos(dec_r) * math.cos(ha_r)
        )
        sin_alt = max(-1.0, min(1.0, sin_alt))
        alt_deg = math.asin(sin_alt) * RAD2DEG

        # Azimuth (navigational convention: North = 0°, East = 90°)
        #   az_astro = atan2(sin H · cos δ,  cos H · cos δ · sin φ − sin δ · cos φ)
        #   az_nav   = az_astro + 180°
        sin_az_num = math.sin(ha_r) * math.cos(dec_r)
        cos_az_num = (
            math.cos(ha_r) * math.cos(dec_r) * math.sin(lat_r)
            - math.sin(dec_r) * math.cos(lat_r)
        )
        az_deg = (math.atan2(sin_az_num, cos_az_num) * RAD2DEG + 180.0) % 360.0

        results.append(
            LocalSpacePosition(
                body=body,
                azimuth=az_deg,
                altitude=alt_deg,
                is_above=(alt_deg >= 0.0),
            )
        )

    results.sort(key=lambda p: p.azimuth)
    return results


def _validate_local_space_inputs(
    planet_ra_dec: dict[str, tuple[float, float]],
    latitude: float,
    lst_deg: float,
) -> None:
    if not math.isfinite(latitude) or not -90.0 <= latitude <= 90.0:
        raise ValueError(f"latitude must be finite and in [-90, 90], got {latitude!r}")
    if not math.isfinite(lst_deg):
        raise ValueError(f"lst_deg must be finite, got {lst_deg!r}")
    for body, (ra, dec) in planet_ra_dec.items():
        if not body:
            raise ValueError("Local Space body names must be non-empty")
        if not math.isfinite(ra) or not math.isfinite(dec):
            raise ValueError(f"RA/Dec for {body!r} must be finite")
        if not -90.0 <= dec <= 90.0:
            raise ValueError(f"declination for {body!r} must lie in [-90, 90], got {dec!r}")


# ---------------------------------------------------------------------------
# Destination alignment
# ---------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class LocalSpaceDestinationAlignment:
    """Spherical geography for one destination and one Local Space bearing.

    Bearing error and cross-track measurements are signed clockwise or to
    the right of the forward bearing. Alignment error is the unsigned
    angular offset from the nearer of the forward and reverse bearings.
    The cross-track magnitude is the distance to the whole great circle.

    The bearing projection norm is sin(central angle), which approaches
    zero as the destination bearing becomes ill-conditioned. Undefined
    measurements are None. Angles are in degrees and an exact reverse
    bearing has a forward bearing error of +180 degrees.
    """

    destination_bearing_deg: float | None
    bearing_error_deg: float | None
    alignment_error_deg: float | None
    direction: Literal["toward", "away", "tied"] | None
    central_angle_deg: float
    cross_track_angle_deg: float | None
    cross_track_km: float | None
    sphere_radius_km: float | None
    bearing_projection_norm: float
    status: Literal["resolved", "coincident", "antipodal", "undefined_origin_bearing", "unresolved_bearing"]


def _geographic_coordinates(point: tuple[float, float], name: str) -> tuple[float, float]:
    lat, lon = point
    if not math.isfinite(lat) or not -90.0 <= lat <= 90.0:
        raise ValueError(f"{name} latitude must be finite and in [-90, 90]")
    if not math.isfinite(lon):
        raise ValueError(f"{name} longitude must be finite")
    return lat, math.remainder(lon, 360.0)


def _longitude_offset(origin_lon: float, destination_lon: float) -> tuple[float, bool]:
    """Return a small longitude difference measured from 0 or 180 degrees."""
    delta = destination_lon - origin_lon
    if abs(delta) > 270.0:
        return math.fsum((destination_lon, -origin_lon, -math.copysign(360.0, delta))), False
    if abs(delta) > 90.0:
        return math.fsum((destination_lon, -origin_lon, -math.copysign(180.0, delta))), True
    return delta, False


def _latitude_sin_cos(latitude: float) -> tuple[float, float]:
    if abs(latitude) <= 45.0:
        angle = math.radians(latitude)
        return math.sin(angle), math.cos(angle)
    colatitude = math.radians(90.0 - abs(latitude))
    return math.copysign(math.cos(colatitude), latitude), math.sin(colatitude)


def _destination_projection(
    origin_lat: float, destination_lat: float, longitude_offset: float, opposite_meridian: bool,
) -> tuple[float, float, float]:
    """Project a unit destination vector into the origin's east, north and up."""
    sin_origin, cos_origin = _latitude_sin_cos(origin_lat)
    sin_destination, cos_destination = _latitude_sin_cos(destination_lat)
    if cos_destination == 0.0:
        # A geographic pole is a single point at all longitudes.
        return 0.0, sin_destination * cos_origin, sin_destination * sin_origin
    offset = math.radians(longitude_offset)
    correction = sin_origin * cos_destination * 2.0 * math.sin(offset / 2.0)**2
    east = cos_destination * math.sin(offset)
    cos_delta = math.cos(offset)
    # Equivalent north-component formulae cancel accurately near their
    # respective endpoints. The opposite-meridian offset also keeps the
    # east component accurate when the true longitude difference is near pi.
    origin_term = origin_lat if opposite_meridian else -origin_lat
    meridian_arc = destination_lat + origin_term
    if abs(meridian_arc) > 90.0:
        # Combine distinct polar colatitudes before rounding near a half turn.
        defect = math.fsum((destination_lat, origin_term, -math.copysign(180.0, meridian_arc)))
        meridian_north = -math.sin(math.radians(defect))
    else:
        meridian_north = math.sin(math.radians(meridian_arc))
    if opposite_meridian:
        north = meridian_north - correction
        east, cos_delta = -east, -cos_delta
    else:
        north = meridian_north + correction
    up = sin_origin * sin_destination + cos_origin * cos_destination * cos_delta
    return east, north, up


def local_space_destination_alignment(
    origin: tuple[float, float],
    destination: tuple[float, float],
    planetary_azimuth_deg: float,
    *,
    sphere_radius_km: float | None = None,
    polar_reference_meridian_deg: float | None = None,
) -> LocalSpaceDestinationAlignment:
    """Compare a destination with a defined planetary azimuth on a sphere.

    Points are (geodetic latitude, east longitude) in degrees, placed on
    the sphere of geographic normals. Supply the planetary bearing clockwise
    from north. At a pole, a supplied reference meridian defines compass
    directions by the limit along that longitude towards the pole.

    A sphere radius enables signed cross-track kilometres. With no radius,
    the angular geometry is still complete. Coincident and antipodal
    destinations have no unique initial bearing. Their cross-track angle is
    zero whenever the origin has a defined compass frame.
    """
    origin_lat, origin_lon = _geographic_coordinates(origin, "origin")
    destination_lat, destination_lon = _geographic_coordinates(destination, "destination")
    if not math.isfinite(planetary_azimuth_deg):
        raise ValueError("planetary_azimuth_deg must be finite")
    if sphere_radius_km is not None and (not math.isfinite(sphere_radius_km) or sphere_radius_km <= 0.0):
        raise ValueError("sphere_radius_km must be finite and positive")
    origin_at_pole = abs(origin_lat) == 90.0
    if polar_reference_meridian_deg is not None:
        if not origin_at_pole or not math.isfinite(polar_reference_meridian_deg):
            raise ValueError("polar_reference_meridian_deg must be finite and used at a polar origin")
        origin_lon = math.remainder(polar_reference_meridian_deg, 360.0)
    compass_defined = not origin_at_pole or polar_reference_meridian_deg is not None

    offset, opposite = _longitude_offset(origin_lon, destination_lon)
    same_meridian = not opposite and offset == 0.0
    opposed_meridian = opposite and offset == 0.0
    coincident = origin_lat == destination_lat and (same_meridian or origin_at_pole)
    antipodal = origin_lat == -destination_lat and (opposed_meridian or origin_at_pole)
    if coincident or antipodal:
        return LocalSpaceDestinationAlignment(
            None, None, None, None, 0.0 if coincident else 180.0,
            0.0 if compass_defined else None,
            0.0 if compass_defined and sphere_radius_km is not None else None,
            sphere_radius_km, 0.0, "coincident" if coincident else "antipodal",
        )

    east, north, up = _destination_projection(origin_lat, destination_lat, offset, opposite)
    projection = math.hypot(east, north)
    central = math.degrees(math.atan2(projection, up))
    if not compass_defined or projection == 0.0:
        return LocalSpaceDestinationAlignment(
            None, None, None, None, central, None, None, sphere_radius_km, projection,
            "undefined_origin_bearing" if not compass_defined else "unresolved_bearing",
        )

    azimuth = math.radians(math.remainder(planetary_azimuth_deg, 360.0))
    sin_az, cos_az = math.sin(azimuth), math.cos(azimuth)
    along = north * cos_az + east * sin_az
    right = east * cos_az - north * sin_az
    # Treat a perpendicular offset as tied within the projection's
    # arithmetic roundoff. This is a numerical policy, independent of range.
    if abs(along) <= 8.0 * math.ulp(1.0) * projection:
        direction, alignment = "tied", 90.0
    else:
        direction = "toward" if along > 0.0 else "away"
        alignment = math.degrees(math.atan2(abs(right), abs(along)))
    bearing = math.degrees(math.atan2(east, north)) % 360.0
    error = math.degrees(math.atan2(right, along))
    cross_track_rad = math.atan2(right, math.hypot(along, up))
    cross_track_km = None if sphere_radius_km is None else sphere_radius_km * cross_track_rad
    if cross_track_km is not None and not math.isfinite(cross_track_km):
        raise ValueError("sphere_radius_km gives an unrepresentable cross-track distance")
    return LocalSpaceDestinationAlignment(
        0.0 if bearing == 360.0 else bearing, 180.0 if error == -180.0 else error,
        alignment, direction, central, math.degrees(cross_track_rad),
        cross_track_km, sphere_radius_km, min(projection, 1.0), "resolved",
    )


# ---------------------------------------------------------------------------
# Convenience wrapper for a Moira ChartContext
# ---------------------------------------------------------------------------

def local_space_from_chart(
    chart,
    observer_lat: float,
    observer_lon: float,
    bodies: list[str] | None = None,
) -> list[LocalSpacePosition]:
    """
    Convenience wrapper: compute a Local Space chart from a Moira ChartContext.

    Computes the Local Apparent Sidereal Time from ``chart.jd_ut`` and the
    supplied ``observer_lon``, then delegates to
    :func:`local_space_positions`.

    Parameters
    ----------
    chart        : a ``ChartContext`` instance (from ``moira.chart``).
    observer_lat : observer's geographic latitude (degrees, signed).
    observer_lon : observer's geographic longitude (degrees, east positive).
    bodies       : list of body names to include.  Defaults to all bodies
                   in ``chart.planets``.

    Returns
    -------
    list[LocalSpacePosition] sorted by azimuth.
    """
    from .planets import sky_position_at
    from .julian import local_sidereal_time
    from .obliquity import nutation, true_obliquity

    if bodies is None:
        bodies = list(chart.planets.keys())

    # Compute Local Apparent Sidereal Time for the observer's longitude.
    jd_tt    = chart.jd_tt
    dpsi, _  = nutation(jd_tt)
    obliquity = true_obliquity(jd_tt)
    lst_deg  = local_sidereal_time(chart.jd_ut, observer_lon, dpsi, obliquity, jd_tt)

    # Collect apparent RA/Dec for each body.
    planet_ra_dec: dict[str, tuple[float, float]] = {}
    for body in bodies:
        sky = sky_position_at(
            body,
            chart.jd_ut,
            observer_lat=observer_lat,
            observer_lon=observer_lon,
        )
        planet_ra_dec[body] = (sky.right_ascension, sky.declination)

    return local_space_positions(planet_ra_dec, observer_lat, lst_deg)

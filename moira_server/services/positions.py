"""Phase-2 planetary and sky-position service helpers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timezone

from moira import Body, Moira, PlanetData, SkyPosition
from moira._ephemeris_time import _ut1_to_ephemeris_tt
from moira._sky_refraction import SkyRefraction
from moira.batch import planet_time_series
from moira.julian import datetime_from_jd, jd_from_datetime, local_sidereal_time, utc_to_tt, utc_to_ut1
from moira.obliquity import mean_obliquity, nutation
from moira.planets import (
    PlanetReductionBreakdown,
    _sky_position_at_impl,
    planet_at,
    planet_reduction_breakdown_at,
    sky_position_at,
)
from moira.small_body_identity import resolve_small_body_identity

from ..models.positions import PlanetPositionRequest, PlanetTimeSeriesRequest, PlanetTimeSeriesResponse, SkyPositionRequest
from ._shared import require_engine_reader, require_supported_chart_bodies


_VALID_PLANET_BODIES = frozenset(Body.ALL_PLANETS)


def compute_planet_time_series(engine: Moira, request: PlanetTimeSeriesRequest) -> PlanetTimeSeriesResponse:
    """Sample the canonical planetary state in the supplied order."""

    require_supported_chart_bodies([request.body])
    result = planet_time_series(request.body, request.jd_ut1, reader=require_engine_reader(engine))
    return PlanetTimeSeriesResponse(
        body=result.body, jd_ut1=result.jd_uts, longitudes_deg=result.longitudes,
        latitudes_deg=result.latitudes, distances_km=result.distances,
        speeds_deg_per_day=result.speeds, retrogrades=result.retrogrades,
    )


_PLANET_STAGE_SEQUENCE = [
    "datetime_to_jd",
    "utc_to_tt",
    "utc_to_ut1",
    "chart_assembly",
    "all_planets_at",
    "light_time",
    "gravitational_deflection",
    "annual_aberration",
    "frame_bias",
    "precession",
    "nutation",
    "optional_topocentric_parallax",
    "optional_diurnal_aberration",
    "ecliptic_projection",
    "planet_selection",
]

_SINGLE_PLANET_STAGE_SEQUENCE = [
    "datetime_to_jd",
    "utc_to_tt",
    "utc_to_ut1",
    "bind_ephemeris_tt",
    "planet_at",
    "light_time",
    "gravitational_deflection",
    "annual_aberration",
    "frame_bias",
    "precession",
    "nutation",
    "optional_topocentric_parallax",
    "optional_diurnal_aberration",
    "ecliptic_projection",
]
_SKY_STAGE_SEQUENCE = [
    "datetime_to_jd",
    "utc_to_tt",
    "utc_to_ut1",
    "bind_ephemeris_tt",
    "light_time",
    "gravitational_deflection",
    "annual_aberration",
    "frame_bias",
    "precession",
    "nutation",
    "topocentric_parallax",
    "diurnal_aberration",
    "equatorial_projection",
    "horizontal_projection",
    "optional_refraction",
]


@dataclass(frozen=True, slots=True)
class PositionObserverContext:
    latitude: float | None
    longitude: float | None
    elevation_m: float
    local_sidereal_time_deg: float | None


@dataclass(frozen=True, slots=True)
class PlanetPositionReductionContext:
    requested_datetime: str
    normalized_datetime_utc: str
    jd_ut: float
    jd_tt: float
    ephemeris_jd_tt: float
    delta_t_seconds: float
    observer: PositionObserverContext
    stage_sequence: list[str]
    obliquity_deg: float
    topocentric_requested: bool
    topocentric_applied: bool
    # Correction flags as requested (to reflect actual applied subset in reduction truth).
    apparent: bool
    aberration: bool
    grav_deflection: bool
    nutation: bool
    breakdown: PlanetReductionBreakdown | None = None


@dataclass(frozen=True, slots=True)
class SkyPositionReductionContext:
    requested_datetime: str
    normalized_datetime_utc: str
    jd_ut: float
    jd_tt: float
    ephemeris_jd_tt: float
    delta_t_seconds: float
    observer: PositionObserverContext
    stage_sequence: list[str]
    obliquity_deg: float
    # Refraction and correction params as requested (to avoid hardcodes in truth and support partial).
    aberration: bool
    grav_deflection: bool
    nutation: bool
    refraction: bool
    pressure_mbar: float
    temperature_c: float
    relative_humidity: float
    optical_refraction: SkyRefraction


def _require_aware_datetime(value) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("datetime inputs must be timezone-aware")


def _require_supported_planet_body(body: str) -> None:
    if body in _VALID_PLANET_BODIES:
        return
    if resolve_small_body_identity(body) is not None:
        return
    supported = ", ".join(sorted(_VALID_PLANET_BODIES))
    raise ValueError(
        f"unsupported planet body {body!r}; supported bodies: {supported}, "
        "plus globally unique or family-qualified asteroid/comet names"
    )


def _position_orientation(
    jd_ut1: float, ephemeris_jd_tt: float, longitude: float | None, *, with_nutation: bool,
) -> tuple[float | None, float]:
    """Use the same epoch and mean/true frame terms as the position reducer."""
    dpsi_deg, deps_deg = nutation(ephemeris_jd_tt) if with_nutation else (0.0, 0.0)
    obliquity_deg = mean_obliquity(ephemeris_jd_tt) + deps_deg
    if longitude is None:
        return None, obliquity_deg
    return local_sidereal_time(jd_ut1, longitude, dpsi_deg, obliquity_deg, ephemeris_jd_tt), obliquity_deg


def _sidereal_context(jd_utc: float, longitude: float) -> tuple[float, float]:
    """Preserve the civil-clock orientation used by chart assembly."""
    lst, obliquity = _position_orientation(utc_to_ut1(jd_utc), utc_to_tt(jd_utc), longitude, with_nutation=True)
    assert lst is not None
    return lst, obliquity


def compute_planet_position(engine: Moira, request: PlanetPositionRequest) -> PlanetData:
    """Compute one planet position from a transport request using pure low-level planet_at
    to support independent correction controls (closing the chart-mediated gap).
    """

    _require_aware_datetime(request.dt)
    _require_supported_planet_body(request.body)
    reader = engine._reader
    jd_utc = jd_from_datetime(request.dt)
    jd_ut = utc_to_ut1(jd_utc)
    ephemeris_jd_tt = _ut1_to_ephemeris_tt(jd_ut, reader)
    lst_deg, _ = _position_orientation(
        jd_ut, ephemeris_jd_tt, request.observer_lon, with_nutation=request.nutation,
    )
    return planet_at(
        request.body,
        jd_ut,
        reader=reader,
        apparent=request.apparent,
        aberration=request.aberration,
        grav_deflection=request.grav_deflection,
        nutation=request.nutation,
        observer_lat=request.observer_lat,
        observer_lon=request.observer_lon,
        observer_elev_m=request.observer_elev_m,
        lst_deg=lst_deg,
    )


def compute_planet_position_with_reduction(
    engine: Moira,
    request: PlanetPositionRequest,
) -> tuple[PlanetData, PlanetPositionReductionContext]:
    """Compute one planet position together with transport-safe reduction truth
    using pure low-level path and requested correction flags (no hardcodes).
    """

    _require_aware_datetime(request.dt)
    _require_supported_planet_body(request.body)
    reader = engine._reader
    jd_utc = jd_from_datetime(request.dt)
    jd_ut = utc_to_ut1(jd_utc)
    ephemeris_jd_tt = _ut1_to_ephemeris_tt(jd_ut, reader)
    lst_deg, obliquity_deg = _position_orientation(
        jd_ut, ephemeris_jd_tt, request.observer_lon, with_nutation=request.nutation,
    )
    planet = planet_at(
        request.body,
        jd_ut,
        reader=reader,
        apparent=request.apparent,
        aberration=request.aberration,
        grav_deflection=request.grav_deflection,
        nutation=request.nutation,
        observer_lat=request.observer_lat,
        observer_lon=request.observer_lon,
        observer_elev_m=request.observer_elev_m,
        lst_deg=lst_deg,
    )
    try:
        breakdown = planet_reduction_breakdown_at(
            request.body,
            jd_ut,
            reader=reader,
            apparent=request.apparent,
            aberration=request.aberration,
            grav_deflection=request.grav_deflection,
            nutation=request.nutation,
            observer_lat=request.observer_lat,
            observer_lon=request.observer_lon,
            observer_elev_m=request.observer_elev_m,
            lst_deg=lst_deg,
        )
    except ValueError as exc:
        if "comet bodies require" not in str(exc):
            raise
        breakdown = None

    jd_tt = utc_to_tt(jd_utc)
    delta_t_seconds = (jd_tt - jd_ut) * 86400.0
    normalized_datetime_utc = datetime_from_jd(jd_utc).astimezone(timezone.utc).isoformat()

    reduction = PlanetPositionReductionContext(
        requested_datetime=request.dt.isoformat(),
        normalized_datetime_utc=normalized_datetime_utc,
        jd_ut=jd_ut,
        jd_tt=jd_tt,
        ephemeris_jd_tt=ephemeris_jd_tt,
        delta_t_seconds=delta_t_seconds,
        observer=PositionObserverContext(
            latitude=request.observer_lat,
            longitude=request.observer_lon,
            elevation_m=request.observer_elev_m,
            local_sidereal_time_deg=lst_deg,
        ),
        stage_sequence=list(_SINGLE_PLANET_STAGE_SEQUENCE),
        obliquity_deg=obliquity_deg,
        topocentric_requested=(request.observer_lat is not None and request.observer_lon is not None),
        topocentric_applied=planet.is_topocentric,
        apparent=request.apparent,
        aberration=request.aberration,
        grav_deflection=request.grav_deflection,
        nutation=request.nutation,
        breakdown=breakdown,
    )
    return planet, reduction


def compute_sky_position(engine: Moira, request: SkyPositionRequest) -> SkyPosition:
    """Compute one sky position from a transport request using low-level sky_position_at
    with controllable correction and refraction params (closing hardcode gap).
    """

    _require_aware_datetime(request.dt)
    reader = engine._reader
    jd_utc = jd_from_datetime(request.dt)
    jd_ut = utc_to_ut1(jd_utc)
    return sky_position_at(
        request.body,
        jd_ut,
        request.latitude,
        request.longitude,
        observer_elev_m=request.elevation_m,
        reader=reader,
        aberration=request.aberration,
        grav_deflection=request.grav_deflection,
        nutation=request.nutation,
        refraction=request.refraction,
        pressure_mbar=request.pressure_mbar,
        temperature_c=request.temperature_c,
        relative_humidity=request.relative_humidity,
    )


def compute_sky_position_with_reduction(
    engine: Moira,
    request: SkyPositionRequest,
) -> tuple[SkyPosition, SkyPositionReductionContext]:
    """Compute one sky position together with transport-safe reduction truth
    using requested correction/refraction params (no hardcodes in truth).
    """

    _require_aware_datetime(request.dt)
    reader = engine._reader
    jd_utc = jd_from_datetime(request.dt)
    jd_ut = utc_to_ut1(jd_utc)
    position, optical_refraction = _sky_position_at_impl(
        request.body,
        jd_ut,
        request.latitude,
        request.longitude,
        observer_elev_m=request.elevation_m,
        reader=reader,
        aberration=request.aberration,
        grav_deflection=request.grav_deflection,
        nutation=request.nutation,
        refraction=request.refraction,
        pressure_mbar=request.pressure_mbar,
        temperature_c=request.temperature_c,
        relative_humidity=request.relative_humidity,
    )
    jd_tt = utc_to_tt(jd_utc)
    ephemeris_jd_tt = _ut1_to_ephemeris_tt(jd_ut, reader)
    lst_deg, obliquity_deg = _position_orientation(
        jd_ut, ephemeris_jd_tt, request.longitude, with_nutation=request.nutation,
    )
    delta_t_seconds = (jd_tt - jd_ut) * 86400.0
    # Derive normalized from the jd used in computation (addressing the input-projection gap)
    normalized_datetime_utc = datetime_from_jd(jd_utc).astimezone(timezone.utc).isoformat()
    reduction = SkyPositionReductionContext(
        requested_datetime=request.dt.isoformat(),
        normalized_datetime_utc=normalized_datetime_utc,
        jd_ut=jd_ut,
        jd_tt=jd_tt,
        ephemeris_jd_tt=ephemeris_jd_tt,
        delta_t_seconds=delta_t_seconds,
        observer=PositionObserverContext(
            latitude=request.latitude,
            longitude=request.longitude,
            elevation_m=request.elevation_m,
            local_sidereal_time_deg=lst_deg,
        ),
        stage_sequence=list(_SKY_STAGE_SEQUENCE),
        obliquity_deg=obliquity_deg,
        aberration=request.aberration,
        grav_deflection=request.grav_deflection,
        nutation=request.nutation,
        refraction=request.refraction,
        pressure_mbar=request.pressure_mbar,
        temperature_c=request.temperature_c,
        relative_humidity=request.relative_humidity,
        optical_refraction=optical_refraction,
    )
    return position, reduction

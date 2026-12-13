"""Opt-in WGS 84 station and weather inputs. See docs/observer-horizon-sources.md."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import math
from typing import TYPE_CHECKING

from ._sky_refraction import MODEL, SkyRefraction, reduce_sky_refraction
from .geodetic import GeodeticLocation

if TYPE_CHECKING:
    from .planets import SkyPosition
    from .spk_reader import KernelReader


def _finite(name: str, value: float) -> None:
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
        raise ValueError(f"{name} must be finite")


def _label(name: str, value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be non-empty")


@dataclass(frozen=True, slots=True)
class ObserverSite:
    """Geodetic mark, east-positive longitude and local normal to WGS 84.

    Both input heights describe the same mark. The instrument offset is
    measured upwards from that mark in metres. Missing heights stay unknown
    unless a co-located, sourced geoid undulation permits conversion.
    """

    latitude_deg: float
    longitude_deg: float
    ellipsoidal_height_m: float | None = None
    orthometric_height_m: float | None = None
    geoid_undulation_m: float | None = None
    geoid_source: str | None = None
    instrument_offset_m: float = 0.0
    source: str = "caller"
    coordinate_epoch: float | None = None
    reference_frame: str = "WGS84"

    def __post_init__(self) -> None:
        for name in ("latitude_deg", "longitude_deg", "instrument_offset_m"):
            _finite(name, getattr(self, name))
        if not -90 <= self.latitude_deg <= 90:
            raise ValueError("latitude_deg must be in [-90, 90]")
        if not -180 <= self.longitude_deg < 180:
            object.__setattr__(self, "longitude_deg", (self.longitude_deg + 180) % 360 - 180)
        if self.reference_frame != "WGS84":
            raise ValueError("station requires WGS84")
        _label("source", self.source)
        for name in ("ellipsoidal_height_m", "orthometric_height_m",
                     "geoid_undulation_m", "coordinate_epoch"):
            if (value := getattr(self, name)) is not None:
                _finite(name, value)
        h, H, n = self.ellipsoidal_height_m, self.orthometric_height_m, self.geoid_undulation_m
        if n is not None:
            _label("geoid_source", self.geoid_source)
            if h is None and H is None:
                raise ValueError("geoid conversion requires a mark height")
            if h is not None and H is not None and abs(h - H - n) > 1e-6:
                raise ValueError("inconsistent heights for h = H + N")
        elif self.geoid_source is not None:
            raise ValueError("geoid_source requires geoid_undulation_m")
        for height in (self.eye_ellipsoidal_m, self.eye_orthometric_m):
            if height is not None and not -12000 <= height <= 100000:
                raise ValueError("eye height outside terrestrial station range in metres")

    @property
    def eye_ellipsoidal_m(self) -> float | None:
        """Return the optical center height for the station transform."""
        h = self.ellipsoidal_height_m
        if h is None and self.orthometric_height_m is not None and self.geoid_undulation_m is not None:
            h = self.orthometric_height_m + self.geoid_undulation_m
        return None if h is None else h + self.instrument_offset_m

    @property
    def eye_orthometric_m(self) -> float | None:
        """Return optical center height above the geoid for the optical model."""
        H = self.orthometric_height_m
        if H is None and self.ellipsoidal_height_m is not None and self.geoid_undulation_m is not None:
            H = self.ellipsoidal_height_m - self.geoid_undulation_m
        return None if H is None else H + self.instrument_offset_m

    def chart_arguments(self) -> dict[str, float]:
        """Supply the existing topocentric scalar and batch chart keywords."""
        height = self.eye_ellipsoidal_m
        if height is None:
            raise ValueError("station geometry requires ellipsoidal height or a sourced conversion")
        return dict(observer_lat=self.latitude_deg, observer_lon=self.longitude_deg,
                    observer_elev_m=height)


def observer_from_geodetic(location: GeodeticLocation, *, instrument_offset_m: float = 0,
                           orthometric_height_m: float | None = None,
                           geoid_undulation_m: float | None = None,
                           geoid_source: str | None = None) -> ObserverSite:
    """Accept explicitly geodetic WGS 84 coordinates without transforming datums."""
    frames = [s for s in (location.datum, location.reference_frame) if s is not None]
    if location.latitude_kind != "geodetic" or not frames or any(
        s.upper().replace(" ", "") != "WGS84" for s in frames
    ):
        raise ValueError("expected geodetic latitude and explicit compatible WGS84 frame")
    return ObserverSite(
        location.latitude_deg, location.longitude_deg, location.ellipsoidal_height_m,
        orthometric_height_m, geoid_undulation_m, geoid_source, instrument_offset_m,
        location.source or "GeodeticLocation", location.coordinate_epoch,
    )


@dataclass(frozen=True, slots=True)
class Atmosphere:
    """Static station pressure in hPa, °C and fractional relative humidity.

    Supply an aware measurement time or explicitly name a reference atmosphere.
    """

    pressure_mbar: float
    temperature_c: float
    relative_humidity: float
    source: str
    observed_at: datetime | None = None
    reference: bool = False
    model: str = MODEL
    height_reference: str = "orthometric"

    def __post_init__(self) -> None:
        for name in ("pressure_mbar", "temperature_c", "relative_humidity"):
            _finite(name, getattr(self, name))
        _label("source", self.source)
        if self.pressure_mbar <= 0 or self.temperature_c <= -273.15 or not 0 <= self.relative_humidity <= 1:
            raise ValueError("invalid station weather or relative humidity fraction")
        if self.model != MODEL or self.height_reference != "orthometric":
            raise ValueError("unsupported optical model or height reference")
        if type(self.reference) is not bool or self.reference != (self.observed_at is None):
            raise ValueError("supply observed_at or declare reference=True")
        if self.observed_at is not None and (
            not isinstance(self.observed_at, datetime) or self.observed_at.utcoffset() is None
        ):
            raise ValueError("observed_at requires a timezone")

    def ray_arguments(self, site: ObserverSite) -> dict[str, float]:
        """Pass station weather and geoid height separately from geometry."""
        if site.eye_orthometric_m is None:
            raise ValueError("optics requires orthometric height or a sourced conversion")
        return dict(pressure_mbar=self.pressure_mbar, temperature_c=self.temperature_c,
                    relative_humidity=self.relative_humidity, observer_height_m=site.eye_orthometric_m,
                    latitude_deg=site.latitude_deg)


def station_direction_at(body: str, jd_ut1: float, site: ObserverSite, *,
                         reader: KernelReader | None = None) -> SkyPosition:
    """Use Moira's dated airless topocentric reducer. Distance is in km."""
    from .planets import sky_position_at

    _finite("jd_ut1", jd_ut1)
    return sky_position_at(body, jd_ut1, reader=reader, refraction=False, **site.chart_arguments())


def station_refraction(altitude_deg: float, site: ObserverSite, weather: Atmosphere) -> SkyRefraction:
    """Return optical altitude with the existing reducer's explicit domain status."""
    _finite("altitude_deg", altitude_deg)
    if not -90 <= altitude_deg <= 90:
        raise ValueError("altitude outside [-90, 90]")
    return reduce_sky_refraction(altitude_deg, requested=True, **weather.ray_arguments(site))

"""Explicit local boundaries with north-through-east true azimuths."""

from bisect import bisect_right
from dataclasses import dataclass, field
import math
from typing import Literal

from .heliacal import PhysicalHorizonProfile
from .observer import ObserverSite, _finite, _label


@dataclass(frozen=True, slots=True)
class GeometricHorizonSample:
    """An airless boundary angle at one true bearing."""

    azimuth_deg: float
    altitude_deg: float

    def __post_init__(self) -> None:
        _finite("azimuth_deg", self.azimuth_deg)
        _finite("altitude_deg", self.altitude_deg)
        if not -5 <= self.altitude_deg < 90:
            raise ValueError("geometric skyline altitude must be in [-5, 90)")
        object.__setattr__(self, "azimuth_deg", (self.azimuth_deg % 360) % 360)


@dataclass(frozen=True, slots=True)
class RegisteredSkyline:
    """Circular linear survey at a fixed eye, with original sample semantics."""

    site: ObserverSite
    resolution_deg: float
    uncertainty_deg: float
    profile_id: str
    source_id: str
    source_receipt_sha256: str
    samples: tuple[GeometricHorizonSample, ...] | PhysicalHorizonProfile
    bearings: tuple[float, ...] = field(init=False, repr=False)
    heights: tuple[float, ...] = field(init=False, repr=False)
    maximum_slope: float = field(init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.site, ObserverSite):
            raise TypeError("a skyline requires an observer site")
        self.site.chart_arguments()
        _finite("resolution_deg", self.resolution_deg)
        _finite("uncertainty_deg", self.uncertainty_deg)
        if not 0 < self.resolution_deg <= 360 or not 0 <= self.uncertainty_deg <= 180:
            raise ValueError("invalid resolution or uncertainty")
        _label("profile_id", self.profile_id)
        _label("source_id", self.source_id)
        digest = self.source_receipt_sha256
        if not isinstance(digest, str) or len(digest) != 64 or any(
            c not in "0123456789abcdef" for c in digest
        ):
            raise ValueError("expected lowercase SHA-256 source receipt")
        if isinstance(self.samples, PhysicalHorizonProfile):
            p = self.samples
            if (p.profile_id, p.source_id, p.source_receipt_sha256) != (
                self.profile_id, self.source_id, digest
            ):
                raise ValueError("apparent survey identity mismatch")
            pairs = [(s.azimuth_deg, s.apparent_altitude_deg) for s in p.samples]
        else:
            samples = tuple(self.samples)
            if any(not isinstance(s, GeometricHorizonSample) for s in samples):
                raise TypeError("use explicit geometric samples or a PhysicalHorizonProfile")
            pairs = sorted((s.azimuth_deg, s.altitude_deg) for s in samples)
            object.__setattr__(self, "samples", samples)
        if not 2 <= len(pairs) <= 4096:
            raise ValueError("skyline requires 2 to 4096 samples")
        bearings, heights = zip(*pairs)
        slopes = []
        for i, (bearing, height) in enumerate(pairs):
            delta = bearing - bearings[i - 1] + (0 if i else 360)
            if delta <= 0:
                raise ValueError("duplicate normalized azimuth")
            if delta > 10 + 1e-12:
                raise ValueError("missing sector or azimuth gap larger than 10 degrees")
            slope = abs(height - heights[i - 1]) / delta
            _finite("skyline slope", slope)
            slopes.append(slope)
        object.__setattr__(self, "bearings", bearings)
        object.__setattr__(self, "heights", heights)
        object.__setattr__(self, "maximum_slope", max(slopes))

    @property
    def apparent(self) -> bool:
        """Keep the optical meaning of heliacal horizon samples."""
        return isinstance(self.samples, PhysicalHorizonProfile)

    def altitude_at(self, azimuth_deg: float) -> float:
        """Circular linear interpolation including the north seam."""
        _finite("azimuth_deg", azimuth_deg)
        if self.apparent:
            return self.samples.apparent_altitude_at(azimuth_deg)
        az = azimuth_deg % 360
        i = bisect_right(self.bearings, az) - 1
        j = (i + 1) % len(self.bearings)
        span = self.bearings[j] - self.bearings[i] + (0 if j else 360)
        fraction = ((az - self.bearings[i]) % 360) / span
        return self.heights[i] + fraction * (self.heights[j] - self.heights[i])


def register_apparent_skyline(profile: PhysicalHorizonProfile, site: ObserverSite, *,
                              resolution_deg: float, uncertainty_deg: float) -> RegisteredSkyline:
    """Bind an existing physical horizon to its observer without relabeling it."""
    return RegisteredSkyline(site, resolution_deg, uncertainty_deg, profile.profile_id,
                             profile.source_id, profile.source_receipt_sha256, profile)


@dataclass(frozen=True, slots=True)
class LocalHorizon:
    """One complete boundary. Water height is measured at the eye independently."""

    kind: Literal["level", "constant", "sea", "profile"] = "level"
    altitude_deg: float | None = None
    eye_above_water_m: float | None = None
    sphere_radius_m: float | None = None
    source: str = "caller"
    skyline: RegisteredSkyline | None = None
    vertical: str = "WGS84_normal"
    angle_type: Literal["geometric", "apparent"] = "geometric"

    def __post_init__(self) -> None:
        _label("source", self.source)
        if self.vertical != "WGS84_normal":
            raise ValueError("incompatible local vertical")
        if (self.kind == "profile") != (self.skyline is not None):
            raise ValueError("profile requires exactly one registered skyline")
        if self.skyline is not None and not isinstance(self.skyline, RegisteredSkyline):
            raise TypeError("expected RegisteredSkyline")
        if self.angle_type not in ("geometric", "apparent"):
            raise ValueError("unknown horizon angle type")
        if self.kind == "sea" and self.angle_type != "geometric":
            raise ValueError("the spherical sea horizon is airless only")
        if self.skyline and self.skyline.apparent != (self.angle_type == "apparent"):
            raise ValueError("skyline and boundary angle types must match")
        required = {"level": set(), "profile": set(), "constant": {"altitude_deg"},
                    "sea": {"eye_above_water_m", "sphere_radius_m"}}
        supplied = {k for k in ("altitude_deg", "eye_above_water_m", "sphere_radius_m")
                    if getattr(self, k) is not None}
        if self.kind not in required or supplied != required[self.kind]:
            raise ValueError("supply exactly the inputs for one local horizon")
        for name in supplied:
            _finite(name, getattr(self, name))
        if self.kind == "constant" and not -90 < self.altitude_deg < 90:
            raise ValueError("constant altitude must be inside (-90, 90)")
        if self.kind == "sea" and (self.eye_above_water_m < 0 or self.sphere_radius_m <= 0):
            raise ValueError("sea requires nonnegative eye height and positive radius")

    def altitude_at(self, azimuth_deg: float) -> float:
        """Return the signed boundary angle with no added solar or atmospheric term."""
        _finite("azimuth_deg", azimuth_deg)
        if self.skyline is not None:
            return self.skyline.altitude_at(azimuth_deg)
        if self.kind == "constant":
            return self.altitude_deg
        if self.kind == "sea":
            ratio = self.eye_above_water_m / self.sphere_radius_m
            return -math.degrees(math.atan(math.sqrt(ratio * (2 + ratio))))
        return 0.0

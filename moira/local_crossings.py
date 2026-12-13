"""Local line-of-sight contacts, independent of almanac rise/set conventions."""

from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
import math
from typing import Literal

from ._ephemeris_time import _ephemeris_delta_t
from ._local_disc import LimitingRay, limiting_ray
from ._local_optics import boundary_map
from ._sky_refraction import _apply_column
from ._visibility_event_solver import (
    ScalarEvaluation, ScalarLipschitzCertificate, ScalarSearchPolicy, scan_scalar_interval,
)
from .constants import MOON_RADIUS_KM, SUN_RADIUS_KM
from .coordinates import equatorial_to_horizontal
from .eclipse_geometry import apparent_radius
from .heliacal import _physical_directional_horizon_signal
from .julian import _resolve_delta_t_for_ut1
from .local_horizon import LocalHorizon
from .observer import Atmosphere, ObserverSite, _finite, _label, station_direction_at
from .polar_motion import PolarMotionRegistry
from .rise_set import (
    _body_ra_dec, _lst, _resolve_planet_name, _validate_star_product,
)
from .spk_reader import KernelReader, OutOfRangeError, get_active_reader, use_reader_override

_DAY = 86400.0
_POLICY = ScalarSearchPolicy(
    scan_step_days=1 / 48, adaptive_minimum_step_days=30 / _DAY,
    root_time_tolerance_days=0.02 / _DAY, root_value_tolerance=2e-7,
    curvature_tolerance=1.0, near_zero_tolerance=1e-4,
)


@dataclass(frozen=True, slots=True)
class LocalCrossingRequest:
    """One fixed observer and sky product over a half-open UT1 interval."""

    body: str
    site: ObserverSite
    horizon: LocalHorizon
    start_jd_ut1: float
    end_jd_ut1: float
    star_product: Literal["astrometric", "apparent"] = "astrometric"
    criterion: Literal["center", "any_disc", "full_disc"] = "center"
    atmosphere: Atmosphere | None = None
    max_evaluations: int = 8192

    def __post_init__(self) -> None:
        if not isinstance(self.site, ObserverSite) or not isinstance(self.horizon, LocalHorizon):
            raise TypeError("expected ObserverSite and LocalHorizon")
        _label("body", self.body)
        _validate_star_product(self.star_product)
        _finite("start_jd_ut1", self.start_jd_ut1)
        _finite("end_jd_ut1", self.end_jd_ut1)
        if not 0 < self.end_jd_ut1 - self.start_jd_ut1 <= 2:
            raise ValueError("require increasing UT1 endpoints at most two days apart")
        if type(self.max_evaluations) is not int or not 1 <= self.max_evaluations <= 32768:
            raise ValueError("max_evaluations must be an integer in [1, 32768]")
        skyline = self.horizon.skyline
        if skyline is not None:
            if skyline.site != self.site:
                raise ValueError("skyline belongs to another station or eye")
        if (self.atmosphere is not None) != (self.horizon.angle_type == "apparent"):
            raise ValueError("apparent sky and apparent boundary require one station atmosphere")
        if self.atmosphere is not None:
            if not isinstance(self.atmosphere, Atmosphere):
                raise TypeError("expected Atmosphere")
            self.atmosphere.ray_arguments(self.site)
        planet = _resolve_planet_name(self.body)
        if self.criterion not in ("center", "any_disc", "full_disc"):
            raise ValueError("unsupported local crossing criterion")
        if self.criterion != "center" and planet not in ("Sun", "Moon"):
            raise ValueError("circular limb is supported only for the Sun and Moon")
        if planet is not None:
            if self.star_product != "astrometric":
                raise ValueError("star_product applies only to stars")
            self.site.chart_arguments()
        object.__setattr__(self, "body", planet or self.body.strip())


@dataclass(frozen=True, slots=True)
class LocalClearance:
    """One geometric center and the angular clearance at its true bearing."""

    jd_ut1: float
    azimuth_deg: float | None
    geometric_altitude_deg: float | None
    distance_km: float | None
    boundary_deg: float | None
    clearance_deg: float | None
    reason: str | None = None
    angular_radius_deg: float | None = None
    limiting_ray: LimitingRay | None = None
    optical_status: str = "disabled"
    apparent_altitude_deg: float | None = None
    apparent_boundary_deg: float | None = None
    apparent_limb_altitude_deg: float | None = None


@dataclass(frozen=True, slots=True)
class LocalContact:
    """A witnessed contact and its numerical UT1 enclosure."""

    kind: Literal["entry", "exit", "touch"]
    point: LocalClearance
    lower_jd_ut1: float
    upper_jd_ut1: float
    timing_uncertainty_s: float | None = None


@dataclass(frozen=True, slots=True)
class LocalInterval:
    """UT1 span with an optional reason for missing information."""

    start_jd_ut1: float
    end_jd_ut1: float
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class LocalProvenance:
    """Calculation identity and the Earth orientation at the interval start."""

    kernel: str | None
    product: str
    start_tt_minus_ut1_s: float
    polar_motion_arcsec: tuple[float, float]
    maximum_signal_rate_per_day: float
    rate_receipt_sha256: str
    kernel_sha256: str | None
    polar_motion_status: str
    eye_ellipsoidal_m: float | None
    eye_orthometric_m: float | None
    delta_t_source: str
    time_scale: str = "UT1"
    root_time_tolerance_s: float = _POLICY.root_time_tolerance_days * _DAY
    method: str = "moira.local-crossings.v1"


@dataclass(frozen=True, slots=True)
class LocalCrossingResult:
    """All owned contacts with clear and unresolved intervals in time order."""

    request: LocalCrossingRequest
    contacts: tuple[LocalContact, ...]
    clear_intervals: tuple[LocalInterval, ...]
    unresolved: tuple[LocalInterval, ...]
    initial_state: str
    final_state: str
    completeness: str
    evaluation_count: int
    provenance: LocalProvenance
    initial_point: LocalClearance | None
    final_point: LocalClearance | None


def _reader_for(request, reader):
    active = reader if reader is not None else get_active_reader()
    if active is None and (_resolve_planet_name(request.body) or request.star_product == "apparent"):
        raise ValueError("an active or explicit planetary reader is required")
    return active


def _direction(request, jd, reader):
    site = request.site
    if _resolve_planet_name(request.body):
        pos = station_direction_at(request.body, jd, site, reader=reader)
        return pos.azimuth, pos.altitude, pos.distance
    # Retain the two named stellar event products and their clock convention.
    ra, dec = _body_ra_dec(jd, request.body, star_product=request.star_product)
    az, alt = equatorial_to_horizontal(ra, dec, _lst(jd, site.longitude_deg), site.latitude_deg)
    return az, alt, None


def _reported(point, mapping):
    """Forward rays are evidence only. Never substitute an airless fallback."""
    if mapping.reason:
        return replace(point, optical_status=mapping.reason)
    if mapping.column is None or point.geometric_altitude_deg is None:
        return point
    ray = _apply_column(point.geometric_altitude_deg, mapping.column)
    limb = None
    if point.limiting_ray:
        edge = _apply_column(point.limiting_ray.limb_altitude_deg, mapping.column)
        if edge.status == "applied":
            limb = edge.altitude_deg
    return replace(point, optical_status=ray.status,
                   apparent_altitude_deg=ray.altitude_deg if ray.status == "applied" else None,
                   apparent_limb_altitude_deg=limb)


def _point(request, jd, reader, mapping):
    center = _center(request, jd, reader)
    if mapping.reason:
        return replace(center, boundary_deg=None, clearance_deg=None, reason=mapping.reason,
                       apparent_boundary_deg=center.boundary_deg)
    if mapping.column is not None and not center.reason:
        effective = mapping.geometric(center.boundary_deg)
        center = replace(center, boundary_deg=effective, apparent_boundary_deg=center.boundary_deg,
                         clearance_deg=center.geometric_altitude_deg - effective)
    if request.criterion == "center" or center.reason:
        return center
    physical = SUN_RADIUS_KM if request.body == "Sun" else MOON_RADIUS_KM
    if center.distance_km is None or not math.isfinite(center.distance_km) or center.distance_km <= physical:
        return replace(center, clearance_deg=None, reason="invalid_topocentric_distance")
    radius = apparent_radius(physical, center.distance_km)
    any_disc = request.criterion == "any_disc"
    ray = limiting_ray(request.horizon, center.azimuth_deg, center.geometric_altitude_deg,
                       radius, any_disc, mapping)
    if ray is None:
        return replace(center, clearance_deg=None, reason="distance_budget")
    clearance = ray.signed_distance_deg + (radius if any_disc else -radius)
    return replace(center, angular_radius_deg=radius, limiting_ray=ray, clearance_deg=clearance)


def _center(request, jd, reader):
    try:
        az, altitude, distance = _direction(request, jd, reader)
    except OutOfRangeError:
        return LocalClearance(jd, None, None, None, None, None, "outside_ephemeris")
    if altitude is None or not math.isfinite(altitude):
        return LocalClearance(jd, None, None, None, None, None, "missing_direction")
    if abs(altitude) == 90:
        # All admitted skylines are strictly below zenith and above nadir.
        # Report the limiting vertical clearance without inventing an azimuth.
        skyline = request.horizon.skyline
        limit = (max if altitude > 0 else min)(skyline.heights) if skyline else request.horizon.altitude_at(0)
        return LocalClearance(jd, None, altitude, distance, limit, altitude - limit)
    if az is None or not math.isfinite(az):
        return LocalClearance(jd, None, altitude, distance, None, None, "undefined_azimuth")
    boundary = request.horizon.altitude_at(az)
    return LocalClearance(jd, az, altitude, distance, boundary, altitude - boundary)


def local_clearance_at(request: LocalCrossingRequest, jd_ut1: float, *,
                       reader: KernelReader | None = None) -> LocalClearance:
    """Use the event evaluator at one instant, including either interval limit."""
    _finite("jd_ut1", jd_ut1)
    if not request.start_jd_ut1 <= jd_ut1 <= request.end_jd_ut1:
        raise ValueError("instant outside requested interval")
    active = _reader_for(request, reader)
    with use_reader_override(active):
        mapping = boundary_map(request)
        return _reported(_point(request, jd_ut1, active, mapping), mapping)


def _state(point):
    if point is None or point.clearance_deg is None:
        return "unresolved"
    if point.clearance_deg == 0:
        return "contact"
    return "clear" if point.clearance_deg > 0 else "obstructed"


def _kinematic_limits(planet):
    return {"Sun": (40, 140e6), "Moon": (3, 300000)}.get(planet, (130, 20e6))


def _certificate(request, mapping):
    # A conditional kinematic envelope, separate from the heliacal pack.
    # See docs/local-horizon.md for the hypotheses and units.
    planet = _resolve_planet_name(request.body)
    speed, distance = _kinematic_limits(planet)
    motion = math.degrees(speed * _DAY / distance) if planet else 16.0
    rate = 362 + 2 + motion
    skyline = request.horizon.skyline
    if request.criterion != "center":
        # Signed distance to a fixed boundary is 1-Lipschitz in angular
        # displacement. Add the absolute derivative of asin(R/d).
        radius = SUN_RADIUS_KM if planet == "Sun" else MOON_RADIUS_KM
        rate += motion * radius / math.sqrt(distance**2 - radius**2)
    elif skyline:
        # Gradient of z - hypot(x,y) tan(B(az)). Azimuth becomes
        # singular at the pole, but its 1/cos(alt) factor cancels.
        tangent = max(abs(math.tan(math.radians(mapping.geometric(h)))) for h in skyline.heights)
        factor = math.hypot(tangent, (1 + tangent**2) * skyline.maximum_slope * mapping.slope_limit)
        rate *= 1 + factor
    receipt = (f"local-motion-v1|362|2|{planet or request.star_product}|{request.criterion}|"
               f"{speed}|{distance}|{motion!r}|{rate!r}")
    return ScalarLipschitzCertificate("local-motion-v1", rate,
                                      hashlib.sha256(receipt.encode()).hexdigest())


def _signal(request, p):
    if (p.reason or p.clearance_deg == 0 or request.horizon.skyline is None
            or request.criterion != "center"):
        return p.clearance_deg
    return math.degrees(_physical_directional_horizon_signal(
        p.geometric_altitude_deg, p.boundary_deg,
    ))


class _BudgetExceeded(Exception):
    """The per-request evaluation limit has been reached."""


def _clock_source(jd, reader):
    """Resolve the planetary clock owner even when the facade uses a pool."""
    if reader is None:
        raw = _resolve_delta_t_for_ut1(jd)
        return raw.seconds, raw.source_product, None, None
    bound = _ephemeris_delta_t(jd, reader)
    resolve = getattr(reader, "_ephemeris_kernel_identity_at", None)
    identity = resolve(jd + bound.seconds / _DAY) if callable(resolve) else None
    label = identity.planetary_ephemeris if identity else getattr(reader, "ephemeris", None)
    # A pool may contain supplemental SPKs or several versions of one
    # solution. Do not attribute a single file hash to an ambiguous source.
    hashes = set()
    for candidate in getattr(reader, "_readers", (reader,)):
        if identity is None or getattr(candidate, "_kernel_identity", None) != identity:
            continue
        source = getattr(candidate, "_source_identity", None)
        owner = getattr(candidate, "_ephemeris_kernel_identity_at", None)
        if source is not None and callable(owner) and owner(jd + bound.seconds / _DAY) == identity:
            hashes.add(source.sha256)
    return bound.seconds, bound.raw.source_product, label, next(iter(hashes)) if len(hashes) == 1 else None


def _scan(request, reader):
    start, end = request.start_jd_ut1, request.end_jd_ut1
    mapping = boundary_map(request)
    certificate = _certificate(request, mapping)
    polar = PolarMotionRegistry.polar_motion_at(start)
    eop = PolarMotionRegistry._data
    polar_status = "zero_fallback" if not eop else (
        "interpolated" if eop[0][0] <= start - 2400000.5 and end - 2400000.5 <= eop[-1][0]
        else "endpoint_clamped"
    )
    delta_t, source, label, sha = _clock_source(start, reader)
    provenance = LocalProvenance(
        label,
        "topocentric" if _resolve_planet_name(request.body) else request.star_product,
        delta_t,
        polar,
        certificate.maximum_absolute_rate_per_day, certificate.source_receipt_sha256,
        sha, polar_status, request.site.eye_ellipsoidal_m, request.site.eye_orthometric_m, source,
    )
    # The closure fixes reader, site, product, horizon and conventions for this call.
    cache: dict[float, LocalClearance] = {}

    def point(jd):
        if jd not in cache:
            if len(cache) >= request.max_evaluations:
                raise _BudgetExceeded
            cache[jd] = _point(request, jd, reader, mapping)
        return cache[jd]

    def evaluate(jd):
        p = point(jd)
        return ScalarEvaluation(jd, _signal(request, p), p.reason)

    def endpoint(t):
        return _reported(cache[t], mapping) if t in cache else None

    def incomplete(reason):
        return LocalCrossingResult(request, (), (), (LocalInterval(start, end, reason),),
                                   _state(cache.get(start)), _state(cache.get(end)), "unresolved",
                                   len(cache), provenance, endpoint(start), endpoint(end))

    if mapping.reason:
        point(start)
        if request.max_evaluations >= 2:
            point(end)
        return incomplete(mapping.reason)
    try:
        scan = scan_scalar_interval(evaluate, start, end, policy=_POLICY, certificate=certificate)
        if _resolve_planet_name(request.body):
            _, distance_floor = _kinematic_limits(request.body)
            if any(p.distance_km is not None and p.distance_km < distance_floor for p in cache.values()):
                return incomplete("distance_outside_motion_bound")
        gaps = [LocalInterval(g.start_jd_ut, g.end_jd_ut, ",".join(g.reasons)) for g in scan.gaps]
        for interval in scan.unresolved_intervals:
            if not any(g.start_jd_ut1 <= interval.start_jd_ut and
                       interval.end_jd_ut <= g.end_jd_ut1 for g in gaps):
                gaps.append(LocalInterval(interval.start_jd_ut, interval.end_jd_ut, interval.reason))
        merged = []
        for gap in sorted(gaps, key=lambda g: g.start_jd_ut1):
            if merged and gap.start_jd_ut1 <= merged[-1].end_jd_ut1:
                last = merged.pop()
                reasons = set((last.reason + "," + gap.reason).split(","))
                if len(reasons) > 1:
                    reasons.discard("non_evaluable_certificate_endpoint")
                gap = LocalInterval(last.start_jd_ut1, max(gap.end_jd_ut1, last.end_jd_ut1),
                                    ",".join(sorted(reasons)))
            merged.append(gap)
        gaps = merged
        for a, b in zip(scan.samples, scan.samples[1:]):
            if a.evaluable and b.evaluable and abs(a.value - b.value) > (
                certificate.maximum_absolute_rate_per_day * (b.jd_ut - a.jd_ut) + 1e-6
            ):
                return incomplete("motion_bound_exceeded")
        contacts = []
        for root in scan.roots:
            jd = root.jd_ut
            if jd >= end:
                continue
            enclosure = next((e for e in scan.root_enclosures
                              if e.start_jd_ut - _POLICY.root_time_tolerance_days <= jd
                              <= e.end_jd_ut + _POLICY.root_time_tolerance_days), None)
            if enclosure is None:
                continue
            kind = {"negative_to_positive": "entry", "positive_to_negative": "exit",
                    "tangent": "touch"}[root.direction]
            lo, hi = enclosure.start_jd_ut, enclosure.end_jd_ut
            if kind == "touch" and (root.residual > 1e-12 or (
                request.criterion != "center" and request.horizon.skyline
                and request.horizon.skyline.maximum_slope > 0
            )):
                # A small residual is insufficient evidence of a tangent.
                gaps.append(LocalInterval(lo, hi, "indeterminate_graze"))
                continue
            if jd == start and point(jd).clearance_deg == 0:
                # The preceding sample serves only to distinguish a boundary
                # touch from an entry. Ownership remains with this interval.
                before = point(start - 0.1 / _DAY).clearance_deg
                after = point(min(end, start + 0.1 / _DAY)).clearance_deg
                if before is not None and after is not None and before * after > 0:
                    kind = "touch"
            uncertainty = None
            skyline = request.horizon.skyline
            if skyline and kind != "touch":
                a, b = max(start, jd - 0.5 / _DAY), min(end, jd + 0.5 / _DAY)
                left, right = point(a).clearance_deg, point(b).clearance_deg
                if left is not None and right is not None and left != right:
                    # The margin lives in airless degrees. For an apparent
                    # survey bound its uncertainty through the inverse map.
                    error = skyline.uncertainty_deg * mapping.slope_limit
                    uncertainty = error * (b - a) * _DAY / abs(right - left)
            contacts.append(LocalContact(kind, _reported(point(jd), mapping),
                                         min(lo, jd), max(hi, jd), uncertainty))
        gaps.sort(key=lambda g: g.start_jd_ut1)
        cuts = {start, end, *(c.point.jd_ut1 for c in contacts)}
        for gap in gaps:
            cuts.update((gap.start_jd_ut1, gap.end_jd_ut1))
        ordered = sorted(cuts)
        clear = []
        for a, b in zip(ordered, ordered[1:]):
            if any(g.start_jd_ut1 < b and g.end_jd_ut1 > a for g in gaps):
                continue
            if _state(point((a + b) / 2)) == "clear":
                clear.append(LocalInterval(a, b))
        return LocalCrossingResult(request, tuple(contacts), tuple(clear), tuple(gaps),
                                   _state(point(start)), _state(point(end)),
                                   "unresolved" if gaps else "enclosed_under_rate_bound",
                                   len(cache), provenance, endpoint(start), endpoint(end))
    except _BudgetExceeded:
        return incomplete("evaluation_budget")
    except ValueError as exc:
        if str(exc) == "scalar became non-evaluable inside a root bracket":
            return incomplete("gap_in_root_bracket")
        raise


def find_local_crossings(request: LocalCrossingRequest, *,
                         reader: KernelReader | None = None) -> LocalCrossingResult:
    """Search [start, end) in UT1 without invoking almanac threshold policies."""
    active = _reader_for(request, reader)
    with use_reader_override(active):
        return _scan(request, active)

"""
Moira - planets.py
Planetary position surfaces for geocentric, topocentric, barycentric,
heliocentric, and relative-body products.

Boundary: owns the public pipeline from reader-supplied state vectors to
PlanetData, SkyPosition, HeliocentricData, and CartesianPosition vessels.
Delegates kernel access and contextual reader routing to spk_reader,
coordinate transforms to coordinates, and TT/LST support to julian. Does not
own houses, aspects, or presentation formatting.

Public surface:
    PlanetData, PlanetRelativeReductionTruth, PlanetRelativeWithTruth,
    SkyPosition, HeliocentricData, CartesianPosition,
    planet_at(), sky_position_at(), all_planets_at(),
    heliocentric_planet_at(), all_heliocentric_at(), sun_longitude(),
    planet_relative_to(), planet_relative_to_with_truth(),
    next_heliocentric_transit()

    DeltaTPolicy is threaded through planet_at(), sky_position_at(), and
    all_planets_at() via delta_t_policy=.

Import-time side effects: None

External dependency assumptions:
    - A KernelReader must be supplied explicitly or be active through the
      facade/contextual reader layer for the surfaces that call
      get_active_reader().
    - The published runtime uses Moira's native SPK reader.  Kernel resources
      remain caller- or facade-bound; planets.py performs no download at
      import time.

Substrate numerical boundary:
    The Python fallback path and the native C++ path (_moira_native) are not
    required to produce bit-identical results.  The C++ compiler may emit
    Fused Multiply-Add (FMA) instructions or use extended-precision registers
    that group floating-point additions differently from the sequential Python
    loops (e.g. _prefill_npe_public_vector_cache, _npe_batch_barycentric_positions).
    Because floating-point addition is non-associative, these differences are
    irreducible without disabling hardware-level optimisations that exist for
    legitimate performance reasons.  The resulting discrepancy is at the
    micro-arcsecond level — well within the interpolation noise of any SPK
    segment — and carries no astrological significance.  Callers that require
    reproducible cross-substrate agreement should always pin to one execution
    path via the reader backend selection, not rely on numerical identity
    between the two paths.
"""

from __future__ import annotations

import math
import threading
import warnings
from dataclasses import dataclass, field
from collections import OrderedDict
from collections.abc import Callable, Iterable
from enum import Enum

try:
    from . import moira_native as _moira_native
except ImportError:
    _moira_native = None

from .constants import (
    Body, NAIF_ROUTES, DEG2RAD, RAD2DEG, sign_of, KM_PER_AU,
)
from .coordinates import (
    Vec3, vec_add, vec_sub, vec_norm, mat_vec_mul, mat_mul,
    icrf_to_ecliptic, icrf_to_equatorial, equatorial_to_horizontal, equatorial_to_ecliptic,
    normalize_degrees, precession_matrix_equatorial, nutation_matrix_equatorial,
    icrf_to_true_ecliptic, nutation_matrix_from_terms,
)
from .obliquity import mean_obliquity, true_obliquity, nutation as _nutation
from .julian import local_sidereal_time, DeltaTPolicy, tdb_to_tt, tt_to_tdb, _tt_to_tdb_split
from ._ephemeris_time import _bind_ephemeris_time, _ut1_to_ephemeris_tt
from .spk_reader import (
    get_active_reader, get_reader, KernelPool, KernelReader, SpkReader,
    MissingKernelError, OutOfRangeError,
    _INPOP19A_EARTH_ROUTE, _INPOP19A_MOON_ROUTE, _reader_uses_inpop19a,
)
from .small_body_identity import SmallBodyFamily, resolve_small_body_identity
from .corrections import (
    _iterate_light_time, _observer_position_icrf, _observer_velocity_icrf,
    apply_light_time, apply_aberration, apply_deflection,
    apply_refraction, SCHWARZSCHILD_RADII,
    topocentric_correction, apply_diurnal_aberration, C_KM_PER_DAY,
)


# PlanetData.speed is the time derivative of the canonical geocentric
# ecliptic longitude product.  A 0.002-day symmetric step is large enough to
# avoid floating-point cancellation in the apparent-place correction stack
# while remaining stable through planetary station searches.  This is public
# because downstream event searches must be able to report the exact speed
# witness they consume instead of copying an implementation-private number.
PLANET_LONGITUDE_RATE_SAMPLE_HALF_SPAN_DAYS = 2.0e-3
_LONGITUDE_RATE_STEP_DAYS = PLANET_LONGITUDE_RATE_SAMPLE_HALF_SPAN_DAYS

__all__ = [
    "PlanetData",
    "PLANET_LONGITUDE_RATE_SAMPLE_HALF_SPAN_DAYS",
    "PlanetReductionBreakdown",
    "PlanetReductionStage",
    "SkyPosition",
    "HeliocentricData",
    "CartesianPosition",
    "planet_reduction_breakdown_at",
    "planet_at",
    "sky_position_at",
    "all_planets_at",
    "heliocentric_planet_at",
    "all_heliocentric_at",
    "sun_longitude",
    "PlanetRelativeReductionTruth",
    "PlanetRelativeWithTruth",
    "planet_relative_to",
    "planet_relative_to_with_truth",
    "next_heliocentric_transit",
    "HeliocentricTransitNotFoundError",
    "approx_year",
]

# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------

@dataclass(slots=True, frozen=True)
class PlanetData:
    """
    RITE: The Planetary Data Vessel

    THEOREM: PlanetData serves as the read-only result vessel for a single
        ecliptic position computation, carrying longitude, latitude, distance,
        speed, and derived sign data for one celestial body.

    RITE OF PURPOSE:
        PlanetData is the canonical output type of planet_at(),
        all_planets_at(), and planet_relative_to(). It exists to give callers
        a single, self-contained object that encodes the ecliptic coordinate
        result chosen by the calling surface: raw longitude/latitude,
        separation, daily motion, retrograde flag, and pre-computed zodiacal
        sign data.

    LAW OF OPERATION:
        Responsibilities:
            - Hold the ecliptic longitude, latitude, distance, and daily speed
              for one body at one instant.
            - Derive and store the zodiacal sign, sign symbol, and degree
              within sign via __post_init__.
            - Expose longitude_dms and distance_au as convenience properties.
            - Preserve whether the source planetary path was topocentric via
              is_topocentric when that concept applies.
        Non-responsibilities:
            - Does not compute positions; it only stores them.
            - Does not perform coordinate transforms or time conversions.
            - Does not validate that longitude is in [0, 360) - callers
              are responsible for normalisation before construction.
        Dependencies:
            - sign_of() from constants must be importable at construction time.
        Structural invariants:
            - sign, sign_symbol, and sign_degree are always consistent with
              longitude after __post_init__ completes.
            - retrograde is always True iff speed < 0.
        Behavioral invariants:
            - All fields are set at construction time and never mutated
              after __post_init__ returns.
        Failure behavior:
            - Raises whatever sign_of() raises if longitude is out of range.

    Canon: None (No applicable canon)

    [MACHINE_CONTRACT v1]
    {
      "scope": "class",
      "id": "moira.planets.PlanetData",
      "risk": "high",
      "api": {
        "frozen": ["longitude", "latitude", "distance", "speed", "retrograde",
                   "is_topocentric", "ephemeris", "frame", "sign", "sign_symbol", "sign_degree",
                   "longitude_dms", "distance_au"],
        "internal": []
      },
      "state": {"mutable": false, "owners": ["PlanetData"]},
      "effects": {"signals_emitted": [], "io": []},
      "concurrency": {"thread": "pure_computation", "cross_thread_calls": "safe_read_only"},
      "failures": {"policy": "raise"},
      "succession": {"stance": "terminal"},
      "agent": {"autofix": "allowed", "requires_human_for": ["api_change"]}
    }
    [/MACHINE_CONTRACT]
    """

    name:           str
    longitude:      float          # ecliptic longitude, degrees [0, 360)
    latitude:       float          # ecliptic latitude, degrees
    distance:       float          # distance from Earth, km
    speed:          float          # daily motion in longitude, degrees/day (always geocentric rate)
    retrograde:     bool           # True when speed < 0
    is_topocentric: bool = False   # True when topocentric parallax has been applied
    ephemeris: str | None = field(default=None, compare=False, kw_only=True)
    frame: str = field(default="ecliptic", compare=False, kw_only=True)
    sign:           str  = field(init=False)
    sign_symbol:    str  = field(init=False)
    sign_degree:    float= field(init=False)

    def __post_init__(self) -> None:
        sign, sign_symbol, sign_degree = sign_of(self.longitude)
        object.__setattr__(self, "sign", sign)
        object.__setattr__(self, "sign_symbol", sign_symbol)
        object.__setattr__(self, "sign_degree", sign_degree)

    @property
    def longitude_dms(self) -> tuple[int, int, float]:
        """Longitude within sign as (degrees, minutes, seconds)."""
        d = self.sign_degree
        deg = int(d)
        min_frac = (d - deg) * 60
        m = int(min_frac)
        s = round((min_frac - m) * 60, 9)
        if s >= 60.0:
            s = 0.0
            m += 1
            if m >= 60:
                m = 0
                deg += 1
        return deg, m, s

    @property
    def distance_au(self) -> float:
        """Distance from Earth in Astronomical Units (AU)."""
        return self.distance / KM_PER_AU

    def __repr__(self) -> str:
        r = "℞" if self.retrograde else ""
        deg, m, s = self.longitude_dms
        return (f"{self.name}: {deg}°{m:02d}′{s:04.1f}″ {self.sign} {self.sign_symbol}"
                f"  ({self.longitude:.4f}°) {r}  Δ={self.speed:+.4f}°/d")


@dataclass(slots=True, frozen=True)
class PlanetRelativeReductionTruth:
    """Complete center, frame, correction, clock, and source identity."""

    body: str
    center_body: str
    jd_ut1: float
    jd_tt: float
    jd_tdb: float
    delta_t_seconds: float
    delta_t_source_product: str
    delta_t_retarget_mode: str
    delta_t_correction_seconds: float
    tdb_minus_tt_seconds: float
    kernel_identity: str
    planetary_ephemeris: str | None
    lunar_ephemeris: str | None
    speed_sample_half_span_days: float
    source_vector_frame: str = "ICRF_barycentric"
    result_frame: str = "true_ecliptic_and_equinox_of_date"
    position_mode: str = "geometric"
    distance_semantics: str = "body_to_center_separation_km"
    light_time_applied: bool = False
    aberration_applied: bool = False
    gravitational_deflection_applied: bool = False
    precession_applied: bool = True
    nutation_applied: bool = True
    topocentric_applied: bool = False
    speed_method: str = "centered_circular_finite_difference"
    speed_sample_timescale: str = "UT1"


@dataclass(slots=True, frozen=True)
class PlanetRelativeWithTruth:
    """Backward-compatible PlanetData paired with its relative-position truth."""

    result: PlanetData
    truth: PlanetRelativeReductionTruth


@dataclass(slots=True, frozen=True)
class SkyPosition:
    """
    RITE: The Sky Position Vessel

    THEOREM: SkyPosition serves as the read-only result vessel for a
        topocentric sky position, carrying right ascension, declination,
        azimuth, altitude, and distance for one body as seen from a specific
        terrestrial observer.

    RITE OF PURPOSE:
        SkyPosition is the canonical output type of sky_position_at(). It
        exists to give callers a single, self-contained object that encodes
        the full topocentric position of a body in both equatorial and
        horizontal coordinate systems, as computed by sky_position_at() after
        the admitted planetary correction stack and optional atmospheric
        refraction.

    LAW OF OPERATION:
        Responsibilities:
            - Hold the topocentric right ascension, declination, azimuth,
              altitude, and distance for one body at one instant.
        Non-responsibilities:
            - Does not compute positions; it only stores them.
            - Does not perform coordinate transforms or time conversions.
            - Does not validate that azimuth is in [0, 360) or altitude
              is in [-90, 90].
        Dependencies:
            - No external dependencies at construction time.
        Structural invariants:
            - All five numeric fields are set at construction time and never
              mutated after __init__ returns.
        Behavioral invariants:
            - All fields are read-only after construction.
        Failure behavior:
            - No vessel-specific validation is performed beyond ordinary
              dataclass construction.

    Canon: None (No applicable canon)

    [MACHINE_CONTRACT v1]
    {
      "scope": "class",
      "id": "moira.planets.SkyPosition",
      "risk": "high",
      "api": {
        "frozen": ["name", "right_ascension", "declination", "azimuth",
                   "altitude", "distance"],
        "internal": []
      },
      "state": {"mutable": false, "owners": ["SkyPosition"]},
      "effects": {"signals_emitted": [], "io": []},
      "concurrency": {"thread": "pure_computation", "cross_thread_calls": "safe_read_only"},
      "failures": {"policy": "raise"},
      "succession": {"stance": "terminal"},
      "agent": {"autofix": "allowed", "requires_human_for": ["api_change"]}
    }
    [/MACHINE_CONTRACT]
    """

    name: str
    right_ascension: float   # degrees
    declination: float       # degrees
    azimuth: float           # degrees, north=0 east=90
    altitude: float          # degrees
    distance: float          # km

    def __repr__(self) -> str:
        return (
            f"SkyPosition({self.name!r}, RA={self.right_ascension:.5f}°, "
            f"Dec={self.declination:.5f}°, Az={self.azimuth:.5f}°, "
            f"Alt={self.altitude:.5f}°)"
        )


# ---------------------------------------------------------------------------
# Heliocentric result dataclass
# ---------------------------------------------------------------------------

@dataclass(slots=True, frozen=True)
class HeliocentricData:
    """
    RITE: The Heliocentric Data Vessel

    THEOREM: HeliocentricData serves as the read-only result vessel for a
        single heliocentric ecliptic position computation, carrying longitude,
        latitude, distance, speed, and derived sign data for one body
        measured from the Sun.

    RITE OF PURPOSE:
        HeliocentricData is the canonical output type of
        heliocentric_planet_at() and all_heliocentric_at(). It exists to
        give callers a self-contained object encoding the Sun-centred
        position of a body in the true-of-date ecliptic frame, mirroring
        the structure of PlanetData for the heliocentric case. Without it,
        callers would need to interpret raw ICRF vectors themselves.

    LAW OF OPERATION:
        Responsibilities:
            - Hold the heliocentric ecliptic longitude, latitude, distance,
              and daily speed for one body at one instant.
            - Derive and store the zodiacal sign, sign symbol, and degree
              within sign via __post_init__.
            - Expose distance_au as a convenience property.
        Non-responsibilities:
            - Does not compute positions; it only stores them.
            - Does not perform coordinate transforms or time conversions.
            - Does not validate that longitude is in [0, 360).
        Dependencies:
            - sign_of() from constants must be importable at construction time.
        Structural invariants:
            - sign, sign_symbol, and sign_degree are always consistent with
              longitude after __post_init__ completes.
            - retrograde is always True iff speed < 0.
        Behavioral invariants:
            - All fields are set at construction time and never mutated
              after __post_init__ returns.
        Failure behavior:
            - Raises whatever sign_of() raises if longitude is out of range.

    Canon: None (No applicable canon)

    [MACHINE_CONTRACT v1]
    {
      "scope": "class",
      "id": "moira.planets.HeliocentricData",
      "risk": "high",
      "api": {
        "frozen": ["longitude", "latitude", "distance", "speed", "retrograde",
                   "sign", "sign_symbol", "sign_degree", "distance_au"],
        "internal": []
      },
      "state": {"mutable": false, "owners": ["HeliocentricData"]},
      "effects": {"signals_emitted": [], "io": []},
      "concurrency": {"thread": "pure_computation", "cross_thread_calls": "safe_read_only"},
      "failures": {"policy": "raise"},
      "succession": {"stance": "terminal"},
      "agent": {"autofix": "allowed", "requires_human_for": ["api_change"]}
    }
    [/MACHINE_CONTRACT]
    """
    name:        str
    longitude:   float   # heliocentric ecliptic longitude [0, 360)
    latitude:    float   # heliocentric ecliptic latitude
    distance:    float   # distance from Sun, km
    speed:       float   # daily motion in longitude, °/day
    retrograde:  bool    # True when speed < 0
    sign:        str     = field(init=False)
    sign_symbol: str     = field(init=False)
    sign_degree: float   = field(init=False)

    def __post_init__(self) -> None:
        sign, sign_symbol, sign_degree = sign_of(self.longitude)
        object.__setattr__(self, "sign", sign)
        object.__setattr__(self, "sign_symbol", sign_symbol)
        object.__setattr__(self, "sign_degree", sign_degree)

    @property
    def distance_au(self) -> float:
        return self.distance / KM_PER_AU

    def __repr__(self) -> str:
        r = "℞" if self.retrograde else ""
        return (f"[helio] {self.name}: {self.longitude:.4f}°  "
                f"{self.sign} {self.sign_degree:.2f}  "
                f"r={self.distance_au:.4f} AU  {r}")


@dataclass(slots=True, frozen=True)
class CartesianPosition:
    """
    RITE: The Cartesian Position Vessel

    THEOREM: CartesianPosition is the read-only result vessel for a planetary
        position expressed as rectangular coordinates (km) rather than
        ecliptic longitude/latitude.  Both apparent and geometric products are
        returned in the requested mean or true equatorial frame of date; the
        ``apparent`` switch governs physical light-path corrections, not the
        output-frame epoch.

    RITE OF PURPOSE:
        CartesianPosition is returned by planet_at(..., frame='cartesian').
        It exists so callers who need raw rectangular vectors for orbital
        mechanics, numerical integration, or migration from integer flag
        APIs can
        receive a typed, self-describing result instead of a bare tuple.

    LAW OF OPERATION:
        Responsibilities:
            - Hold the rectangular X/Y/Z position in the mean or true
              equatorial frame of date after the selected physical correction
              path and frame rotation.
            - Carry the center and frame labels so callers know the reference.
        Non-responsibilities:
            - Does not compute positions; it only stores them.
            - Does not validate that coordinates are finite or non-zero.
        Dependencies:
            - No external dependencies at construction time.
        Structural invariants:
            - x, y, z are in kilometres.
            - center is 'geocentric' or 'barycentric'.

    Canon: None (No applicable canon)

    [MACHINE_CONTRACT v1]
    {
      "scope": "class",
      "id": "moira.planets.CartesianPosition",
      "risk": "low",
      "api": {"frozen": ["name", "x", "y", "z", "center", "ephemeris"], "internal": []},
      "state": {"mutable": false, "owners": []},
      "effects": {"signals_emitted": [], "io": []},
      "concurrency": {"thread": "pure_computation", "cross_thread_calls": "safe_read_only"},
      "failures": {"policy": "none"},
      "succession": {"stance": "terminal"},
      "agent": {"autofix": "allowed", "requires_human_for": ["api_change"]}
    }
    [/MACHINE_CONTRACT]
    """

    name:   str
    x:      float   # km, mean or true equatorial frame of date
    y:      float   # km
    z:      float   # km
    center: str     # 'geocentric' or 'barycentric'
    ephemeris: str | None = field(default=None, compare=False, kw_only=True)

    def __repr__(self) -> str:
        return (
            f"CartesianPosition({self.name!r}, "
            f"x={self.x:.3f} km, y={self.y:.3f} km, z={self.z:.3f} km, "
            f"center={self.center!r})"
        )


# ---------------------------------------------------------------------------
# Internal: chain SPK segments to get barycentric position
# ---------------------------------------------------------------------------

_VectorCache = dict[tuple[str, str, float], object]
_NPE_ADMITTED_BODIES = (
    Body.SUN,
    Body.MOON,
    Body.MERCURY,
    Body.VENUS,
    Body.MARS,
    Body.JUPITER,
    Body.SATURN,
    Body.URANUS,
    Body.NEPTUNE,
    Body.PLUTO,
)
_NPE_PUBLIC_ROUTE_PAIRS = (
    (0, 10),
    (0, 3),
    (3, 399),
    (3, 301),
    (0, 1),
    (1, 199),
    (0, 2),
    (2, 299),
    (0, 4),
    (0, 5),
    (0, 6),
    (0, 7),
    (0, 8),
    (0, 9),
)
_NPE_BODY_ROUTE_PAIRS = {
    Body.SUN: ((0, 10),),
    Body.MOON: ((0, 3), (3, 301)),
    Body.MERCURY: ((0, 1), (1, 199)),
    Body.VENUS: ((0, 2), (2, 299)),
    Body.MARS: ((0, 4),),
    Body.JUPITER: ((0, 5),),
    Body.SATURN: ((0, 6),),
    Body.URANUS: ((0, 7),),
    Body.NEPTUNE: ((0, 8),),
    Body.PLUTO: ((0, 9),),
}
_NPE_BODY_ROUTE_PUBLIC_INDICES = {
    body: tuple(_NPE_PUBLIC_ROUTE_PAIRS.index(pair) for pair in pairs)
    for body, pairs in _NPE_BODY_ROUTE_PAIRS.items()
}


@dataclass(slots=True)
class _ApparentContext:
    """Internal one-reader, one-JD workspace for shared apparent-path state."""

    jd_tt: float
    reader: KernelReader = field(repr=False)
    apparent: bool
    nutation: bool
    dpsi_deg: float
    deps_deg: float
    obliquity: float
    rot_mat: object | None
    vector_cache: _VectorCache
    earth_ssb: Vec3 | None = None
    earth_vel: Vec3 | None = None
    sun_geocentric: Vec3 | None = None
    jupiter_geocentric: Vec3 | None = None
    saturn_geocentric: Vec3 | None = None


@dataclass(slots=True)
class _PlanetReductionWorkspace:
    """Opaque internal workspace shared by one coherent planetary reduction."""

    context: _ApparentContext
    rate_contexts: tuple[
        _ApparentContext | None,
        _ApparentContext | None,
    ] | None = None


class _NativeAllPlanetsBackend(str, Enum):
    """Internal execution routes for the all-planets public product."""

    PYTHON = "python"
    NATIVE_EVALUATOR = "native_evaluator"
    NATIVE_BATCH = "native_batch"


class _NativeAdmissionReason(str, Enum):
    """Deterministic internal reasons for selecting or declining native work."""

    UNSUPPORTED_BODY_SET = "unsupported_body_set"
    NONDEFAULT_CORRECTION_POLICY = "nondefault_correction_policy"
    NON_GEOCENTRIC_CENTER = "non_geocentric_center"
    TOPOCENTRIC_REQUEST = "topocentric_request"
    CUSTOM_DELTA_T_POLICY = "custom_delta_t_policy"
    UNSUPPORTED_READER_TYPE = "unsupported_reader_type"
    BATCH_CAPABILITY_UNAVAILABLE = "batch_capability_unavailable"
    PUBLIC_ROUTE_UNAVAILABLE = "public_route_unavailable"
    BODY_ROUTE_UNAVAILABLE = "body_route_unavailable"
    RATE_ROUTE_UNAVAILABLE = "rate_route_unavailable"
    ADMITTED_NATIVE_EVALUATOR = "admitted_native_evaluator"
    ADMITTED_NATIVE_BATCH = "admitted_native_batch"


@dataclass(slots=True, frozen=True)
class _NativeAllPlanetsPlan:
    """Prepared explanation of one bulk backend decision and its route inputs."""

    backend: _NativeAllPlanetsBackend
    reason: _NativeAdmissionReason
    public_specs: tuple[tuple[int, int, int], ...] | None = field(
        default=None,
        repr=False,
    )
    body_specs: dict[str, tuple[tuple[int, int, int], ...]] | None = field(
        default=None,
        repr=False,
    )
    epoch_tdb: float | None = None
    rate_specs: tuple[
        tuple[
            float,
            float,
            tuple[tuple[int, int, int], ...],
            dict[str, tuple[tuple[int, int, int], ...]],
        ],
        ...,
    ] = field(default=(), repr=False)
    evaluator: object | None = field(default=None, repr=False, compare=False)
    spk_reader: SpkReader | None = field(default=None, repr=False, compare=False)

    @property
    def admitted(self) -> bool:
        return self.backend is not _NativeAllPlanetsBackend.PYTHON


_HAS_NATIVE_ROTATION = (
    _moira_native is not None
    and hasattr(_moira_native, "rotation_matrix_multiply")
    and hasattr(_moira_native, "rotation_matrix_apply")
)
_NATIVE_EMISSION_ROUTE_ERRORS = (
    (_moira_native.PlanetaryEmissionRouteChanged,)
    if hasattr(_moira_native, "PlanetaryEmissionRouteChanged") else ()
)
# Keep enough one-JD contexts to cover ordinary chart/batch slices without
# evicting them before adjacent same-reader lookups can reuse the work.
_APPARENT_CONTEXT_CACHE_LIMIT = 32
_READER_CACHE_LOCAL_ATTR = "_planetary_context_cache_local"
_READER_CACHE_INIT_LOCK = threading.RLock()
_J2000_ECLIPTIC_OBLIQUITY_DEG = 23.439279444444


@dataclass(slots=True)
class _ReaderThreadCaches:
    """One reader's bounded memoization state for the current Python thread."""

    apparent_contexts: OrderedDict = field(default_factory=OrderedDict)
    planet_calls: OrderedDict = field(default_factory=OrderedDict)


def _reader_thread_caches(reader: KernelReader) -> _ReaderThreadCaches | None:
    """Return reader-namespaced, thread-local caches when attributes are writable."""
    local = getattr(reader, _READER_CACHE_LOCAL_ATTR, None)
    if local is None:
        try:
            with _READER_CACHE_INIT_LOCK:
                local = getattr(reader, _READER_CACHE_LOCAL_ATTR, None)
                if local is None:
                    local = threading.local()
                    setattr(reader, _READER_CACHE_LOCAL_ATTR, local)
        except (AttributeError, TypeError):
            return None
    if not isinstance(local, threading.local):
        return None
    caches = getattr(local, "caches", None)
    if caches is None:
        caches = _ReaderThreadCaches()
        local.caches = caches
    return caches


@dataclass(slots=True, frozen=True)
class PlanetReductionStage:
    """One visible longitude stage in the geocentric apparent reduction path."""

    num: int
    name: str
    note: str
    delta: float | None
    enabled: bool
    ref_pos: float | None = None


@dataclass(slots=True, frozen=True)
class PlanetReductionBreakdown:
    """Ordered per-stage longitude truth for a single planetary reduction."""

    stages: tuple[PlanetReductionStage, ...]
    total_delta_arcsec: float
    stage_longitudes: dict[str, float]
    geocentric_longitude: float


def _reader_apparent_context_cache(reader: KernelReader):
    """Return this thread's apparent-context cache for ``reader``."""
    caches = _reader_thread_caches(reader)
    return None if caches is None else caches.apparent_contexts


def _reader_planet_call_cache(reader: KernelReader):
    """Return this thread's same-JD single-body cache for ``reader``."""
    caches = _reader_thread_caches(reader)
    return None if caches is None else caches.planet_calls


def _validate_apparent_context(
    surface: str,
    context: _ApparentContext,
    *,
    jd_tt: float,
    reader: KernelReader,
    apparent: bool,
    nutation: bool,
) -> None:
    """Reject a private workspace whose provenance cannot serve this call."""
    if not isinstance(context, _ApparentContext):
        raise ValueError(f"{surface}: _context must be an internal _ApparentContext")
    if context.reader is not reader:
        raise ValueError(f"{surface}: _context was built for a different reader")
    if context.jd_tt != jd_tt:
        raise ValueError(
            f"{surface}: _context epoch {context.jd_tt!r} does not match "
            f"jd_tt {jd_tt!r}"
        )
    if context.apparent is not apparent:
        raise ValueError(
            f"{surface}: _context apparent={context.apparent!r} does not match "
            f"apparent={apparent!r}"
        )
    if context.nutation is not nutation:
        raise ValueError(
            f"{surface}: _context nutation={context.nutation!r} does not match "
            f"nutation={nutation!r}"
        )


def _validate_private_workspace_inputs(
    surface: str,
    context: _ApparentContext | None,
    *,
    vector_cache: _VectorCache | None,
    dpsi_deg: float | None = None,
    deps_deg: float | None = None,
    rot_mat=None,
) -> None:
    """Govern retained compatibility hooks instead of accepting unproven state."""
    supplied = (
        vector_cache is not None
        or dpsi_deg is not None
        or deps_deg is not None
        or rot_mat is not None
    )
    if not supplied:
        return
    if context is None:
        raise ValueError(
            f"{surface}: private reduction inputs require a matching _context"
        )
    if vector_cache is not None and vector_cache is not context.vector_cache:
        raise ValueError(f"{surface}: _vector_cache does not belong to _context")
    if dpsi_deg is not None and dpsi_deg != context.dpsi_deg:
        raise ValueError(f"{surface}: _dpsi_deg does not match _context")
    if deps_deg is not None and deps_deg != context.deps_deg:
        raise ValueError(f"{surface}: _deps_deg does not match _context")
    if rot_mat is not None and rot_mat != context.rot_mat:
        raise ValueError(f"{surface}: _rot_mat does not match _context")


def _cached_planet_call_context(
    reader: KernelReader,
    *,
    jd_ut: float,
    apparent: bool,
    nutation: bool,
    delta_t_policy: 'DeltaTPolicy | None',
) -> tuple[float, _ApparentContext] | None:
    """
    Return cached TT/context state for repeated same-reader same-JD lookups.

    DeltaTPolicy is frozen=True and therefore hashable; it is included in the
    cache key so that custom-policy callers benefit from caching equally.
    """
    if not apparent:
        return None
    cache = _reader_planet_call_cache(reader)
    if cache is None:
        return None
    key = (jd_ut, apparent, nutation, delta_t_policy)
    state = cache.get(key)
    if state is not None:
        cache.move_to_end(key)
    return state


def _store_planet_call_context(
    reader: KernelReader,
    *,
    jd_ut: float,
    jd_tt: float,
    apparent: bool,
    nutation: bool,
    context: _ApparentContext,
    delta_t_policy: 'DeltaTPolicy | None',
) -> None:
    """Store repeated same-JD single-body setup on the live reader with a tiny LRU law."""
    if not apparent:
        return
    cache = _reader_planet_call_cache(reader)
    if cache is None:
        return
    key = (jd_ut, apparent, nutation, delta_t_policy)
    cache[key] = (jd_tt, context)
    cache.move_to_end(key)
    while len(cache) > _APPARENT_CONTEXT_CACHE_LIMIT:
        cache.popitem(last=False)


def _cached_apparent_context(
    reader: KernelReader,
    *,
    jd_tt: float,
    apparent: bool,
    nutation: bool,
) -> _ApparentContext | None:
    """Return a cached one-JD apparent context for repeated single-body lookups."""
    if not apparent:
        return None
    cache = _reader_apparent_context_cache(reader)
    if cache is None:
        return None
    key = (jd_tt, apparent, nutation)
    context = cache.get(key)
    if context is not None:
        cache.move_to_end(key)
    return context


def _store_apparent_context(
    reader: KernelReader,
    *,
    jd_tt: float,
    apparent: bool,
    nutation: bool,
    context: _ApparentContext,
) -> None:
    """Store a one-JD apparent context on the live reader with a tiny LRU law."""
    if not apparent:
        return
    cache = _reader_apparent_context_cache(reader)
    if cache is None:
        return
    key = (jd_tt, apparent, nutation)
    cache[key] = context
    cache.move_to_end(key)
    while len(cache) > _APPARENT_CONTEXT_CACHE_LIMIT:
        cache.popitem(last=False)


def _native_python_plan(
    reason: _NativeAdmissionReason,
) -> _NativeAllPlanetsPlan:
    """Return the canonical internal Python-fallback decision."""
    return _NativeAllPlanetsPlan(
        backend=_NativeAllPlanetsBackend.PYTHON,
        reason=reason,
    )


def _resolve_primary_spk_reader(reader: KernelReader, snapshot=None) -> SpkReader | None:
    """Admit one SPK when it owns every direct planetary route in the pool."""
    if isinstance(reader, SpkReader):
        return reader
    if isinstance(reader, KernelPool):
        if snapshot is None:
            with reader._read_lease() as snapshot:
                return _resolve_primary_spk_reader(reader, snapshot)
        primary = reader._primary_planetary_reader(snapshot)
        if isinstance(primary, SpkReader) and _reader_uses_inpop19a(primary):
            return primary
        if isinstance(primary, SpkReader) and all(
            len(sources) == 1 and sources[0][1] is primary
            for sources in (snapshot.pair_readers.get(pair, ()) for pair in _NPE_PUBLIC_ROUTE_PAIRS)
        ):
            return primary
    return None


def _npe_all_planets_mode_decision(
    *,
    bodies: list[str],
    reader: KernelReader,
    apparent: bool,
    aberration: bool,
    grav_deflection: bool,
    nutation: bool,
    center: str,
    observer_lat: float | None,
    observer_lon: float | None,
    observer_elev_m: float,
    lst_deg: float | None,
    delta_t_policy: 'DeltaTPolicy | None',
) -> _NativeAllPlanetsPlan:
    """Explain whether the exact public mode admits a native bulk substrate."""
    if not bodies or any(body not in _NPE_ADMITTED_BODIES for body in bodies):
        return _native_python_plan(_NativeAdmissionReason.UNSUPPORTED_BODY_SET)
    if not apparent or not aberration or not grav_deflection or not nutation:
        return _native_python_plan(
            _NativeAdmissionReason.NONDEFAULT_CORRECTION_POLICY
        )
    if center != 'geocentric':
        return _native_python_plan(_NativeAdmissionReason.NON_GEOCENTRIC_CENTER)
    if observer_lat is not None or observer_lon is not None or lst_deg is not None:
        return _native_python_plan(_NativeAdmissionReason.TOPOCENTRIC_REQUEST)
    # Elevation has no computational meaning without the complete observer
    # vessel, so an otherwise default geocentric request remains admissible.
    del observer_elev_m
    if delta_t_policy is not None:
        return _native_python_plan(_NativeAdmissionReason.CUSTOM_DELTA_T_POLICY)
    spk_reader = _resolve_primary_spk_reader(reader)
    if spk_reader is None:
        return _native_python_plan(_NativeAdmissionReason.UNSUPPORTED_READER_TYPE)
    if _reader_uses_inpop19a(spk_reader):
        return _native_python_plan(_NativeAdmissionReason.PUBLIC_ROUTE_UNAVAILABLE)
    kernel = getattr(spk_reader, "_kernel", None)
    handle = getattr(kernel, "_handle", None)
    if handle is None or not hasattr(handle, "batch_segment_position_and_velocity"):
        return _native_python_plan(
            _NativeAdmissionReason.BATCH_CAPABILITY_UNAVAILABLE
        )
    return _NativeAllPlanetsPlan(
        backend=_NativeAllPlanetsBackend.NATIVE_BATCH,
        reason=_NativeAdmissionReason.ADMITTED_NATIVE_BATCH,
        spk_reader=spk_reader,
    )


def _npe_all_planets_mode_is_admitted(
    *,
    bodies: list[str],
    reader: KernelReader,
    apparent: bool,
    aberration: bool,
    grav_deflection: bool,
    nutation: bool,
    center: str,
    observer_lat: float | None,
    observer_lon: float | None,
    observer_elev_m: float,
    lst_deg: float | None,
    delta_t_policy: 'DeltaTPolicy | None',
) -> bool:
    """Compatibility predicate over the structured native mode decision."""
    return _npe_all_planets_mode_decision(
        bodies=bodies,
        reader=reader,
        apparent=apparent,
        aberration=aberration,
        grav_deflection=grav_deflection,
        nutation=nutation,
        center=center,
        observer_lat=observer_lat,
        observer_lon=observer_lon,
        observer_elev_m=observer_elev_m,
        lst_deg=lst_deg,
        delta_t_policy=delta_t_policy,
    ).admitted


def _npe_public_route_segment_specs(reader: SpkReader, epoch_tdb: float):
    """Return native route specs for the admitted planetary segment set, or None."""
    kernel = getattr(reader, "_kernel", None)
    handle = getattr(kernel, "_handle", None)
    if handle is None or not hasattr(handle, "batch_segment_position_and_velocity"):
        return None

    specs: list[tuple[int, int, int]] = []
    for center, target in _NPE_PUBLIC_ROUTE_PAIRS:
        try:
            segment = reader._segment_for_tdb(center, target, epoch_tdb)
        except (ValueError, KeyError, AttributeError):
            return None
        if getattr(segment, "_handle", None) is not handle:
            return None
        if not all(hasattr(segment, attr) for attr in ("start_i", "end_i", "data_type")):
            return None
        specs.append((int(segment.start_i), int(segment.end_i), int(segment.data_type)))
    return specs


def _npe_body_route_segment_specs(
    reader: SpkReader, epoch_tdb: float, bodies: Iterable[str] = _NPE_BODY_ROUTE_PAIRS,
    *, offset_days: float = 0.0,
    public_specs: list[tuple[int, int, int]] | None = None,
):
    """Return admitted per-body route segment specs keyed by body, or None."""
    kernel = getattr(reader, "_kernel", None)
    handle = getattr(kernel, "_handle", None)
    if handle is None or not hasattr(handle, "batch_segment_position_requests"):
        return None

    if public_specs is not None and offset_days == 0.0:
        return {
            body: tuple(public_specs[index] for index in _NPE_BODY_ROUTE_PUBLIC_INDICES[body])
            for body in bodies
        }

    body_specs: dict[str, tuple[tuple[int, int, int], ...]] = {}
    for body in bodies:
        specs: list[tuple[int, int, int]] = []
        for center, target in _NPE_BODY_ROUTE_PAIRS[body]:
            try:
                segment = reader._segment_for_tdb(
                    center, target, epoch_tdb, offset_days=offset_days,
                )
            except (ValueError, KeyError, AttributeError):
                return None
            if getattr(segment, "_handle", None) is not handle:
                return None
            if not all(hasattr(segment, attr) for attr in ("start_i", "end_i", "data_type")):
                return None
            specs.append((int(segment.start_i), int(segment.end_i), int(segment.data_type)))
        body_specs[body] = tuple(specs)
    return body_specs


def _prefill_npe_public_vector_cache(
    jd_tt: float,
    vector_cache: _VectorCache,
    pair_states: dict[tuple[int, int], tuple[Vec3, Vec3]],
) -> None:
    """
    Prime the existing planetary cache law from one native batch segment read.

    Summation order note: barycentric positions are accumulated via sequential
    vec_add calls.  The C++ path may group the same additions differently (or
    use FMA), so this path is not guaranteed to be bit-identical to the native
    evaluator.  See the module-level substrate numerical boundary note.
    """
    ssb_sun = pair_states[(0, 10)]
    ssb_emb = pair_states[(0, 3)]
    emb_earth = pair_states[(3, 399)]
    emb_moon = pair_states[(3, 301)]

    earth_pos = vec_add(ssb_emb[0], emb_earth[0])
    earth_vel = vec_add(ssb_emb[1], emb_earth[1])
    vector_cache[("earth_bary_pos", Body.EARTH, jd_tt)] = earth_pos
    vector_cache[("earth_bary_state", Body.EARTH, jd_tt)] = (earth_pos, earth_vel)
    vector_cache[("body_bary_pos", Body.SUN, jd_tt)] = ssb_sun[0]
    vector_cache[("body_bary_state", Body.SUN, jd_tt)] = ssb_sun
    vector_cache[("bary_pos", Body.EARTH, jd_tt)] = earth_pos
    vector_cache[("bary_state", Body.EARTH, jd_tt)] = (earth_pos, earth_vel)
    vector_cache[("geo_pos", Body.EARTH, jd_tt)] = (0.0, 0.0, 0.0)
    vector_cache[("geo_state", Body.EARTH, jd_tt)] = (
        (0.0, 0.0, 0.0),
        (0.0, 0.0, 0.0),
    )

    for body in _NPE_ADMITTED_BODIES:
        if body == Body.SUN:
            bary_pos, bary_vel = ssb_sun
        elif body == Body.MOON:
            bary_pos = vec_add(ssb_emb[0], emb_moon[0])
            bary_vel = vec_add(ssb_emb[1], emb_moon[1])
        else:
            route = NAIF_ROUTES[body]
            bary_pos = (0.0, 0.0, 0.0)
            bary_vel = (0.0, 0.0, 0.0)
            for pair in route:
                pair_pos, pair_vel = pair_states[pair]
                bary_pos = vec_add(bary_pos, pair_pos)
                bary_vel = vec_add(bary_vel, pair_vel)

        geo_pos = vec_sub(bary_pos, earth_pos)
        geo_vel = vec_sub(bary_vel, earth_vel)
        vector_cache[("bary_pos", body, jd_tt)] = bary_pos
        vector_cache[("bary_state", body, jd_tt)] = (bary_pos, bary_vel)
        vector_cache[("geo_pos", body, jd_tt)] = geo_pos
        vector_cache[("geo_state", body, jd_tt)] = (geo_pos, geo_vel)


def _npe_batch_barycentric_positions(
    handle,
    body_segment_specs: dict[str, tuple[tuple[int, int, int], ...]],
    epoch_tdb: float,
    light_times: dict[str, float],
) -> dict[str, Vec3]:
    """Evaluate each body's emission position at its split TDB epoch."""
    requested_bodies = tuple(light_times)
    requests: list[tuple[int, int, int, float, float]] = []
    counts: dict[str, int] = {}
    for body in requested_bodies:
        specs = body_segment_specs[body]
        counts[body] = len(specs)
        for start_i, end_i, data_type in specs:
            requests.append((start_i, end_i, data_type, epoch_tdb, -light_times[body]))

    raw = handle.batch_segment_position_requests(requests)
    cursor = 0
    results: dict[str, Vec3] = {}
    for body in requested_bodies:
        count = counts[body]
        x = y = z = 0.0
        for _ in range(count):
            pos = raw[cursor]
            cursor += 1
            x += float(pos[0])
            y += float(pos[1])
            z += float(pos[2])
        results[body] = (x, y, z)
    return results


def _get_native_planetary_evaluator(reader: SpkReader):
    """Return a cached native evaluator for the admitted planetary route, if available."""
    if _moira_native is None or not hasattr(_moira_native, "NativePlanetaryEvaluator"):
        return None
    kernel = getattr(reader, "_kernel", None)
    handle = getattr(kernel, "_handle", None)
    if handle is None:
        return None
    evaluator = getattr(kernel, "_planetary_evaluator", None)
    if evaluator is not None:
        return evaluator
    try:
        evaluator = _moira_native.NativePlanetaryEvaluator(handle)
    except (RuntimeError, TypeError):
        return None
    try:
        setattr(kernel, "_planetary_evaluator", evaluator)
    except (AttributeError, TypeError):
        pass
    return evaluator


def _native_all_planets_plan(
    bodies: list[str],
    *,
    reader: KernelReader,
    jd_tt: float,
    apparent: bool,
    aberration: bool,
    grav_deflection: bool,
    nutation: bool,
    center: str,
    observer_lat: float | None,
    observer_lon: float | None,
    observer_elev_m: float,
    lst_deg: float | None,
    delta_t_policy: 'DeltaTPolicy | None',
) -> _NativeAllPlanetsPlan:
    """Prepare the exact internal backend decision for one bulk request."""
    mode = _npe_all_planets_mode_decision(
        bodies=bodies,
        reader=reader,
        apparent=apparent,
        aberration=aberration,
        grav_deflection=grav_deflection,
        nutation=nutation,
        center=center,
        observer_lat=observer_lat,
        observer_lon=observer_lon,
        observer_elev_m=observer_elev_m,
        lst_deg=lst_deg,
        delta_t_policy=delta_t_policy,
    )
    if not mode.admitted:
        return mode

    spk_reader = mode.spk_reader or _resolve_primary_spk_reader(reader)
    if spk_reader is None:
        return _native_python_plan(_NativeAdmissionReason.UNSUPPORTED_READER_TYPE)
    epoch_tdb = tt_to_tdb(jd_tt)
    evaluator = (
        _get_native_planetary_evaluator(spk_reader) if _NATIVE_EMISSION_ROUTE_ERRORS else None
    )

    public_specs = _npe_public_route_segment_specs(spk_reader, epoch_tdb)
    if public_specs is None:
        return _native_python_plan(_NativeAdmissionReason.PUBLIC_ROUTE_UNAVAILABLE)
    body_specs = _npe_body_route_segment_specs(spk_reader, epoch_tdb, public_specs=public_specs)
    if body_specs is None:
        return _native_python_plan(_NativeAdmissionReason.BODY_ROUTE_UNAVAILABLE)

    if evaluator is None:
        return _NativeAllPlanetsPlan(
            backend=_NativeAllPlanetsBackend.NATIVE_BATCH,
            reason=_NativeAdmissionReason.ADMITTED_NATIVE_BATCH,
            public_specs=tuple(public_specs),
            body_specs=body_specs,
            epoch_tdb=epoch_tdb,
            spk_reader=spk_reader,
        )

    rate_specs: list[tuple[float, float, tuple[tuple[int, int, int], ...], dict[str, tuple[tuple[int, int, int], ...]]]] = []
    for rate_jd in (
        jd_tt - _LONGITUDE_RATE_STEP_DAYS,
        jd_tt + _LONGITUDE_RATE_STEP_DAYS,
    ):
        rate_epoch_tdb = tt_to_tdb(rate_jd)
        rate_public_specs = _npe_public_route_segment_specs(spk_reader, rate_epoch_tdb)
        if rate_public_specs is None:
            return _native_python_plan(_NativeAdmissionReason.RATE_ROUTE_UNAVAILABLE)
        rate_body_specs = _npe_body_route_segment_specs(
            spk_reader, rate_epoch_tdb, public_specs=rate_public_specs,
        )
        if rate_body_specs is None:
            return _native_python_plan(_NativeAdmissionReason.RATE_ROUTE_UNAVAILABLE)
        rate_specs.append(
            (rate_jd, rate_epoch_tdb, tuple(rate_public_specs), rate_body_specs)
        )

    return _NativeAllPlanetsPlan(
        backend=_NativeAllPlanetsBackend.NATIVE_EVALUATOR,
        reason=_NativeAdmissionReason.ADMITTED_NATIVE_EVALUATOR,
        public_specs=tuple(public_specs),
        body_specs=body_specs,
        epoch_tdb=epoch_tdb,
        rate_specs=rate_specs,
        evaluator=evaluator,
        spk_reader=spk_reader,
    )


def _evaluate_native_planetary(evaluate, *args, epoch_tt: float):
    """Fall back to reader diagnostics when an emission route has no coverage."""
    try:
        return evaluate(*args, epoch_tt=epoch_tt)
    except _NATIVE_EMISSION_ROUTE_ERRORS:
        return None


def _native_default_apparent_longitude(
    body: str,
    jd_ut: float,
    reader: KernelReader,
) -> float | None:
    """Use the admitted default native apparent product without unused speed.

    Search callers need the same UT1-to-TT/TDB preparation, correction policy
    and true-ecliptic projection as the public bulk route. Its existing plan
    also checks the neighbouring rate epochs, preserving admission at segment
    boundaries. Only speed evaluation and PlanetData assembly are omitted.
    None means that this reader/body cannot use the existing native evaluator;
    the caller retains its canonical scalar provider.
    """
    if body not in _NPE_ADMITTED_BODIES or reader is None:
        return None
    jd_tt = _ut1_to_ephemeris_tt(jd_ut, reader)
    plan = _native_all_planets_plan(
        [body], reader=reader, jd_tt=jd_tt, apparent=True, aberration=True,
        grav_deflection=True, nutation=True, center='geocentric',
        observer_lat=None, observer_lon=None, observer_elev_m=0.0,
        lst_deg=None, delta_t_policy=None,
    )
    if plan.backend is not _NativeAllPlanetsBackend.NATIVE_EVALUATOR:
        return None
    mean_eps = mean_obliquity(jd_tt)
    dpsi_deg, deps_deg = _nutation(jd_tt)
    rot_mat = _compose_rotation_matrix(
        jd_tt, with_nutation=True, mean_obliquity_deg=mean_eps,
        dpsi_deg=dpsi_deg, deps_deg=deps_deg,
    )
    payloads = _evaluate_native_planetary(
        plan.evaluator.evaluate_all_planets_apparent_geocentric_ecliptic,
        [body], plan.public_specs, plan.body_specs, plan.epoch_tdb,
        mean_eps + deps_deg, rot_mat, epoch_tt=jd_tt,
    )
    return None if payloads is None else float(payloads[0][1])


def _native_all_planets_admitted(
    jd_ut: float,
    bodies: list[str],
    *,
    reader: KernelReader,
    jd_tt: float,
    apparent: bool,
    aberration: bool,
    grav_deflection: bool,
    nutation: bool,
    center: str,
    observer_lat: float | None,
    observer_lon: float | None,
    observer_elev_m: float,
    lst_deg: float | None,
    delta_t_policy: 'DeltaTPolicy | None',
) -> dict[str, PlanetData] | None:
    """Execute the first admitted native public substrate when the exact mode matches."""
    plan = _native_all_planets_plan(
        bodies=bodies,
        reader=reader,
        jd_tt=jd_tt,
        apparent=apparent,
        aberration=aberration,
        grav_deflection=grav_deflection,
        nutation=nutation,
        center=center,
        observer_lat=observer_lat,
        observer_lon=observer_lon,
        observer_elev_m=observer_elev_m,
        lst_deg=lst_deg,
        delta_t_policy=delta_t_policy,
    )
    if not plan.admitted:
        return None

    assert plan.public_specs is not None
    assert plan.body_specs is not None
    assert plan.epoch_tdb is not None
    specs = plan.public_specs
    body_segment_specs = plan.body_specs
    epoch_tdb = plan.epoch_tdb
    target_reader = plan.spk_reader or reader
    ephemeris = _position_ephemeris(target_reader)

    mean_eps = mean_obliquity(jd_tt)
    dpsi_deg = deps_deg = 0.0
    if apparent and nutation:
        dpsi_deg, deps_deg = _nutation(jd_tt)
    obliquity = mean_eps + (deps_deg if (apparent and nutation) else 0.0)
    rot_mat = _compose_rotation_matrix(
        jd_tt,
        with_nutation=(apparent and nutation),
        mean_obliquity_deg=mean_eps,
        dpsi_deg=dpsi_deg,
        deps_deg=deps_deg,
    ) if apparent else None

    evaluator = plan.evaluator
    if (
        plan.backend is _NativeAllPlanetsBackend.NATIVE_EVALUATOR
        and evaluator is not None
        and rot_mat is not None
    ):
        eval_with_speed = getattr(
            evaluator,
            "evaluate_all_planets_apparent_with_speed",
            getattr(evaluator, "evaluate_all_planets_apparent_geocentric_ecliptic_with_speed", None),
        )
        if eval_with_speed is not None and len(plan.rate_specs) == 2:
            rate_m_jd, rate_m_tdb, _, _ = plan.rate_specs[0]
            rate_p_jd, rate_p_tdb, _, _ = plan.rate_specs[1]

            rate_m_mean_eps = mean_obliquity(rate_m_jd)
            rate_m_dpsi, rate_m_deps = _nutation(rate_m_jd)
            rate_m_rot_mat = _compose_rotation_matrix(
                rate_m_jd,
                with_nutation=True,
                mean_obliquity_deg=rate_m_mean_eps,
                dpsi_deg=rate_m_dpsi,
                deps_deg=rate_m_deps,
            )

            rate_p_mean_eps = mean_obliquity(rate_p_jd)
            rate_p_dpsi, rate_p_deps = _nutation(rate_p_jd)
            rate_p_rot_mat = _compose_rotation_matrix(
                rate_p_jd,
                with_nutation=True,
                mean_obliquity_deg=rate_p_mean_eps,
                dpsi_deg=rate_p_dpsi,
                deps_deg=rate_p_deps,
            )

            payloads = _evaluate_native_planetary(
                eval_with_speed,
                list(bodies),
                specs,
                body_segment_specs,
                epoch_tdb,
                obliquity,
                rot_mat,
                _LONGITUDE_RATE_STEP_DAYS,
                rate_m_tdb,
                rate_m_mean_eps + rate_m_deps,
                rate_m_rot_mat,
                rate_p_tdb,
                rate_p_mean_eps + rate_p_deps,
                rate_p_rot_mat,
                epoch_tt=jd_tt,
            )
            if payloads is None:
                return None
            return {
                row[0]: PlanetData(
                    name=row[0],
                    longitude=float(row[1]),
                    latitude=float(row[2]),
                    distance=float(row[3]),
                    speed=float(row[4]),
                    retrograde=bool(row[5]),
                    is_topocentric=False,
                    ephemeris=ephemeris,
                )
                for row in payloads
            }

        payloads = _evaluate_native_planetary(
            evaluator.evaluate_all_planets_apparent_geocentric_ecliptic,
            list(bodies),
            specs,
            body_segment_specs,
            epoch_tdb,
            obliquity,
            rot_mat,
            epoch_tt=jd_tt,
        )
        if payloads is None:
            return None
        rate_payloads: list[list[tuple]] = []
        for rate_jd, rate_epoch_tdb, rate_specs, rate_body_specs in plan.rate_specs:
            rate_mean_eps = mean_obliquity(rate_jd)
            rate_dpsi, rate_deps = _nutation(rate_jd)
            rate_rot_mat = _compose_rotation_matrix(
                rate_jd,
                with_nutation=True,
                mean_obliquity_deg=rate_mean_eps,
                dpsi_deg=rate_dpsi,
                deps_deg=rate_deps,
            )
            sample_payloads = _evaluate_native_planetary(
                evaluator.evaluate_all_planets_apparent_geocentric_ecliptic,
                list(bodies), rate_specs, rate_body_specs, rate_epoch_tdb,
                rate_mean_eps + rate_deps, rate_rot_mat, epoch_tt=rate_jd,
            )
            if sample_payloads is None:
                return None
            rate_payloads.append(sample_payloads)
        minus_longitudes = {str(row[0]): float(row[1]) for row in rate_payloads[0]}
        plus_longitudes = {str(row[0]): float(row[1]) for row in rate_payloads[1]}
        results: dict[str, PlanetData] = {}
        for body, longitude, latitude, distance, _raw_speed, _raw_retrograde in payloads:
            speed = _signed_longitude_delta(
                plus_longitudes[body], minus_longitudes[body]
            ) / (2.0 * _LONGITUDE_RATE_STEP_DAYS)
            results[body] = PlanetData(
                name=body,
                longitude=float(longitude),
                latitude=float(latitude),
                distance=float(distance),
                speed=float(speed),
                retrograde=(speed < 0.0),
                is_topocentric=False,
                ephemeris=ephemeris,
            )
        return results

    kernel = getattr(target_reader, "_kernel", None)
    handle = getattr(kernel, "_handle", None)
    if handle is None or not hasattr(handle, "batch_segment_position_and_velocity"):
        return None
    batch = handle.batch_segment_position_and_velocity(specs, epoch_tdb)
    pair_states: dict[tuple[int, int], tuple[Vec3, Vec3]] = {}
    for pair, (position, velocity) in zip(_NPE_PUBLIC_ROUTE_PAIRS, batch):
        pos = (float(position[0]), float(position[1]), float(position[2]))
        vel = (float(velocity[0]), float(velocity[1]), float(velocity[2]))
        pair_states[pair] = (pos, vel)

    vector_cache: _VectorCache = {}
    _prefill_npe_public_vector_cache(jd_tt, vector_cache, pair_states)
    context = _ApparentContext(
        jd_tt=jd_tt,
        reader=reader,
        apparent=apparent,
        nutation=nutation,
        dpsi_deg=dpsi_deg,
        deps_deg=deps_deg,
        obliquity=obliquity,
        rot_mat=rot_mat,
        vector_cache=vector_cache,
        earth_ssb=None,
        earth_vel=None,
    )
    context.earth_ssb, context.earth_vel = _earth_barycentric_state(jd_tt, reader, vector_cache)
    rate_contexts = _longitude_rate_contexts(
        jd_tt,
        reader,
        apparent=apparent,
        nutation=nutation,
    )

    earth_ssb = context.earth_ssb
    earth_vel = context.earth_vel
    if earth_ssb is None or earth_vel is None:
        return None

    initial_bary = {
        body: vector_cache[("bary_pos", body, jd_tt)]  # type: ignore[index]
        for body in bodies
    }
    light_times = {
        body: vec_norm(vec_sub(initial_bary[body], earth_ssb)) / C_KM_PER_DAY
        for body in bodies
    }
    geocentric_lt: dict[str, Vec3] = {
        body: vec_sub(initial_bary[body], earth_ssb)
        for body in bodies
    }

    for _ in range(10):
        emission_specs = {}
        for body, delay in light_times.items():
            selected = _npe_body_route_segment_specs(
                target_reader, epoch_tdb, (body,), offset_days=-delay,
            )
            if selected is None:
                return None
            emission_specs.update(selected)
        body_bary_lt = _npe_batch_barycentric_positions(
            handle, emission_specs, epoch_tdb, light_times,
        )
        pending = {}
        for body, delay in light_times.items():
            xyz_lt = vec_sub(body_bary_lt[body], earth_ssb)
            next_delay = vec_norm(xyz_lt) / C_KM_PER_DAY
            if abs(next_delay - delay) >= 1e-14:
                pending[body] = next_delay
            geocentric_lt[body] = xyz_lt
        if not pending:
            break
        light_times = pending

    results: dict[str, PlanetData] = {}
    for body in bodies:
        xyz0 = geocentric_lt[body]
        if grav_deflection and body not in (Body.SUN, Body.MOON):
            xyz0 = apply_deflection(xyz0, _deflectors_for_body(body, jd_tt, reader, context))
        if aberration:
            xyz0 = apply_aberration(xyz0, earth_vel)

        if context.rot_mat is not None:
            xyz0 = _apply_rotation_matrix(context.rot_mat, xyz0)
        else:
            xyz0 = mat_vec_mul(precession_matrix_equatorial(jd_tt), xyz0)
            xyz0 = mat_vec_mul(nutation_matrix_equatorial(jd_tt), xyz0)

        lon, lat, dist = icrf_to_ecliptic(xyz0, context.obliquity)
        speed = _geocentric_longitude_rate(
            body,
            jd_tt,
            reader,
            apparent=apparent,
            aberration=aberration,
            grav_deflection=grav_deflection,
            nutation=nutation,
            central_longitude=lon,
            central_context=context,
            rate_contexts=rate_contexts,
        )
        results[body] = PlanetData(
            name=body,
            longitude=lon,
            latitude=lat,
            distance=dist,
            speed=speed,
            retrograde=(speed < 0.0),
            is_topocentric=False,
            ephemeris=ephemeris,
        )
    return results


def _build_apparent_context(
    jd_tt: float,
    reader: KernelReader,
    *,
    apparent: bool,
    nutation: bool,
    vector_cache: _VectorCache | None = None,
) -> _ApparentContext:
    """Build one shared apparent-path context for a single JD."""
    mean_eps = mean_obliquity(jd_tt)
    dpsi_deg = deps_deg = 0.0
    if nutation:
        dpsi_deg, deps_deg = _nutation(jd_tt)

    obliquity = mean_eps + (deps_deg if nutation else 0.0)
    rot_mat = _compose_rotation_matrix(
        jd_tt,
        with_nutation=nutation,
        mean_obliquity_deg=mean_eps,
        dpsi_deg=dpsi_deg,
        deps_deg=deps_deg,
    )

    cache = vector_cache if vector_cache is not None else {}
    earth_ssb = earth_vel = None
    if apparent:
        earth_ssb, earth_vel = _earth_barycentric_state(jd_tt, reader, cache)

    return _ApparentContext(
        jd_tt=jd_tt,
        reader=reader,
        apparent=apparent,
        nutation=nutation,
        dpsi_deg=dpsi_deg,
        deps_deg=deps_deg,
        obliquity=obliquity,
        rot_mat=rot_mat,
        vector_cache=cache,
        earth_ssb=earth_ssb,
        earth_vel=earth_vel,
    )


def _deflectors_for_body(
    body: str,
    jd_tt: float,
    reader: KernelReader,
    context: _ApparentContext,
) -> list[tuple[Vec3, float]]:
    """Return lazily materialized deflector vectors for one target body."""
    if context.sun_geocentric is None:
        context.sun_geocentric = _geocentric(Body.SUN, jd_tt, reader, context.vector_cache)

    deflectors = [(context.sun_geocentric, SCHWARZSCHILD_RADII["Sun"])]

    if body != Body.JUPITER:
        if context.jupiter_geocentric is None:
            context.jupiter_geocentric = _geocentric(Body.JUPITER, jd_tt, reader, context.vector_cache)
        deflectors.append((context.jupiter_geocentric, SCHWARZSCHILD_RADII["Jupiter"]))

    if body != Body.SATURN:
        if context.saturn_geocentric is None:
            context.saturn_geocentric = _geocentric(Body.SATURN, jd_tt, reader, context.vector_cache)
        deflectors.append((context.saturn_geocentric, SCHWARZSCHILD_RADII["Saturn"]))

    return deflectors


def _position_ephemeris(reader: KernelReader) -> str | None:
    """Return a serving model name when the planetary reader is unambiguous."""
    from ._builtin_ephemeris import BuiltinEphemerisReader

    primary = _resolve_primary_spk_reader(reader)
    if primary is not None:
        return primary.ephemeris
    if isinstance(reader, KernelPool):
        with reader._read_lease() as snapshot:
            reader = reader._primary_planetary_reader(snapshot)
    return reader.ephemeris if isinstance(reader, BuiltinEphemerisReader) else None


def _body_barycentric_route(body: str, reader: KernelReader) -> Iterable[tuple[int, int]]:
    """Select the directed SPK legs from the SSB to a planetary target."""
    if _reader_uses_inpop19a(reader):
        if body == Body.MOON:
            return (*_INPOP19A_EARTH_ROUTE, *_INPOP19A_MOON_ROUTE)
        if body in (Body.MERCURY, Body.VENUS):
            return (NAIF_ROUTES[body][0],)
    if body == Body.MOON:
        return ((0, 3), (3, 301))
    return NAIF_ROUTES[body]


def _barycentric_at_tt_offset(
    body: str,
    jd_tt: float,
    offset_days: float,
    reader: KernelReader,
) -> Vec3:
    """Evaluate a barycentric route at a split TT epoch without recombining it.

    This private capability is admitted only when the reader supplies the
    split-TDB route.  No fallback to a rounded single-part date is performed
    here: callers choose their compatibility behavior before using the path.
    """
    position = getattr(reader, "_position_tdb_offset", None)
    if not callable(position):
        raise TypeError("reader does not support split-epoch TDB positions")
    tdb, tdb2 = _tt_to_tdb_split(jd_tt, offset_days)
    route = _body_barycentric_route(body, reader)
    x = y = z = 0.0
    for center, target in route:
        px, py, pz = position(center, target, tdb, tdb2)
        x += px
        y += py
        z += pz
    return x, y, z


def _earth_barycentric_at_tt_offset(
    jd_tt: float,
    offset_days: float,
    reader: KernelReader,
) -> Vec3:
    """Return Earth's barycentric position at a split TT reception epoch."""
    position = getattr(reader, "_position_tdb_offset", None)
    if not callable(position):
        raise TypeError("reader does not support split-epoch TDB positions")
    tdb, tdb2 = _tt_to_tdb_split(jd_tt, offset_days)
    if _reader_uses_inpop19a(reader):
        return position(*_INPOP19A_EARTH_ROUTE[0], tdb, tdb2)
    return vec_add(position(0, 3, tdb, tdb2), position(3, 399, tdb, tdb2))


def _earth_barycentric_state_at_tt_offset(
    jd_tt: float,
    offset_days: float,
    reader: KernelReader,
) -> tuple[Vec3, Vec3]:
    """Return Earth's split-epoch barycentric state in km and km/day."""
    state = getattr(reader, "_position_and_velocity_tdb_offset", None)
    if not callable(state):
        raise TypeError("reader does not support split-epoch TDB states")
    tdb, tdb2 = _tt_to_tdb_split(jd_tt, offset_days)
    if _reader_uses_inpop19a(reader):
        return state(*_INPOP19A_EARTH_ROUTE[0], tdb, tdb2)
    emb_position, emb_velocity = state(0, 3, tdb, tdb2)
    earth_position, earth_velocity = state(3, 399, tdb, tdb2)
    return vec_add(emb_position, earth_position), vec_add(emb_velocity, earth_velocity)


def _geocentric_at_tt_offset(
    body: str,
    jd_tt: float,
    offset_days: float,
    reader: KernelReader,
) -> Vec3:
    """Return a geometric geocentric body position at a split TT epoch."""
    position = getattr(reader, "_position_tdb_offset", None)
    if not callable(position):
        raise TypeError("reader does not support split-epoch TDB positions")
    tdb, tdb2 = _tt_to_tdb_split(jd_tt, offset_days)
    if body == Body.MOON:
        if _reader_uses_inpop19a(reader):
            return position(*_INPOP19A_MOON_ROUTE[0], tdb, tdb2)
        return vec_sub(position(3, 301, tdb, tdb2), position(3, 399, tdb, tdb2))
    if _reader_uses_inpop19a(reader):
        earth = position(*_INPOP19A_EARTH_ROUTE[0], tdb, tdb2)
    else:
        earth = vec_add(position(0, 3, tdb, tdb2), position(3, 399, tdb, tdb2))
    result = (0.0, 0.0, 0.0)
    for center, target in _body_barycentric_route(body, reader):
        result = vec_add(result, position(center, target, tdb, tdb2))
    return vec_sub(result, earth)


def _barycentric(
    body: str,
    jd_tt: float,
    reader: KernelReader,
    _vector_cache: _VectorCache | None = None,
) -> Vec3:
    """
    Return the Solar System Barycentric (SSB) position of a body (km, ICRF).
    """
    cache_key = ("bary_pos", body, jd_tt)
    if _vector_cache is not None and cache_key in _vector_cache:
        return _vector_cache[cache_key]  # type: ignore[return-value]

    route = _body_barycentric_route(body, reader)
    x = y = z = 0.0
    for center, target in route:
        px, py, pz = reader.position(center, target, jd_tt)
        x += px; y += py; z += pz
    result = (x, y, z)
    if _vector_cache is not None:
        _vector_cache[cache_key] = result
    return result


def _barycentric_state(
    body: str,
    jd_tt: float,
    reader: KernelReader,
    _vector_cache: _VectorCache | None = None,
) -> tuple[Vec3, Vec3]:
    """
    Return Solar System Barycentric position and velocity of a body (km, km/day).
    """
    cache_key = ("bary_state", body, jd_tt)
    if _vector_cache is not None and cache_key in _vector_cache:
        return _vector_cache[cache_key]  # type: ignore[return-value]

    route = _body_barycentric_route(body, reader)
    x = y = z = 0.0
    vx = vy = vz = 0.0
    for center, target in route:
        pos, vel = reader.position_and_velocity(center, target, jd_tt)
        x += pos[0]; y += pos[1]; z += pos[2]
        vx += vel[0]; vy += vel[1]; vz += vel[2]
    result = (x, y, z), (vx, vy, vz)
    if _vector_cache is not None:
        _vector_cache[cache_key] = result
    return result


def _earth_barycentric(
    jd_tt: float,
    reader: KernelReader,
    _vector_cache: _VectorCache | None = None,
) -> Vec3:
    """Return Earth's barycentric position (km, ICRF)."""
    cache_key = ("earth_bary_pos", Body.EARTH, jd_tt)
    if _vector_cache is not None and cache_key in _vector_cache:
        return _vector_cache[cache_key]  # type: ignore[return-value]
    if _reader_uses_inpop19a(reader):
        result = reader.position(*_INPOP19A_EARTH_ROUTE[0], jd_tt)
    else:
        ssb_emb = reader.position(0, 3, jd_tt)
        emb_earth = reader.position(3, 399, jd_tt)
        result = vec_add(ssb_emb, emb_earth)
    if _vector_cache is not None:
        _vector_cache[cache_key] = result
    return result


def _earth_barycentric_state(
    jd_tt: float,
    reader: KernelReader,
    _vector_cache: _VectorCache | None = None,
) -> tuple[Vec3, Vec3]:
    """Return Earth's barycentric position and velocity (km, km/day, ICRF)."""
    cache_key = ("earth_bary_state", Body.EARTH, jd_tt)
    if _vector_cache is not None and cache_key in _vector_cache:
        return _vector_cache[cache_key]  # type: ignore[return-value]
    if _reader_uses_inpop19a(reader):
        result = reader.position_and_velocity(*_INPOP19A_EARTH_ROUTE[0], jd_tt)
    else:
        ssb_emb_pos, ssb_emb_vel = reader.position_and_velocity(0, 3, jd_tt)
        emb_earth_pos, emb_earth_vel = reader.position_and_velocity(3, 399, jd_tt)
        result = (
            vec_add(ssb_emb_pos, emb_earth_pos),
            vec_add(ssb_emb_vel, emb_earth_vel),
        )
    if _vector_cache is not None:
        _vector_cache[cache_key] = result
    return result


def _geocentric(
    body: str,
    jd_tt: float,
    reader: KernelReader,
    _vector_cache: _VectorCache | None = None,
) -> Vec3:
    """
    Return geocentric ICRF rectangular position of a body (km).
    """
    cache_key = ("geo_pos", body, jd_tt)
    if _vector_cache is not None and cache_key in _vector_cache:
        return _vector_cache[cache_key]  # type: ignore[return-value]

    earth = _earth_barycentric(jd_tt, reader, _vector_cache)

    if body == Body.MOON:
        if _reader_uses_inpop19a(reader):
            result = reader.position(*_INPOP19A_MOON_ROUTE[0], jd_tt)
        else:
            emb_moon = reader.position(3, 301, jd_tt)
            emb_earth = reader.position(3, 399, jd_tt)
            result = vec_sub(emb_moon, emb_earth)
        if _vector_cache is not None:
            _vector_cache[cache_key] = result
        return result

    if body == Body.SUN:
        ssb_sun = reader.position(0, 10, jd_tt)
        result = vec_sub(ssb_sun, earth)
        if _vector_cache is not None:
            _vector_cache[cache_key] = result
        return result

    # Planets: chain from SSB, then subtract Earth
    bary = _barycentric(body, jd_tt, reader, _vector_cache)
    result = vec_sub(bary, earth)
    if _vector_cache is not None:
        _vector_cache[cache_key] = result
    return result


def _geocentric_state(
    body: str,
    jd_tt: float,
    reader: KernelReader,
    _vector_cache: _VectorCache | None = None,
) -> tuple[Vec3, Vec3]:
    """
    Return geocentric ICRF rectangular position and velocity of a body.
    """
    cache_key = ("geo_state", body, jd_tt)
    if _vector_cache is not None and cache_key in _vector_cache:
        return _vector_cache[cache_key]  # type: ignore[return-value]

    earth_pos, earth_vel = _earth_barycentric_state(jd_tt, reader, _vector_cache)

    if body == Body.MOON:
        if _reader_uses_inpop19a(reader):
            result = reader.position_and_velocity(*_INPOP19A_MOON_ROUTE[0], jd_tt)
        else:
            emb_moon_pos, emb_moon_vel = reader.position_and_velocity(3, 301, jd_tt)
            emb_earth_pos, emb_earth_vel = reader.position_and_velocity(3, 399, jd_tt)
            result = (
                vec_sub(emb_moon_pos, emb_earth_pos),
                vec_sub(emb_moon_vel, emb_earth_vel),
            )
        if _vector_cache is not None:
            _vector_cache[cache_key] = result
        return result

    if body == Body.SUN:
        sun_pos, sun_vel = reader.position_and_velocity(0, 10, jd_tt)
        result = (
            vec_sub(sun_pos, earth_pos),
            vec_sub(sun_vel, earth_vel),
        )
        if _vector_cache is not None:
            _vector_cache[cache_key] = result
        return result

    bary_pos, bary_vel = _barycentric_state(body, jd_tt, reader, _vector_cache)
    result = (
        vec_sub(bary_pos, earth_pos),
        vec_sub(bary_vel, earth_vel),
    )
    if _vector_cache is not None:
        _vector_cache[cache_key] = result
    return result


def _earth_velocity(
    jd_tt: float,
    reader: KernelReader,
    _vector_cache: _VectorCache | None = None,
) -> Vec3:
    """
    Earth's barycentric velocity in km/day (ICRF).
    """
    _, earth_vel = _earth_barycentric_state(jd_tt, reader, _vector_cache)
    return earth_vel


def _longitude_rate(xyz: Vec3, vel_xyz: Vec3, obliquity_deg: float) -> float:
    """
    Instantaneous longitude rate in degrees/day from an equatorial state vector.
    """
    eps = obliquity_deg * DEG2RAD
    cos_eps = math.cos(eps)
    sin_eps = math.sin(eps)

    xe = xyz[0]
    ye = xyz[1] * cos_eps + xyz[2] * sin_eps
    vxe = vel_xyz[0]
    vye = vel_xyz[1] * cos_eps + vel_xyz[2] * sin_eps

    denom = xe * xe + ye * ye
    if denom <= 1e-18:
        return 0.0
    return ((xe * vye - ye * vxe) / denom) * RAD2DEG


_FRAME_STATE_DERIVATIVE_STEP_DAYS = 1.0e-3


def _equatorial_to_ecliptic_vector(xyz: Vec3, obliquity_deg: float) -> Vec3:
    """Rotate one equatorial Cartesian vector into the named ecliptic frame."""
    eps = obliquity_deg * DEG2RAD
    cos_eps = math.cos(eps)
    sin_eps = math.sin(eps)
    return (
        xyz[0],
        xyz[1] * cos_eps + xyz[2] * sin_eps,
        -xyz[1] * sin_eps + xyz[2] * cos_eps,
    )


def _true_of_date_ecliptic_state(
    xyz_icrf: Vec3,
    velocity_icrf: Vec3,
    jd_tt: float,
) -> tuple[Vec3, Vec3]:
    """Return a full ICRF-to-true-ecliptic-of-date state transformation.

    Position uses bias-inclusive IAU 2006 precession, IAU 2000A nutation, and
    true obliquity.  Velocity additionally includes the derivative of that
    time-dependent rotation, the state-transform term represented by the
    lower-left block of a NAIF ``SXFORM`` matrix.
    """
    def transform(vector: Vec3, epoch_tt: float) -> Vec3:
        equatorial_of_date = _apply_rotation_matrix(
            _compose_rotation_matrix(epoch_tt, with_nutation=True),
            vector,
        )
        return _equatorial_to_ecliptic_vector(
            equatorial_of_date,
            true_obliquity(epoch_tt),
        )

    position_ecliptic = transform(xyz_icrf, jd_tt)
    rotated_velocity = transform(velocity_icrf, jd_tt)
    step = _FRAME_STATE_DERIVATIVE_STEP_DAYS
    position_plus = transform(xyz_icrf, jd_tt + step)
    position_minus = transform(xyz_icrf, jd_tt - step)
    frame_velocity = (
        (position_plus[0] - position_minus[0]) / (2.0 * step),
        (position_plus[1] - position_minus[1]) / (2.0 * step),
        (position_plus[2] - position_minus[2]) / (2.0 * step),
    )
    return position_ecliptic, vec_add(rotated_velocity, frame_velocity)


def _true_of_date_ecliptic_position(xyz_icrf: Vec3, jd_tt: float) -> Vec3:
    """Rotate an ICRF position into the true ecliptic frame of date."""
    position, _ = _true_of_date_ecliptic_state(
        xyz_icrf,
        (0.0, 0.0, 0.0),
        jd_tt,
    )
    return position


# ---------------------------------------------------------------------------
# Internal: pre-composed rotation matrix
# ---------------------------------------------------------------------------

def _compose_rotation_matrix(
    jd_tt: float,
    *,
    with_nutation: bool = True,
    mean_obliquity_deg: float | None = None,
    dpsi_deg: float | None = None,
    deps_deg: float | None = None,
):
    """
    Return the combined equatorial rotation matrix M = M_nut @ M_prec.

    Parameters
    ----------
    jd_tt        : Julian Day (TT)
    with_nutation: If False, returns only M_prec (mean-of-date frame).

    Returns
    -------
    Mat3 tuple-of-tuples, composed natively when available.
    """
    prec_mat = precession_matrix_equatorial(jd_tt)
    if not with_nutation:
        return prec_mat
    if mean_obliquity_deg is not None and dpsi_deg is not None and deps_deg is not None:
        nut_mat = nutation_matrix_from_terms(mean_obliquity_deg, dpsi_deg, deps_deg)
    else:
        nut_mat = nutation_matrix_equatorial(jd_tt)
    if _HAS_NATIVE_ROTATION:
        return _moira_native.rotation_matrix_multiply(nut_mat, prec_mat)
    return mat_mul(nut_mat, prec_mat)


def _apply_rotation_matrix(rot_mat, xyz: Vec3) -> Vec3:
    """Apply a pre-composed equatorial rotation matrix to one vector."""
    if _HAS_NATIVE_ROTATION:
        return _moira_native.rotation_matrix_apply(rot_mat, xyz)
    return mat_vec_mul(rot_mat, xyz)


def _chiron_planet_data(jd_ut: float, reader: KernelReader) -> PlanetData:
    """Bridge explicit Chiron requests to the centaur kernel path."""
    from .asteroids import asteroid_at

    chiron = asteroid_at(Body.CHIRON, jd_ut, reader=reader)
    return PlanetData(
        name=chiron.name,
        longitude=chiron.longitude,
        latitude=chiron.latitude,
        distance=chiron.distance,
        speed=chiron.speed,
        retrograde=chiron.retrograde,
    )


def _planet_data_from_asteroid_result(asteroid) -> PlanetData:
    """Adapt AsteroidData to the canonical planetary result vessel."""
    return PlanetData(
        name=asteroid.name,
        longitude=asteroid.longitude,
        latitude=asteroid.latitude,
        distance=asteroid.distance,
        speed=asteroid.speed,
        retrograde=asteroid.retrograde,
        is_topocentric=False,
    )


def _planet_data_from_comet_result(comet) -> PlanetData:
    """Adapt CometData to the canonical planetary result vessel."""
    return PlanetData(
        name=comet.name,
        longitude=comet.longitude,
        latitude=comet.latitude,
        distance=comet.distance * KM_PER_AU,
        speed=comet.speed,
        retrograde=comet.retrograde,
        is_topocentric=False,
    )


def _resolve_small_body_name(
    body: str,
    *,
    family: SmallBodyFamily | None = None,
) -> tuple[SmallBodyFamily, str] | None:
    """
    Resolve a unified body name to an admitted family and canonical name.

    Globally unique names resolve directly. Cross-family collisions require an
    explicit ``asteroid:`` or ``comet:`` qualifier and otherwise raise
    ``AmbiguousSmallBodyNameError``.

    Returns:
        ("asteroid" | "comet", canonical_name) when the body belongs to a
        small-body family admitted through the planetary front door, otherwise
        ``None``.
    """
    identity = resolve_small_body_identity(body, family=family)
    if identity is None:
        return None
    return identity.family, identity.canonical_name


def _small_body_mode_is_supported(
    *,
    apparent: bool,
    aberration: bool,
    grav_deflection: bool,
    nutation: bool,
    center: str,
    frame: str,
    observer_lat: float | None,
    observer_lon: float | None,
    observer_elev_m: float,
    lst_deg: float | None,
    obliquity: float | None,
    jd_tt: float | None,
    delta_t_policy: 'DeltaTPolicy | None',
) -> bool:
    """
    Return True for small-body modes that can be routed through the flag-aware
    pipeline.  Any combination of apparent/aberration/grav_deflection/nutation is
    accepted; only the observer, frame, and override-parameter constraints apply.
    Comets enforce the full-correction restriction separately in planet_at().
    """
    return (
        center == "geocentric"
        and frame == "ecliptic"
        and observer_lat is None
        and observer_lon is None
        and observer_elev_m == 0.0
        and lst_deg is None
        and obliquity is None
        and jd_tt is None
        and delta_t_policy is None
    )


def _small_body_mode_error(surface: str, family: str) -> ValueError:
    """Return the canonical unsupported-mode error for small-body front-door admission."""
    return ValueError(
        f"{surface}: {family} bodies currently support only the default "
        "apparent geocentric ecliptic path through this API."
    )


def _apparent_geocentric_ecliptic(
    body_id,
    jd_tt: float,
    reader: KernelReader,
    *,
    barycentric_fn,
    deflectors: list,
    earth_ssb: Vec3,
    earth_vel: Vec3,
    obliquity: float,
    rot_mat,
) -> tuple[float, float, float]:
    """
    Shared apparent-place pipeline: light-time → deflection → aberration →
    frame bias → rotation (precession+nutation) → ecliptic projection.

    Parameters
    ----------
    body_id       : opaque body identifier passed through to barycentric_fn
    jd_tt         : Julian Day (TT)
    reader        : active KernelReader (passed to barycentric_fn and apply_light_time)
    barycentric_fn: callable(body_id, jd_tt, reader) → Vec3 — SSB position
    deflectors    : list of (geocentric_vec, schwarzschild_radius) pairs;
                    pass [] to skip deflection (Sun, Moon)
    earth_ssb     : Earth SSB position at jd_tt (km, ICRF)
    earth_vel     : Earth SSB velocity at jd_tt (km/day, ICRF)
    obliquity     : true obliquity in degrees
    rot_mat       : pre-composed M_nut @ M_prec rotation matrix

    Returns
    -------
    (longitude, latitude, distance) in degrees, degrees, km
    """
    xyz = _apparent_geocentric_equatorial_vector(
        body_id,
        jd_tt,
        reader,
        barycentric_fn=barycentric_fn,
        deflectors=deflectors,
        earth_ssb=earth_ssb,
        earth_vel=earth_vel,
        rot_mat=rot_mat,
        aberration=True,
    )
    return icrf_to_ecliptic(xyz, obliquity)


def _apply_planetary_light_time(
    body: str, jd_tt: float, reader: KernelReader, earth_ssb: Vec3, barycentric_fn,
) -> tuple[Vec3, float]:
    """Solve reception light time on the TDB axis (NAIF spkltc).

    Sun and Moon use the finite norm guard needed by phase-search enclosures.
    The TDB-at-reception policy differs from the split-TT eclipse route.
    """
    if body not in _NPE_BODY_ROUTE_PAIRS:
        return apply_light_time(body, jd_tt, reader, earth_ssb, barycentric_fn)

    def solve(spk: SpkReader) -> tuple[Vec3, float]:
        epoch_tdb = tt_to_tdb(jd_tt)
        route = _body_barycentric_route(body, spk)

        def emission_position(delay: float) -> Vec3:
            result = (0.0, 0.0, 0.0)
            for center, target in route:
                result = vec_add(result, spk._position_tdb_offset(center, target, epoch_tdb, -delay))
            return result

        return _iterate_light_time(
            earth_ssb, barycentric_fn(body, jd_tt, spk), emission_position,
            guard_norm=body in (Body.SUN, Body.MOON),
        )

    if isinstance(reader, SpkReader):
        return solve(reader)
    if isinstance(reader, KernelPool):
        with reader._read_lease() as snapshot:
            spk = _resolve_primary_spk_reader(reader, snapshot)
            if spk is not None:
                return solve(spk)
    return apply_light_time(body, jd_tt, reader, earth_ssb, barycentric_fn)


def _apparent_geocentric_equatorial_vector(
    body_id,
    jd_tt: float,
    reader: KernelReader,
    *,
    barycentric_fn,
    deflectors: list,
    earth_ssb: Vec3,
    earth_vel: Vec3,
    rot_mat,
    aberration: bool,
) -> Vec3:
    """Return apparent geocentric equatorial-of-date ICRF vector before ecliptic projection."""
    xyz, _lt = _apply_planetary_light_time(body_id, jd_tt, reader, earth_ssb, barycentric_fn)
    if deflectors:
        xyz = apply_deflection(xyz, deflectors)
    if aberration:
        xyz = apply_aberration(xyz, earth_vel)
    return _apply_rotation_matrix(rot_mat, xyz)


def _longitude_rate_contexts(
    jd_tt: float,
    reader: KernelReader,
    *,
    apparent: bool,
    nutation: bool,
) -> tuple[_ApparentContext | None, _ApparentContext | None]:
    """Build or reuse the two contexts that define the longitude derivative."""
    contexts: list[_ApparentContext | None] = []
    for sample_jd in (
        jd_tt - _LONGITUDE_RATE_STEP_DAYS,
        jd_tt + _LONGITUDE_RATE_STEP_DAYS,
    ):
        context = _cached_apparent_context(
            reader,
            jd_tt=sample_jd,
            apparent=apparent,
            nutation=nutation,
        )
        if context is None:
            try:
                context = _build_apparent_context(
                    sample_jd,
                    reader,
                    apparent=apparent,
                    nutation=nutation,
                )
            except OutOfRangeError:
                context = None
            if context is not None:
                _store_apparent_context(
                    reader,
                    jd_tt=sample_jd,
                    apparent=apparent,
                    nutation=nutation,
                    context=context,
                )
        contexts.append(context)
    return contexts[0], contexts[1]


def _geocentric_ecliptic_longitude_for_rate(
    body: str,
    jd_tt: float,
    reader: KernelReader,
    *,
    apparent: bool,
    aberration: bool,
    grav_deflection: bool,
    nutation: bool,
    context: _ApparentContext | None = None,
    projection_obliquity: float | Callable[[float], float] | None = None,
) -> float:
    """Return the canonical geocentric longitude whose derivative is speed."""
    if context is None:
        context = _build_apparent_context(
            jd_tt,
            reader,
            apparent=apparent,
            nutation=nutation,
        )

    if apparent:
        earth_ssb = context.earth_ssb
        earth_vel = context.earth_vel
        if earth_ssb is None or earth_vel is None or context.rot_mat is None:
            raise RuntimeError("apparent longitude-rate context is incomplete")
        deflectors = (
            _deflectors_for_body(body, jd_tt, reader, context)
            if grav_deflection and body not in (Body.SUN, Body.MOON)
            else []
        )
        xyz = _apparent_geocentric_equatorial_vector(
            body,
            jd_tt,
            reader,
            barycentric_fn=lambda b, t, r: _barycentric(
                b, t, r, context.vector_cache
            ),
            deflectors=deflectors,
            earth_ssb=earth_ssb,
            earth_vel=earth_vel,
            rot_mat=context.rot_mat,
            aberration=aberration,
        )
    else:
        xyz = _geocentric(body, jd_tt, reader, context.vector_cache)
        if context.rot_mat is None:
            raise RuntimeError("geometric longitude-rate context is incomplete")
        xyz = _apply_rotation_matrix(context.rot_mat, xyz)

    if callable(projection_obliquity):
        obliquity = projection_obliquity(jd_tt)
    else:
        obliquity = context.obliquity if projection_obliquity is None else projection_obliquity
    longitude, _latitude, _distance = icrf_to_ecliptic(xyz, obliquity)
    return longitude


def _signed_longitude_delta(longitude: float, reference: float) -> float:
    """Return longitude-reference on the continuous branch around reference."""
    return (longitude - reference + 540.0) % 360.0 - 180.0


def _geocentric_longitude_rate(
    body: str,
    jd_tt: float,
    reader: KernelReader,
    *,
    apparent: bool,
    aberration: bool,
    grav_deflection: bool,
    nutation: bool,
    central_longitude: float | None = None,
    central_context: _ApparentContext | None = None,
    rate_contexts: tuple[_ApparentContext | None, _ApparentContext | None] | None = None,
    projection_obliquity: float | Callable[[float], float] | None = None,
) -> float:
    """Differentiate the declared geocentric longitude product in TT days."""
    if central_longitude is None:
        central_longitude = _geocentric_ecliptic_longitude_for_rate(
            body,
            jd_tt,
            reader,
            apparent=apparent,
            aberration=aberration,
            grav_deflection=grav_deflection,
            nutation=nutation,
            context=central_context,
            projection_obliquity=projection_obliquity,
        )
    if rate_contexts is None:
        rate_contexts = _longitude_rate_contexts(
            jd_tt,
            reader,
            apparent=apparent,
            nutation=nutation,
        )

    step = _LONGITUDE_RATE_STEP_DAYS
    minus_context, plus_context = rate_contexts
    minus_longitude: float | None = None
    plus_longitude: float | None = None
    try:
        if minus_context is None:
            raise OutOfRangeError(
                "lower longitude-rate sample is outside coverage", out_of_range_times=True,
            )
        minus_longitude = _geocentric_ecliptic_longitude_for_rate(
            body,
            jd_tt - step,
            reader,
            apparent=apparent,
            aberration=aberration,
            grav_deflection=grav_deflection,
            nutation=nutation,
            context=minus_context,
            projection_obliquity=projection_obliquity,
        )
    except OutOfRangeError:
        pass
    try:
        if plus_context is None:
            raise OutOfRangeError(
                "upper longitude-rate sample is outside coverage", out_of_range_times=True,
            )
        plus_longitude = _geocentric_ecliptic_longitude_for_rate(
            body,
            jd_tt + step,
            reader,
            apparent=apparent,
            aberration=aberration,
            grav_deflection=grav_deflection,
            nutation=nutation,
            context=plus_context,
            projection_obliquity=projection_obliquity,
        )
    except OutOfRangeError:
        pass

    if minus_longitude is not None and plus_longitude is not None:
        return _signed_longitude_delta(plus_longitude, minus_longitude) / (2.0 * step)

    # Preserve endpoint support with a second-order one-sided derivative when
    # the declared kernel coverage does not admit one central sample.
    if plus_longitude is not None:
        plus_two = _geocentric_ecliptic_longitude_for_rate(
            body,
            jd_tt + 2.0 * step,
            reader,
            apparent=apparent,
            aberration=aberration,
            grav_deflection=grav_deflection,
            nutation=nutation,
            projection_obliquity=projection_obliquity,
        )
        delta_one = _signed_longitude_delta(plus_longitude, central_longitude)
        delta_two = _signed_longitude_delta(plus_two, central_longitude)
        return (4.0 * delta_one - delta_two) / (2.0 * step)
    if minus_longitude is not None:
        minus_two = _geocentric_ecliptic_longitude_for_rate(
            body,
            jd_tt - 2.0 * step,
            reader,
            apparent=apparent,
            aberration=aberration,
            grav_deflection=grav_deflection,
            nutation=nutation,
            projection_obliquity=projection_obliquity,
        )
        delta_one = _signed_longitude_delta(minus_longitude, central_longitude)
        delta_two = _signed_longitude_delta(minus_two, central_longitude)
        return (-4.0 * delta_one + delta_two) / (2.0 * step)
    raise OutOfRangeError(
        "longitude rate cannot be evaluated within kernel coverage", out_of_range_times=True,
    )


def _planet_at_default_apparent_geocentric_ecliptic(
    body: str,
    *,
    jd_tt: float,
    reader: KernelReader,
    context: _ApparentContext,
    rate_contexts: tuple[_ApparentContext | None, _ApparentContext | None] | None = None,
) -> PlanetData:
    """
    Fast route for the canonical public single-body chart surface.

    This preserves the same mathematical order as _planet_at_core(), but avoids
    re-checking every generic mode branch on the dominant default path.
    """
    earth_ssb = context.earth_ssb
    earth_vel = context.earth_vel
    rot_mat = context.rot_mat
    if earth_ssb is None or earth_vel is None or rot_mat is None:
        raise RuntimeError("default apparent context is incomplete")

    deflectors = (
        []
        if body in (Body.SUN, Body.MOON)
        else _deflectors_for_body(body, jd_tt, reader, context)
    )

    lon, lat, dist = _apparent_geocentric_ecliptic(
        body, jd_tt, reader,
        barycentric_fn=lambda b, t, r: _barycentric(b, t, r, context.vector_cache),
        deflectors=deflectors,
        earth_ssb=earth_ssb,
        earth_vel=earth_vel,
        obliquity=context.obliquity,
        rot_mat=rot_mat,
    )

    speed = _geocentric_longitude_rate(
        body,
        jd_tt,
        reader,
        apparent=True,
        aberration=True,
        grav_deflection=True,
        nutation=True,
        central_longitude=lon,
        central_context=context,
        rate_contexts=rate_contexts,
    )

    return PlanetData(
        name=body,
        longitude=lon,
        latitude=lat,
        distance=dist,
        speed=speed,
        retrograde=(speed < 0.0),
        is_topocentric=False,
        ephemeris=_position_ephemeris(reader),
    )



_LONGITUDE_ONLY_BODIES = frozenset((
    Body.SUN, Body.MOON, Body.MERCURY, Body.VENUS, Body.MARS, Body.JUPITER, Body.SATURN,
))


def _default_apparent_longitude(
    body: str,
    jd_ut: float,
    reader: KernelReader,
    contexts: dict | None = None,
) -> float:
    """Return ``planet_at(body, jd_ut, reader=reader).longitude`` without its speed.

    The UT1-to-TT conversion, the apparent context and the reduction (light
    time, deflection, aberration, precession, nutation, true-ecliptic
    projection) are those of the default public route, in the same order;
    only the finite-difference longitude rate is omitted. Search loops that
    evaluate thousands of epochs and never read the speed use this.

    ``contexts`` is an optional caller-owned ``{jd_ut: (jd_tt, context)}``
    memo so that several bodies at one epoch share a single context even when
    the reader's small shared cache has moved on. Classical bodies and an
    explicit reader only.
    """
    if body not in _LONGITUDE_ONLY_BODIES:
        raise ValueError("longitude-only route admits the seven classical bodies")
    if reader is None:
        raise ValueError("longitude-only route needs an explicit reader")
    if isinstance(reader, (SpkReader, KernelPool)):
        reader._ensure_open()
    state = None if contexts is None else contexts.get(jd_ut)
    if state is None:
        state = _cached_planet_call_context(
            reader, jd_ut=jd_ut, apparent=True, nutation=True, delta_t_policy=None,
        )
    if state is None:
        jd_tt = _ut1_to_ephemeris_tt(jd_ut, reader, delta_t_policy=None)
        context = _cached_apparent_context(reader, jd_tt=jd_tt, apparent=True, nutation=True)
        if context is None:
            context = _build_apparent_context(jd_tt, reader, apparent=True, nutation=True)
            _store_apparent_context(reader, jd_tt=jd_tt, apparent=True, nutation=True, context=context)
            _store_planet_call_context(
                reader, jd_ut=jd_ut, jd_tt=jd_tt, apparent=True, nutation=True,
                context=context, delta_t_policy=None,
            )
        state = (jd_tt, context)
    if contexts is not None:
        contexts[jd_ut] = state
    jd_tt, context = state
    if context.earth_ssb is None or context.earth_vel is None or context.rot_mat is None:
        raise RuntimeError("default apparent context is incomplete")
    deflectors = (
        []
        if body in (Body.SUN, Body.MOON)
        else _deflectors_for_body(body, jd_tt, reader, context)
    )
    longitude, _latitude, _distance = _apparent_geocentric_ecliptic(
        body, jd_tt, reader,
        barycentric_fn=lambda b, t, r: _barycentric(b, t, r, context.vector_cache),
        deflectors=deflectors,
        earth_ssb=context.earth_ssb,
        earth_vel=context.earth_vel,
        obliquity=context.obliquity,
        rot_mat=context.rot_mat,
    )
    return longitude

def _planet_at_core(
    body: str,
    jd_ut: float,
    *,
    reader: KernelReader,
    obliquity: float | None,
    apparent: bool,
    aberration: bool,
    grav_deflection: bool,
    nutation: bool,
    center: str,
    frame: str,
    observer_lat: float | None,
    observer_lon: float | None,
    observer_elev_m: float,
    lst_deg: float | None,
    jd_tt: float,
    _dpsi_deg: float | None = None,
    _deps_deg: float | None = None,
    _rot_mat=None,
    _vector_cache: _VectorCache | None = None,
    _context: _ApparentContext | None = None,
    _rate_contexts: tuple[_ApparentContext | None, _ApparentContext | None] | None = None,
) -> 'PlanetData | CartesianPosition':
    """Canonical internal planetary pipeline shared by single- and multi-body routes."""
    context = _context
    projection_obliquity = mean_obliquity if frame == "miriade_ecliptic" else obliquity
    if context is not None:
        _vector_cache = context.vector_cache

    dpsi_deg = deps_deg = 0.0
    if nutation:
        if context is not None:
            dpsi_deg, deps_deg = context.dpsi_deg, context.deps_deg
        elif _dpsi_deg is not None and _deps_deg is not None:
            dpsi_deg, deps_deg = _dpsi_deg, _deps_deg
        else:
            dpsi_deg, deps_deg = _nutation(jd_tt)

    if callable(projection_obliquity):
        obliquity = projection_obliquity(jd_tt)
    elif obliquity is None:
        obliquity = context.obliquity if context is not None else (
            mean_obliquity(jd_tt) + (deps_deg if nutation else 0.0)
        )

    if apparent:
        if context is not None and context.earth_ssb is not None and context.earth_vel is not None:
            earth_ssb, earth_vel = context.earth_ssb, context.earth_vel
        else:
            earth_ssb, earth_vel = _earth_barycentric_state(jd_tt, reader, _vector_cache)

        xyz_geo, _lt = _apply_planetary_light_time(
            body,
            jd_tt,
            reader,
            earth_ssb,
            lambda body_, jd_tt_, reader_: _barycentric(body_, jd_tt_, reader_, _vector_cache),
        )

        if center == 'barycentric':
            xyz0 = vec_add(xyz_geo, earth_ssb)
        else:
            xyz0 = xyz_geo
            if grav_deflection and body not in (Body.SUN, Body.MOON):
                if context is not None:
                    xyz0 = apply_deflection(xyz0, _deflectors_for_body(body, jd_tt, reader, context))
                else:
                    sun_geocentric = _geocentric(Body.SUN, jd_tt, reader, _vector_cache)
                    deflectors = [(sun_geocentric, SCHWARZSCHILD_RADII["Sun"])]
                    if body != Body.JUPITER:
                        deflectors.append((_geocentric(Body.JUPITER, jd_tt, reader, _vector_cache), SCHWARZSCHILD_RADII["Jupiter"]))
                    if body != Body.SATURN:
                        deflectors.append((_geocentric(Body.SATURN, jd_tt, reader, _vector_cache), SCHWARZSCHILD_RADII["Saturn"]))
                    xyz0 = apply_deflection(xyz0, deflectors)

            if aberration:
                xyz0 = apply_aberration(xyz0, earth_vel)

        rot_mat = context.rot_mat if context is not None else _rot_mat
        if rot_mat is not None:
            xyz0 = _apply_rotation_matrix(rot_mat, xyz0)
        else:
            xyz0 = mat_vec_mul(precession_matrix_equatorial(jd_tt), xyz0)
            if nutation:
                xyz0 = mat_vec_mul(nutation_matrix_equatorial(jd_tt), xyz0)

    else:
        if center == 'barycentric':
            xyz0 = _barycentric(body, jd_tt, reader, _vector_cache)
        else:
            xyz0 = _geocentric(body, jd_tt, reader, _vector_cache)
        # Geometric versus apparent controls physical light-path corrections,
        # not the orientation of the returned coordinate frame.  PlanetData
        # remains a tropical ecliptic-of-date product in both modes.
        geometric_rot_mat = (
            context.rot_mat
            if context is not None and context.rot_mat is not None
            else _compose_rotation_matrix(jd_tt, with_nutation=nutation)
        )
        xyz0 = _apply_rotation_matrix(
            geometric_rot_mat,
            xyz0,
        )

    if (
        center == 'geocentric'
        and observer_lat is not None
        and observer_lon is not None
        and lst_deg is not None
    ):
        xyz0 = topocentric_correction(
            xyz0,
            observer_lat,
            observer_lon,
            lst_deg,
            observer_elev_m,
            jd_ut=jd_ut,
            observer_frame="equatorial_of_date",
        )
        xyz0 = apply_diurnal_aberration(
            xyz0,
            observer_lat,
            observer_lon,
            lst_deg,
            observer_elev_m,
            jd_ut=jd_ut,
            observer_frame="equatorial_of_date",
        )

    if frame == 'cartesian':
        return CartesianPosition(
            name=body, x=xyz0[0], y=xyz0[1], z=xyz0[2], center=center,
            ephemeris=_position_ephemeris(reader),
        )

    lon, lat, dist = icrf_to_ecliptic(xyz0, obliquity)
    central_longitude = (
        lon
        if center == 'geocentric'
        and observer_lat is None
        and observer_lon is None
        and lst_deg is None
        else None
    )
    speed = _geocentric_longitude_rate(
        body,
        jd_tt,
        reader,
        apparent=apparent,
        aberration=aberration,
        grav_deflection=grav_deflection,
        nutation=nutation,
        central_longitude=central_longitude,
        central_context=context,
        rate_contexts=_rate_contexts,
        projection_obliquity=projection_obliquity,
    )

    _topocentric = (center == 'geocentric' and observer_lat is not None and observer_lon is not None)
    return PlanetData(
        name=body,
        longitude=lon,
        latitude=lat,
        distance=dist,
        speed=speed,
        retrograde=(speed < 0.0),
        is_topocentric=_topocentric,
        ephemeris=_position_ephemeris(reader),
        frame=frame,
    )


def _stage_longitude(xyz: Vec3, obliquity_deg: float) -> float:
    lon, _lat, _dist = icrf_to_ecliptic(xyz, obliquity_deg)
    return lon


def _stage_delta_arcsec(next_lon: float, prev_lon: float) -> float:
    delta = (next_lon - prev_lon + 540.0) % 360.0 - 180.0
    return round(delta * 3600.0, 6)


def _rounded_longitude(lon: float) -> float:
    return round(normalize_degrees(lon), 6)


def _validate_observer_arguments(
    surface: str,
    observer_lat: float | None,
    observer_lon: float | None,
    lst_deg: float | None,
) -> None:
    """Require an unambiguous all-or-none topocentric observer vessel."""
    supplied = (observer_lat is not None, observer_lon is not None, lst_deg is not None)
    if any(supplied) and not all(supplied):
        raise ValueError(
            f"{surface}: observer_lat, observer_lon, and lst_deg must be "
            "provided together."
        )
    if observer_lat is not None and not -90.0 <= observer_lat <= 90.0:
        raise ValueError(
            f"{surface}: observer_lat must be in [-90, +90] degrees; "
            f"got {observer_lat}"
        )
    for label, value in (("observer_lon", observer_lon), ("lst_deg", lst_deg)):
        if value is not None and not math.isfinite(value):
            raise ValueError(f"{surface}: {label} must be finite; got {value}")


def planet_reduction_breakdown_at(
    body: str,
    jd_ut: float,
    reader: KernelReader | None = None,
    *,
    apparent: bool = True,
    aberration: bool = True,
    grav_deflection: bool = True,
    nutation: bool = True,
    observer_lat: float | None = None,
    observer_lon: float | None = None,
    observer_elev_m: float = 0.0,
    lst_deg: float | None = None,
    delta_t_policy: 'DeltaTPolicy | None' = None,
) -> PlanetReductionBreakdown:
    """
    Return the visible geocentric longitude correction stages for one body.

    Governing object: an ordered apparent-place reduction from geometric
    geocentric ICRF/J2000 direction to the final true-of-date ecliptic
    direction. Stages 0-4 are projected in the fixed J2000 ecliptic, stage 5
    in the mean equator/ecliptic of date, and stages 6-7 in the true
    equator/ecliptic of date. The nutation contribution is reported as dpsi,
    because that is the physical longitude term, not a re-projected residual.

    The comet front-door path is intentionally not folded into this planetary
    contract: comet kernels are heliocentric small-body surfaces with their own
    routing law.
    """
    _validate_observer_arguments(
        "planet_reduction_breakdown_at",
        observer_lat,
        observer_lon,
        lst_deg,
    )
    small_body = _resolve_small_body_name(body)

    if reader is None:
        reader = get_active_reader()
        if reader is None:
            raise MissingKernelError(
                "No planetary kernel is provided and no active reader context was found. "
                "Pass a reader explicitly or use the Moira facade."
            )

    target_id = body
    canonical_body = body
    vector_cache: _VectorCache = {}
    if small_body is not None:
        family, canonical_name = small_body
        canonical_body = canonical_name
        if family == "comet":
            raise ValueError(
                "planet_reduction_breakdown_at: comet bodies require a separate "
                "heliocentric small-body reduction contract."
            )
        from .asteroids import ASTEROID_NAIF

        target_id = ASTEROID_NAIF[canonical_name]

        def barycentric_fn(body_id, jd_tt_value, active_reader):
            return active_reader.position(0, body_id, jd_tt_value)

    else:

        def barycentric_fn(body_id, jd_tt_value, active_reader):
            return _barycentric(body_id, jd_tt_value, active_reader, vector_cache)

    jd_tt = _ut1_to_ephemeris_tt(
        jd_ut,
        reader,
        delta_t_policy=delta_t_policy,
    )
    mean_eps = mean_obliquity(jd_tt)
    dpsi_deg, deps_deg = _nutation(jd_tt)
    true_eps = mean_eps + deps_deg
    dpsi_arcsec = round(dpsi_deg * 3600.0, 6)
    deps_arcsec = round(deps_deg * 3600.0, 6)

    earth_ssb, earth_vel = _earth_barycentric_state(jd_tt, reader, vector_cache)
    body_barycentric = barycentric_fn(target_id, jd_tt, reader)
    xyz0 = vec_sub(body_barycentric, earth_ssb)
    lon0 = _stage_longitude(xyz0, _J2000_ECLIPTIC_OBLIQUITY_DEG)

    stages: list[PlanetReductionStage] = [
        PlanetReductionStage(
            num=0,
            name="Geometric geocentric",
            note="SSB to body minus SSB to Earth",
            delta=None,
            enabled=True,
            ref_pos=_rounded_longitude(lon0),
        )
    ]
    stage_longitudes: dict[str, float] = {
        "base": _rounded_longitude(lon0),
        "geometric_geocentric": _rounded_longitude(lon0),
    }

    if apparent:
        xyz1, light_time_days = _apply_planetary_light_time(
            target_id,
            jd_tt,
            reader,
            earth_ssb,
            barycentric_fn,
        )
    else:
        xyz1 = xyz0
        light_time_days = 0.0
    lon1 = _stage_longitude(xyz1, _J2000_ECLIPTIC_OBLIQUITY_DEG)
    stages.append(
        PlanetReductionStage(
            num=1,
            name="Light-time iteration",
            note=f"tau = {light_time_days:.6f} d; {light_time_days * 1440.0:.3f} min",
            delta=_stage_delta_arcsec(lon1, lon0) if apparent else 0.0,
            enabled=apparent,
        )
    )
    stage_longitudes["light_time"] = _rounded_longitude(lon1)
    # Legacy website adapters use "geometric" for the post-light-time
    # astrometric direction; keep that compatibility key separate from stage 0.
    stage_longitudes["geometric"] = _rounded_longitude(lon1)

    deflection_enabled = (
        apparent and grav_deflection and canonical_body not in (Body.SUN, Body.MOON)
    )
    if deflection_enabled:
        if small_body is not None:
            from .asteroids import _asteroid_deflectors

            deflectors = _asteroid_deflectors(jd_tt, reader, earth_ssb)
        else:
            context = _ApparentContext(
                jd_tt=jd_tt,
                reader=reader,
                apparent=apparent,
                nutation=nutation,
                dpsi_deg=dpsi_deg,
                deps_deg=deps_deg,
                obliquity=true_eps if nutation else mean_eps,
                rot_mat=None,
                vector_cache=vector_cache,
                earth_ssb=earth_ssb,
                earth_vel=earth_vel,
            )
            deflectors = _deflectors_for_body(canonical_body, jd_tt, reader, context)
        xyz2 = apply_deflection(xyz1, deflectors)
    else:
        xyz2 = xyz1
    lon2 = _stage_longitude(xyz2, _J2000_ECLIPTIC_OBLIQUITY_DEG)
    stages.append(
        PlanetReductionStage(
            num=2,
            name="Gravitational deflection",
            note="Sun, Jupiter, Saturn",
            delta=_stage_delta_arcsec(lon2, lon1) if deflection_enabled else 0.0,
            enabled=deflection_enabled,
        )
    )
    stage_longitudes["gravitational_deflection"] = _rounded_longitude(lon2)

    aberration_enabled = apparent and aberration
    xyz3 = apply_aberration(xyz2, earth_vel) if aberration_enabled else xyz2
    lon3 = _stage_longitude(xyz3, _J2000_ECLIPTIC_OBLIQUITY_DEG)
    stages.append(
        PlanetReductionStage(
            num=3,
            name="Annual aberration",
            note="Earth barycentric velocity; relativistic",
            delta=_stage_delta_arcsec(lon3, lon2) if aberration_enabled else 0.0,
            enabled=aberration_enabled,
        )
    )
    stage_longitudes["annual_aberration"] = _rounded_longitude(lon3)

    # The following bias-inclusive precession matrix owns frame bias.  Retain
    # the named pedagogic stage as a receipt, but do not apply bias twice.
    frame_bias_enabled = False
    xyz4 = xyz3
    lon4 = lon3
    stages.append(
        PlanetReductionStage(
            num=4,
            name="IAU 2006 frame bias",
            note="Owned by following bias-inclusive precession",
            delta=_stage_delta_arcsec(lon4, lon3) if frame_bias_enabled else 0.0,
            enabled=frame_bias_enabled,
        )
    )
    stage_longitudes["frame_bias"] = _rounded_longitude(lon4)

    precession_enabled = True
    xyz5 = mat_vec_mul(precession_matrix_equatorial(jd_tt), xyz4)
    lon5 = _stage_longitude(
        xyz5,
        mean_eps,
    )
    stages.append(
        PlanetReductionStage(
            num=5,
            name="IAU 2006 precession",
            note="P03 polynomial; mean equator of date",
            delta=_stage_delta_arcsec(lon5, lon4) if precession_enabled else 0.0,
            enabled=precession_enabled,
        )
    )
    stage_longitudes["precession"] = _rounded_longitude(lon5)

    nutation_enabled = nutation
    xyz6 = mat_vec_mul(nutation_matrix_equatorial(jd_tt), xyz5) if nutation_enabled else xyz5
    lon6 = _stage_longitude(xyz6, true_eps if nutation_enabled else mean_eps)
    stages.append(
        PlanetReductionStage(
            num=6,
            name="IAU 2000A nutation",
            note=f"dpsi {dpsi_arcsec:+.6f} arcsec; deps {deps_arcsec:+.6f} arcsec",
            delta=dpsi_arcsec if nutation_enabled else 0.0,
            enabled=nutation_enabled,
        )
    )
    stage_longitudes["nutation"] = _rounded_longitude(lon6)
    stage_longitudes["geocentric"] = _rounded_longitude(lon6)

    topocentric_enabled = (
        observer_lat is not None
        and observer_lon is not None
        and lst_deg is not None
    )
    if topocentric_enabled:
        xyz7 = topocentric_correction(
            xyz6,
            observer_lat,
            observer_lon,
            lst_deg,
            observer_elev_m,
            jd_ut=jd_ut,
            observer_frame="equatorial_of_date",
        )
    else:
        xyz7 = xyz6
    lon7 = _stage_longitude(xyz7, true_eps if nutation_enabled else mean_eps)
    stages.append(
        PlanetReductionStage(
            num=7,
            name="Topocentric parallax",
            note="WGS-84; applied" if topocentric_enabled else "WGS-84; disabled",
            delta=_stage_delta_arcsec(lon7, lon6) if topocentric_enabled else 0.0,
            enabled=topocentric_enabled,
        )
    )
    if topocentric_enabled:
        xyz8 = apply_diurnal_aberration(
            xyz7,
            observer_lat,
            observer_lon,
            lst_deg,
            observer_elev_m,
            jd_ut=jd_ut,
            observer_frame="equatorial_of_date",
        )
    else:
        xyz8 = xyz7
    lon8 = _stage_longitude(xyz8, true_eps if nutation_enabled else mean_eps)
    stages.append(
        PlanetReductionStage(
            num=8,
            name="Topocentric diurnal aberration",
            note="IERS Earth rotation; applied" if topocentric_enabled else "disabled",
            delta=_stage_delta_arcsec(lon8, lon7) if topocentric_enabled else 0.0,
            enabled=topocentric_enabled,
        )
    )
    stage_longitudes["diurnal_aberration"] = _rounded_longitude(lon8)
    stage_longitudes["topocentric"] = _rounded_longitude(lon8)

    total = round(
        sum(stage.delta for stage in stages if stage.delta is not None and stage.enabled),
        6,
    )
    return PlanetReductionBreakdown(
        stages=tuple(stages),
        total_delta_arcsec=total,
        stage_longitudes=stage_longitudes,
        geocentric_longitude=_rounded_longitude(lon6),
    )


# ---------------------------------------------------------------------------
# Public API: single body
# ---------------------------------------------------------------------------

def _validate_miriade_projection(
    bodies: Iterable[str],
    *,
    apparent: bool,
    nutation: bool,
    center: str,
    observer_lat: float | None,
    obliquity: float | None = None,
) -> None:
    """Require the supported apparent true-equator and mean-obliquity product."""
    if (
        not apparent or not nutation or center != "geocentric"
        or observer_lat is not None or obliquity is not None
        or any(body not in Body.ALL_PLANETS for body in bodies)
    ):
        raise ValueError(
            "miriade_ecliptic requires an apparent geocentric major-body position "
            "with nutation and automatic mean obliquity"
        )


def _planet_at_impl(
    body: str,
    jd_ut: float,
    reader: KernelReader | None = None,
    obliquity: float | None = None,
    apparent: bool = True,
    aberration: bool = True,
    grav_deflection: bool = True,
    nutation: bool = True,
    center: str = 'geocentric',
    frame: str = 'ecliptic',
    observer_lat: float | None = None,
    observer_lon: float | None = None,
    observer_elev_m: float = 0.0,
    lst_deg: float | None = None,
    jd_tt: float | None = None,
    delta_t_policy: 'DeltaTPolicy | None' = None,
    _workspace: _PlanetReductionWorkspace | None = None,
) -> 'PlanetData | CartesianPosition':
    """
    Compute the ecliptic or cartesian position of one body on the admitted
    geocentric, topocentric, or barycentric planetary surfaces.

    Executes the full apparent-position pipeline when ``apparent=True``:
    light-time correction → gravitational deflection → annual aberration →
    frame bias → precession → nutation → optional topocentric correction →
    ecliptic projection. When ``apparent=False``, omits the physical
    light-time, deflection, and aberration corrections while retaining the
    declared ecliptic-of-date frame transformation.

    Individual correction stages can be disabled independently via the
    ``aberration``, ``grav_deflection``, and ``nutation`` switches. The
    aberration and deflection switches only affect the pipeline when
    ``apparent=True``. Nutation remains an explicit output-frame choice in
    both physical modes.

    Args:
        body: A ``Body.*`` string constant or an admitted small-body name.
            Cross-family collisions require an ``asteroid:`` or ``comet:``
            qualifier (for example, ``"comet:Halley"``).
        jd_ut: Julian Day Number in Universal Time (UT1).
        reader: Active ``KernelReader``. If ``None``, planets.py requires an
            active contextual reader from the facade or a manual
            ``use_reader_override(...)`` scope.
        obliquity: Obliquity of the ecliptic in degrees. If ``None``, it is
            computed automatically: true obliquity (mean + nutation) when
            ``nutation=True``, mean obliquity when ``nutation=False``.
        apparent: If ``True`` (default), apply light-time, aberration, and
            deflection to produce apparent positions. If ``False``, return
            geometric positions in the same ecliptic-of-date orientation.
        aberration: If ``True`` (default), apply annual aberration correction.
            Ignored when ``apparent=False``. Has no effect when
            ``center='barycentric'`` (aberration is an observer-centric term).
        grav_deflection: If ``True`` (default), apply gravitational deflection.
            Ignored when ``apparent=False`` or ``center='barycentric'``.
        nutation: If ``True`` (default), apply the nutation matrix and use true
            obliquity for the ecliptic projection. When ``False``, the nutation
            step is skipped and mean obliquity is used in either physical mode.
        center: Reference centre for the position vector. ``'geocentric'``
            (default) returns the position relative to Earth's centre.
            ``'barycentric'`` returns the position relative to the Solar System
            Barycentre; in this mode aberration and deflection are not applied
            (they are observer-centric corrections), but frame rotations
            (frame bias, precession, nutation) still apply when
            ``apparent=True``.
        frame: Standard ``'ecliptic'``, equatorial-of-date ``'cartesian'``,
            or ``'miriade_ecliptic'`` for apparent geocentric major-body
            positions. The Miriade convention retains the true equator of
            date and uses mean obliquity for ecliptic projection.
        observer_lat: Geographic latitude of the observer in degrees. Required
            together with ``observer_lon`` and ``lst_deg`` to apply
            topocentric parallax correction. Has no effect when
            ``center='barycentric'``.
        observer_lon: Geographic longitude of the observer in degrees.
        observer_elev_m: Observer elevation above sea level in metres.
            Defaults to 0.0.
        lst_deg: Local Sidereal Time in degrees. Required when topocentric
            correction is requested.
        jd_tt: Julian Day in Terrestrial Time (TT). Computed from ``jd_ut``
            if ``None``. An explicit override is isolated from the ordinary
            UT1-derived same-call cache.

        ``_workspace`` is an opaque internal reduction vessel. It is not a
        supported public calculation option and is never exported. The public
        wrapper temporarily retains compatibility-only internal reduction hooks
        for one deprecation cycle; those hooks are validated and then collapsed
        into this single workspace.

    Returns:
        A ``PlanetData`` vessel (default) or a ``CartesianPosition`` vessel
        when ``frame='cartesian'``. Note: ``PlanetData.speed`` is always the
        astrometric geocentric longitude rate regardless of ``center``.

    Raises:
        MissingKernelError: If ``reader`` is ``None`` and no active reader
            context exists.
        KeyError: If the active kernel set contains no segment for the
            requested body.
        ValueError: If ``center`` or ``frame`` is not a recognised string.
        ValueError: If ``observer_lat`` or ``observer_lon`` is provided without
            ``lst_deg`` — topocentric correction requires all three.
        AmbiguousSmallBodyNameError: If an unqualified small-body name occurs
            in both the asteroid and comet catalogs.

    Side effects:
        May attach bounded thread-local memoization state to a mutable reader.
        No kernel content is changed and no external I/O is performed beyond
        the reader's ordinary SPK reads.
    """
    if center not in ('geocentric', 'barycentric'):
        raise ValueError(f"center must be 'geocentric' or 'barycentric', got {center!r}")
    if frame not in ("ecliptic", "cartesian", "miriade_ecliptic"):
        raise ValueError(f"frame must be 'ecliptic', 'cartesian' or 'miriade_ecliptic', got {frame!r}")
    _validate_observer_arguments("planet_at", observer_lat, observer_lon, lst_deg)
    if frame == "miriade_ecliptic":
        _validate_miriade_projection(
            (body,), apparent=apparent, nutation=nutation, center=center,
            observer_lat=observer_lat, obliquity=obliquity,
        )
    small_body = _resolve_small_body_name(body)

    if reader is None:
        reader = get_active_reader()
        if reader is None:
            raise MissingKernelError(
                "No planetary kernel is provided and no active reader context was found. "
                "Pass a reader explicitly or use the Moira facade."
            )

    # A warmed reduction may never reach the reader's ordinary state reads.
    if isinstance(reader, (SpkReader, KernelPool)):
        reader._ensure_open()

    if small_body is not None:
        if _reader_uses_inpop19a(reader):
            raise ValueError("INPOP19a planetary positions require the Sun, Moon, a planet or Pluto")
        family, canonical_name = small_body
        # Topocentric asteroid pipeline: delegate to sky_position_at() which
        # already handles the full topocentric correction chain for asteroids,
        # then convert RA/Dec back to ecliptic longitude/latitude.
        if family == "asteroid" and observer_lat is not None and observer_lon is not None:
            if (
                not apparent
                or center != "geocentric"
                or frame != "ecliptic"
                or obliquity is not None
                or jd_tt is not None
                or delta_t_policy is not None
            ):
                raise _small_body_mode_error("planet_at", "asteroid")
            sky = _sky_position_at_impl(
                body,
                jd_ut,
                observer_lat=observer_lat,
                observer_lon=observer_lon,
                observer_elev_m=observer_elev_m,
                reader=reader,
                aberration=aberration,
                grav_deflection=grav_deflection,
                nutation=nutation,
                refraction=False,
                _lst_deg_override=lst_deg,
            )
            # Determine obliquity for the RA/Dec → ecliptic conversion.
            _jd_tt = _ut1_to_ephemeris_tt(jd_ut, reader)
            obl = true_obliquity(_jd_tt) if nutation else mean_obliquity(_jd_tt)
            lon_ecl, lat_ecl = equatorial_to_ecliptic(
                sky.right_ascension, sky.declination, obl
            )
            # Compute geocentric speed via finite difference (same as _asteroid_at_with_flags).
            from .asteroids import _asteroid_at_with_flags
            geo = _asteroid_at_with_flags(
                canonical_name, jd_ut, reader=reader,
                apparent=apparent, aberration=aberration,
                grav_deflection=grav_deflection, nutation=nutation,
            )
            return PlanetData(
                name=canonical_name,
                longitude=lon_ecl,
                latitude=lat_ecl,
                distance=sky.distance,
                speed=geo.speed,
                retrograde=geo.retrograde,
                is_topocentric=True,
            )
        if not _small_body_mode_is_supported(
            apparent=apparent,
            aberration=aberration,
            grav_deflection=grav_deflection,
            nutation=nutation,
            center=center,
            frame=frame,
            observer_lat=observer_lat,
            observer_lon=observer_lon,
            observer_elev_m=observer_elev_m,
            lst_deg=lst_deg,
            obliquity=obliquity,
            jd_tt=jd_tt,
            delta_t_policy=delta_t_policy,
        ):
            raise _small_body_mode_error("planet_at", family)
        if family == "asteroid":
            from .asteroids import _asteroid_at_with_flags
            return _planet_data_from_asteroid_result(
                _asteroid_at_with_flags(
                    canonical_name, jd_ut, reader=reader,
                    apparent=apparent,
                    aberration=aberration,
                    grav_deflection=grav_deflection,
                    nutation=nutation,
                )
            )
        # Comet partial-correction modes are not yet supported.
        if not (apparent and aberration and grav_deflection and nutation):
            raise _small_body_mode_error("planet_at", "comet")
        from .comets import comet_at
        return _planet_data_from_comet_result(
            comet_at(canonical_name, jd_ut, reader=reader)
        )

    context = None if _workspace is None else _workspace.context
    rate_contexts = None if _workspace is None else _workspace.rate_contexts
    injected_context = context is not None
    explicit_jd_tt = jd_tt is not None
    if jd_tt is None and context is None and apparent:
        cached_state = _cached_planet_call_context(
            reader,
            jd_ut=jd_ut,
            apparent=apparent,
            nutation=nutation,
            delta_t_policy=delta_t_policy,
        )
        if cached_state is not None:
            jd_tt, context = cached_state

    if jd_tt is None:
        jd_tt = _ut1_to_ephemeris_tt(
            jd_ut,
            reader,
            delta_t_policy=delta_t_policy,
        )

    if injected_context:
        _validate_apparent_context(
            "planet_at",
            context,
            jd_tt=jd_tt,
            reader=reader,
            apparent=apparent,
            nutation=nutation,
        )
    built_context = False
    if context is None and apparent:
        context = _cached_apparent_context(
            reader,
            jd_tt=jd_tt,
            apparent=apparent,
            nutation=nutation,
        )
    if context is None and apparent:
        context = _build_apparent_context(
            jd_tt,
            reader,
            apparent=apparent,
            nutation=nutation,
        )
        built_context = True
        _store_apparent_context(
            reader,
            jd_tt=jd_tt,
            apparent=apparent,
            nutation=nutation,
            context=context,
        )

    if built_context and context is not None and not explicit_jd_tt:
        _store_planet_call_context(
            reader,
            jd_ut=jd_ut,
            jd_tt=jd_tt,
            apparent=apparent,
            nutation=nutation,
            context=context,
            delta_t_policy=delta_t_policy,
        )

    if (
        context is not None
        and obliquity is None
        and apparent
        and aberration
        and grav_deflection
        and nutation
        and center == 'geocentric'
        and frame == 'ecliptic'
        and observer_lat is None
        and observer_lon is None
        and lst_deg is None
        and observer_elev_m == 0.0
    ):
        return _planet_at_default_apparent_geocentric_ecliptic(
            body,
            jd_tt=jd_tt,
            reader=reader,
            context=context,
            rate_contexts=rate_contexts,
        )

    dpsi_deg = None if context is None else context.dpsi_deg
    deps_deg = None if context is None else context.deps_deg
    rot_mat = None if context is None else context.rot_mat
    vector_cache = None if context is None else context.vector_cache

    return _planet_at_core(
        body,
        jd_ut,
        reader=reader,
        obliquity=obliquity,
        apparent=apparent,
        aberration=aberration,
        grav_deflection=grav_deflection,
        nutation=nutation,
        center=center,
        frame=frame,
        observer_lat=observer_lat,
        observer_lon=observer_lon,
        observer_elev_m=observer_elev_m,
        lst_deg=lst_deg,
        jd_tt=jd_tt,
        _dpsi_deg=dpsi_deg,
        _deps_deg=deps_deg,
        _rot_mat=rot_mat,
        _vector_cache=vector_cache,
        _context=context,
        _rate_contexts=rate_contexts,
    )


def planet_at(
    body: str,
    jd_ut: float,
    reader: KernelReader | None = None,
    obliquity: float | None = None,
    apparent: bool = True,
    aberration: bool = True,
    grav_deflection: bool = True,
    nutation: bool = True,
    center: str = 'geocentric',
    frame: str = 'ecliptic',
    observer_lat: float | None = None,
    observer_lon: float | None = None,
    observer_elev_m: float = 0.0,
    lst_deg: float | None = None,
    jd_tt: float | None = None,
    delta_t_policy: 'DeltaTPolicy | None' = None,
    _dpsi_deg: float | None = None,
    _deps_deg: float | None = None,
    _rot_mat=None,
    _vector_cache: _VectorCache | None = None,
    _context: _ApparentContext | None = None,
) -> 'PlanetData | CartesianPosition':
    """Compatibility wrapper over the private planetary reduction entry point."""
    private_inputs_supplied = (
        _context is not None
        or _vector_cache is not None
        or _dpsi_deg is not None
        or _deps_deg is not None
        or _rot_mat is not None
    )
    if private_inputs_supplied:
        warnings.warn(
            "planet_at() private reduction hooks are deprecated and will be "
            "removed after one compatibility release; use only documented "
            "public calculation parameters",
            DeprecationWarning,
            stacklevel=2,
        )
    _validate_private_workspace_inputs(
        "planet_at",
        _context,
        vector_cache=_vector_cache,
        dpsi_deg=_dpsi_deg,
        deps_deg=_deps_deg,
        rot_mat=_rot_mat,
    )
    workspace = (
        None
        if _context is None
        else _PlanetReductionWorkspace(context=_context)
    )
    return _planet_at_impl(
        body,
        jd_ut,
        reader=reader,
        obliquity=obliquity,
        apparent=apparent,
        aberration=aberration,
        grav_deflection=grav_deflection,
        nutation=nutation,
        center=center,
        frame=frame,
        observer_lat=observer_lat,
        observer_lon=observer_lon,
        observer_elev_m=observer_elev_m,
        lst_deg=lst_deg,
        jd_tt=jd_tt,
        delta_t_policy=delta_t_policy,
        _workspace=workspace,
    )


# Preserve the complete public API documentation on the compatibility wrapper
# while keeping the large reduction implementation private.
planet_at.__doc__ = _planet_at_impl.__doc__


def _comet_topocentric_equatorial_vector(
    name: str,
    jd_ut: float,
    context: _ApparentContext,
    *,
    observer_lat: float,
    observer_lon: float,
    observer_elev_m: float,
    lst_deg: float,
    aberration: bool,
    grav_deflection: bool,
) -> Vec3:
    """Reduce a comet's reception ray from the station to equatorial of date."""
    from .comets import COMET_NAIF, _comet_kernel, _sun_barycentric

    reader = context.reader
    body_id = COMET_NAIF[name]
    kernel = _comet_kernel(name, body_id, reader)

    station_of_date = _observer_position_icrf(
        observer_lat,
        observer_lon,
        lst_deg,
        observer_elev_m,
        jd_ut=jd_ut,
        observer_frame="equatorial_of_date",
    )
    to_icrf = tuple(zip(*context.rot_mat))
    observer_ssb = vec_add(context.earth_ssb, mat_vec_mul(to_icrf, station_of_date))

    def sun_at(epoch_tdb: float) -> Vec3:
        return _sun_barycentric(tdb_to_tt(epoch_tdb), reader)

    def comet_at_emission(delay: float) -> Vec3:
        emission_tdb = reception_tdb - delay
        return vec_add(kernel.position_tdb(10, body_id, emission_tdb), sun_at(emission_tdb))

    reception_tdb = tt_to_tdb(context.jd_tt)
    reception_sun = sun_at(reception_tdb)
    reception_comet = vec_add(kernel.position_tdb(10, body_id, reception_tdb), reception_sun)
    ray, _ = _iterate_light_time(observer_ssb, reception_comet, comet_at_emission)
    if grav_deflection:
        ray = apply_deflection(
            ray, [(vec_sub(reception_sun, observer_ssb), SCHWARZSCHILD_RADII["Sun"])]
        )

    station_velocity = mat_vec_mul(
        to_icrf,
        _observer_velocity_icrf(station_of_date, observer_frame="equatorial_of_date"),
    )
    observer_velocity = vec_add(context.earth_vel, station_velocity) if aberration else station_velocity
    return _apply_rotation_matrix(context.rot_mat, apply_aberration(ray, observer_velocity))


def _sky_position_at_impl(
    body: str,
    jd_ut: float,
    observer_lat: float,
    observer_lon: float,
    observer_elev_m: float = 0.0,
    reader: KernelReader | None = None,
    aberration: bool = True,
    grav_deflection: bool = True,
    nutation: bool = True,
    refraction: bool = True,
    pressure_mbar: float = 1013.25,
    temperature_c: float = 10.0,
    relative_humidity: float = 0.0,
    delta_t_policy: 'DeltaTPolicy | None' = None,
    _vector_cache: _VectorCache | None = None,
    _context: _ApparentContext | None = None,
    _lst_deg_override: float | None = None,
) -> SkyPosition:
    """
    Compute the apparent topocentric equatorial and horizontal position of a body.

    Executes the admitted apparent/topocentric pipeline: light-time
    correction → gravitational deflection → annual aberration → frame bias
    → precession → nutation → topocentric correction → diurnal aberration
    → optional atmospheric refraction, then projects to RA/Dec and Az/Alt.
    Comets use the WGS-84 station in the reception light-time solve, followed
    by Sun-only deflection and aberration from the observer's velocity.

    Individual correction stages can be disabled via the ``aberration``,
    ``grav_deflection``, ``nutation``, and ``refraction`` switches. The first
    three correspond to conventional "no aberration", "no gravitational
    deflection", and "no nutation" flag families respectively.

    Args:
        body: A ``Body.*`` string constant or an admitted small-body name.
            Cross-family collisions require an ``asteroid:`` or ``comet:``
            qualifier.
        jd_ut: Julian Day Number in Universal Time (UT1).
        observer_lat: Geographic latitude of the observer in degrees.
        observer_lon: Geographic longitude of the observer in degrees.
        observer_elev_m: Observer elevation above sea level in metres.
            Defaults to 0.0.
        reader: Active ``KernelReader``. If ``None``, planets.py requires an
            active contextual reader from the facade or a manual
            ``use_reader_override(...)`` scope.
        aberration: If ``True`` (default), apply annual aberration correction.
        grav_deflection: If ``True`` (default), apply gravitational deflection.
        nutation: If ``True`` (default), apply the nutation matrix. When
            ``False``, mean obliquity is used for the equatorial projection.
        refraction: If ``True`` (default), apply atmospheric refraction to
            convert the geometric altitude to the apparent observed altitude.
            Set to ``False`` for geometric/astrometric altitude output.
        pressure_mbar: Atmospheric pressure in millibars. Used only when
            ``refraction=True``. Defaults to 1013.25 mbar.
        temperature_c: Air temperature in degrees Celsius. Used only when
            ``refraction=True``. Defaults to 10.0 °C.
        relative_humidity: Relative humidity 0–1. Used only when
            ``refraction=True``. When non-zero, incorporates water-vapour
            partial pressure into the refractivity correction (Magnus
            approximation). Defaults to 0.0 (dry air).

    Returns:
        A ``SkyPosition`` vessel containing right ascension, declination,
        azimuth, altitude (all in degrees), and distance in kilometres.
        When ``refraction=True``, altitude is the apparent (observed) altitude.

    Raises:
        MissingKernelError: If ``reader`` is ``None`` and no active reader
            context exists.
        KeyError: If the active kernel set contains no segment for the
            requested body.
        AmbiguousSmallBodyNameError: If an unqualified small-body name occurs
            in both the asteroid and comet catalogs.

    Side effects:
        None beyond reading from the active kernel context.
    """
    small_body = _resolve_small_body_name(body)

    if reader is None:
        reader = get_active_reader()
        if reader is None:
            raise MissingKernelError(
                "No planetary kernel is provided and no active reader context was found. "
                "Pass a reader explicitly or use the Moira facade."
            )

    jd_tt = _ut1_to_ephemeris_tt(
        jd_ut,
        reader,
        delta_t_policy=delta_t_policy,
    )
    if _context is not None:
        _validate_apparent_context(
            "sky_position_at",
            _context,
            jd_tt=jd_tt,
            reader=reader,
            apparent=True,
            nutation=nutation,
        )
    _validate_private_workspace_inputs(
        "sky_position_at",
        _context,
        vector_cache=_vector_cache,
    )
    context = _context or _build_apparent_context(
        jd_tt,
        reader,
        apparent=True,
        nutation=nutation,
        vector_cache=_vector_cache,
    )
    _vector_cache = context.vector_cache
    dpsi_deg, deps_deg = context.dpsi_deg, context.deps_deg
    obliquity = context.obliquity
    earth_ssb = context.earth_ssb
    earth_vel = context.earth_vel
    rot_mat = context.rot_mat

    if small_body is not None:
        family, canonical_name = small_body
        lst_deg = (
            _lst_deg_override
            if _lst_deg_override is not None
            else local_sidereal_time(jd_ut, observer_lon, dpsi_deg, obliquity, jd_tt)
        )
        if family == "asteroid":
            from .asteroids import _asteroid_apparent_equatorial_vector

            xyz = _asteroid_apparent_equatorial_vector(
                canonical_name,
                jd_tt,
                reader,
                earth_ssb=earth_ssb,
                earth_vel=earth_vel,
                rot_mat=rot_mat,
                aberration=aberration,
                grav_deflection=grav_deflection,
            )
            xyz = topocentric_correction(
                xyz,
                observer_lat,
                observer_lon,
                lst_deg,
                observer_elev_m,
                jd_ut=jd_ut,
                observer_frame="equatorial_of_date",
            )
            xyz = apply_diurnal_aberration(
                xyz,
                observer_lat,
                observer_lon,
                lst_deg,
                observer_elev_m,
                jd_ut=jd_ut,
                observer_frame="equatorial_of_date",
            )
        else:
            xyz = _comet_topocentric_equatorial_vector(
                canonical_name,
                jd_ut,
                context,
                observer_lat=observer_lat,
                observer_lon=observer_lon,
                observer_elev_m=observer_elev_m,
                lst_deg=lst_deg,
                aberration=aberration,
                grav_deflection=grav_deflection,
            )
        ra_deg, dec_deg, dist = icrf_to_equatorial(xyz)
        az_deg, alt_deg = equatorial_to_horizontal(ra_deg, dec_deg, lst_deg, observer_lat)
        if refraction:
            alt_deg = apply_refraction(
                alt_deg,
                pressure_mbar=pressure_mbar,
                temperature_c=temperature_c,
                relative_humidity=relative_humidity,
            )
        return SkyPosition(
            name=canonical_name,
            right_ascension=ra_deg,
            declination=dec_deg,
            azimuth=az_deg,
            altitude=alt_deg,
            distance=dist,
        )

    # Step 1: Light-time correction
    xyz, _lt = _apply_planetary_light_time(
        body,
        jd_tt,
        reader,
        earth_ssb,
        lambda body_, jd_tt_, reader_: _barycentric(body_, jd_tt_, reader_, _vector_cache),
    )

    # Step 2: Gravitational deflection (skip for Sun/Moon, or if disabled)
    # IAU SOFA LDBODY: Sun (~1.75" at limb) + Jupiter (~16 µas) + Saturn (~6 µas).
    # A body is never deflected by its own gravity.
    if grav_deflection and body not in (Body.SUN, Body.MOON):
        xyz = apply_deflection(xyz, _deflectors_for_body(body, jd_tt, reader, context))

    # Step 3: Annual aberration
    if aberration:
        xyz = apply_aberration(xyz, earth_vel)

    # Step 4–6: bias-inclusive precession + optional nutation
    if rot_mat is not None:
        xyz = _apply_rotation_matrix(rot_mat, xyz)
    else:
        xyz = mat_vec_mul(precession_matrix_equatorial(jd_tt), xyz)
        if nutation:
            xyz = mat_vec_mul(nutation_matrix_equatorial(jd_tt), xyz)

    # Step 7: Topocentric correction
    lst_deg = (
        _lst_deg_override
        if _lst_deg_override is not None
        else local_sidereal_time(jd_ut, observer_lon, dpsi_deg, obliquity, jd_tt)
    )
    xyz = topocentric_correction(
        xyz,
        observer_lat,
        observer_lon,
        lst_deg,
        observer_elev_m,
        jd_ut=jd_ut,
        observer_frame="equatorial_of_date",
    )
    
    # Step 7b: Topocentric diurnal aberration (after parallax)
    xyz = apply_diurnal_aberration(
        xyz,
        observer_lat,
        observer_lon,
        lst_deg,
        observer_elev_m,
        jd_ut=jd_ut,
        observer_frame="equatorial_of_date",
    )

    ra_deg, dec_deg, dist = icrf_to_equatorial(xyz)
    az_deg, alt_deg = equatorial_to_horizontal(ra_deg, dec_deg, lst_deg, observer_lat)

    # Step 8: Atmospheric refraction (geometric → apparent altitude)
    if refraction:
        alt_deg = apply_refraction(
            alt_deg,
            pressure_mbar=pressure_mbar,
            temperature_c=temperature_c,
            relative_humidity=relative_humidity,
        )

    return SkyPosition(
        name=body,
        right_ascension=ra_deg,
        declination=dec_deg,
        azimuth=az_deg,
        altitude=alt_deg,
        distance=dist,
    )


def sky_position_at(
    body: str,
    jd_ut: float,
    observer_lat: float,
    observer_lon: float,
    observer_elev_m: float = 0.0,
    reader: KernelReader | None = None,
    aberration: bool = True,
    grav_deflection: bool = True,
    nutation: bool = True,
    refraction: bool = True,
    pressure_mbar: float = 1013.25,
    temperature_c: float = 10.0,
    relative_humidity: float = 0.0,
    delta_t_policy: 'DeltaTPolicy | None' = None,
    _vector_cache: _VectorCache | None = None,
    _context: _ApparentContext | None = None,
) -> SkyPosition:
    """Compute the apparent topocentric position through the canonical pipeline."""
    return _sky_position_at_impl(
        body,
        jd_ut,
        observer_lat,
        observer_lon,
        observer_elev_m=observer_elev_m,
        reader=reader,
        aberration=aberration,
        grav_deflection=grav_deflection,
        nutation=nutation,
        refraction=refraction,
        pressure_mbar=pressure_mbar,
        temperature_c=temperature_c,
        relative_humidity=relative_humidity,
        delta_t_policy=delta_t_policy,
        _vector_cache=_vector_cache,
        _context=_context,
    )


sky_position_at.__doc__ = _sky_position_at_impl.__doc__


# ---------------------------------------------------------------------------
# Public API: all bodies at once
# ---------------------------------------------------------------------------

def all_planets_at(
    jd_ut: float,
    bodies: list[str] | None = None,
    reader: KernelReader | None = None,
    apparent: bool = True,
    aberration: bool = True,
    grav_deflection: bool = True,
    nutation: bool = True,
    center: str = 'geocentric',
    observer_lat: float | None = None,
    observer_lon: float | None = None,
    observer_elev_m: float = 0.0,
    lst_deg: float | None = None,
    delta_t_policy: 'DeltaTPolicy | None' = None,
    *,
    jd_tt: float | None = None,
    frame: str = "ecliptic",
) -> dict[str, PlanetData]:
    """
    Compute geocentric, topocentric, or barycentric ecliptic positions for
    multiple bodies at once.

    Obliquity is computed once and shared across all body computations, making
    this more efficient than calling ``planet_at()`` in a loop when many bodies
    are needed.

    All position-switch kwargs (``apparent``, ``aberration``, ``grav_deflection``,
    ``nutation``, ``center``) are forwarded to each ``planet_at()`` call and
    have the same semantics as documented there. Bulk results use the selected
    ecliptic projection. Use ``planet_at()`` for Cartesian output.

    Args:
        jd_ut: Julian Day Number in Universal Time (UT1).
        bodies: List of ``Body.*`` constants or admitted small-body names.
            Cross-family collisions require ``asteroid:`` or ``comet:``
            qualifiers. Defaults to ``Body.ALL_PLANETS`` when ``None``.
        reader: Active ``KernelReader``. If ``None``, planets.py requires an
            active contextual reader from the facade or a manual
            ``use_reader_override(...)`` scope.
        apparent: If ``True`` (default), apply the full apparent-position pipeline.
        aberration: If ``True`` (default), apply annual aberration. Ignored when
            ``apparent=False``.
        grav_deflection: If ``True`` (default), apply gravitational deflection.
            Ignored when ``apparent=False``.
        nutation: If ``True`` (default), use the true ecliptic frame of date;
            otherwise use the mean ecliptic frame of date.
        center: ``'geocentric'`` (default) or ``'barycentric'``.
        observer_lat: Geographic latitude for topocentric correction.
        observer_lon: Geographic longitude for topocentric correction.
        observer_elev_m: Observer elevation in metres. Defaults to 0.0.
        lst_deg: Local Sidereal Time in degrees for topocentric correction.

        jd_tt: Explicit shared TT epoch for major-body positions.
        frame: ``'ecliptic'`` or ``'miriade_ecliptic'``, as in ``planet_at()``.

    Returns:
        A ``dict`` mapping each body name (``str``) to its ``PlanetData``
        vessel. Keys match the entries in ``bodies``.

    Raises:
        MissingKernelError: If ``reader`` is ``None`` and no active reader
            context exists.
        KeyError: If the active kernel set contains no segment for a requested body.
        AmbiguousSmallBodyNameError: If an unqualified small-body name occurs
            in both the asteroid and comet catalogs.

    Side effects:
        The admitted native bulk route may cache one stateless evaluator on the
        reader's kernel handle. Python fallback workspaces remain call-local.
    """
    if center not in ('geocentric', 'barycentric'):
        raise ValueError(f"center must be 'geocentric' or 'barycentric', got {center!r}")
    _validate_observer_arguments("all_planets_at", observer_lat, observer_lon, lst_deg)
    if bodies is None:
        bodies = Body.ALL_PLANETS
    if frame == "miriade_ecliptic":
        _validate_miriade_projection(
            bodies, apparent=apparent, nutation=nutation, center=center, observer_lat=observer_lat,
        )
    elif frame != "ecliptic":
        raise ValueError(f"all_planets_at frame must be 'ecliptic' or 'miriade_ecliptic', got {frame!r}")
    small_body_resolutions = {
        body: _resolve_small_body_name(body)
        for body in bodies
    }
    if reader is None:
        reader = get_active_reader()
        if reader is None:
            raise MissingKernelError(
                "No planetary kernel is provided and no active reader context was found. "
                "Pass a reader explicitly or use the Moira facade."
            )

    has_small_bodies = any(item is not None for item in small_body_resolutions.values())
    if has_small_bodies and jd_tt is not None:
        raise ValueError("all_planets_at with explicit TT requires major bodies")
    if has_small_bodies and _reader_uses_inpop19a(reader):
        raise ValueError("INPOP19a planetary positions require the Sun, Moon, a planet or Pluto")
    if jd_tt is None:
        jd_tt = _ut1_to_ephemeris_tt(jd_ut, reader, delta_t_policy=delta_t_policy)

    native_results = _native_all_planets_admitted(
        jd_ut,
        list(bodies),
        reader=reader,
        jd_tt=jd_tt,
        apparent=apparent,
        aberration=aberration,
        grav_deflection=grav_deflection,
        nutation=nutation,
        center=center,
        observer_lat=observer_lat,
        observer_lon=observer_lon,
        observer_elev_m=observer_elev_m,
        lst_deg=lst_deg,
        delta_t_policy=delta_t_policy,
    ) if frame == "ecliptic" else None
    if native_results is not None:
        return native_results

    vector_cache: _VectorCache = {}
    context = _build_apparent_context(
        jd_tt,
        reader,
        apparent=apparent,
        nutation=nutation,
        vector_cache=vector_cache,
    )
    rate_contexts = _longitude_rate_contexts(
        jd_tt,
        reader,
        apparent=apparent,
        nutation=nutation,
    )
    workspace = _PlanetReductionWorkspace(
        context=context,
        rate_contexts=rate_contexts,
    )
    results: dict[str, PlanetData] = {}
    for body in bodies:
        if small_body_resolutions[body] is not None:
            small_body_result = planet_at(
                body,
                jd_ut,
                reader=reader,
                apparent=apparent,
                aberration=aberration,
                grav_deflection=grav_deflection,
                nutation=nutation,
                center=center,
                frame='ecliptic',
                observer_lat=observer_lat,
                observer_lon=observer_lon,
                observer_elev_m=observer_elev_m,
                lst_deg=lst_deg,
                delta_t_policy=delta_t_policy,
            )
            assert isinstance(small_body_result, PlanetData)
            results[body] = small_body_result
            continue
        result = _planet_at_impl(
            body,
            jd_ut,
            reader=reader,
            obliquity=None,
            apparent=apparent,
            aberration=aberration,
            grav_deflection=grav_deflection,
            nutation=nutation,
            center=center,
            frame=frame,
            observer_lat=observer_lat,
            observer_lon=observer_lon,
            observer_elev_m=observer_elev_m,
            lst_deg=lst_deg,
            jd_tt=jd_tt,
            delta_t_policy=delta_t_policy,
            _workspace=workspace,
        )
        assert isinstance(result, PlanetData)
        results[body] = result
    return results


# ---------------------------------------------------------------------------
# Public API: heliocentric positions
# ---------------------------------------------------------------------------

def heliocentric_planet_at(
    body: str,
    jd_ut: float,
    reader: KernelReader | None = None,
    _vector_cache: _VectorCache | None = None,
) -> HeliocentricData:
    """
    Compute the heliocentric ecliptic position of a body.

    Returns the position in the true-of-date ecliptic frame (precession and
    nutation applied), consistent with the geocentric frame used by
    ``planet_at()``. Speed is derived analytically from the SPK state vector,
    not from a finite difference.

    Args:
        body: One of the ``Body.*`` string constants. Must not be ``Body.SUN``,
            which has no meaningful heliocentric position.
        jd_ut: Julian Day Number in Universal Time (UT1).
        reader: Active ``KernelReader``. If ``None``, the default contextual or
            legacy reader returned by ``get_reader()`` is used.

    Returns:
        A ``HeliocentricData`` vessel containing heliocentric ecliptic
        longitude, latitude, distance, daily speed, retrograde flag, and
        derived sign data.

    Raises:
        ValueError: If ``body`` is ``Body.SUN`` or ``Body.MOON`` (neither has
            a meaningful heliocentric ecliptic position in this frame).
        MissingKernelError: If no reader is available through the active
            context or legacy fallback.
        KeyError: If the active kernel set contains no segment for the requested body.

    Side effects:
        None beyond reader acquisition through ``get_reader()`` when needed.
    """
    if body in (Body.SUN, Body.MOON):
        raise ValueError(
            f"heliocentric_planet_at: {body!r} does not have a meaningful "
            "heliocentric ecliptic position in this frame."
        )
    if reader is None:
        reader = get_reader()

    jd_tt = _ut1_to_ephemeris_tt(jd_ut, reader)

    # Fetch heliocentric position AND velocity from kernel state vectors —
    # no finite difference needed.
    body_bary_pos, body_bary_vel = _body_barycentric_state(body, jd_tt, reader, _vector_cache)
    sun_bary_pos, sun_bary_vel = _body_barycentric_state(Body.SUN, jd_tt, reader, _vector_cache)
    xyz_h = vec_sub(body_bary_pos, sun_bary_pos)
    vel_h = vec_sub(body_bary_vel, sun_bary_vel)

    # Full true-ecliptic-of-date state transformation, including dR/dt.
    xyz_ecl, vel_ecl = _true_of_date_ecliptic_state(xyz_h, vel_h, jd_tt)
    lon, lat, dist = icrf_to_ecliptic(xyz_ecl, 0.0)
    speed = _longitude_rate(xyz_ecl, vel_ecl, 0.0)

    return HeliocentricData(
        name=body,
        longitude=lon,
        latitude=lat,
        distance=dist,
        speed=speed,
        retrograde=(speed < 0.0),
    )


def all_heliocentric_at(
    jd_ut: float,
    bodies: list[str] | None = None,
    reader: KernelReader | None = None,
) -> dict[str, HeliocentricData]:
    """
    Compute heliocentric positions for multiple bodies at once.

    Excludes ``Body.SUN`` and ``Body.MOON`` from the default body list, as
    neither has a meaningful heliocentric position in this frame.

    Args:
        jd_ut: Julian Day Number in Universal Time (UT1).
        bodies: List of ``Body.*`` string constants to compute. Defaults to
            all planets in ``Body.ALL_PLANETS`` except ``Body.SUN`` and
            ``Body.MOON``.
        reader: Active ``KernelReader``. If ``None``, the default contextual or
            legacy reader returned by ``get_reader()`` is used.

    Returns:
        A ``dict`` mapping each body name (``str``) to its
        ``HeliocentricData`` vessel.

    Raises:
        MissingKernelError: If no reader is available through the active
            context or legacy fallback.
        KeyError: If the active kernel set contains no segment for a requested body.

    Side effects:
        None beyond reader acquisition through ``get_reader()`` when needed.
    """
    if bodies is None:
        bodies = [b for b in Body.ALL_PLANETS if b != Body.SUN and b != Body.MOON]
    if reader is None:
        reader = get_reader()

    vector_cache: _VectorCache = {}
    results: dict[str, HeliocentricData] = {}
    for body in bodies:
        results[body] = heliocentric_planet_at(
            body,
            jd_ut,
            reader=reader,
            _vector_cache=vector_cache,
        )
    return results


# ---------------------------------------------------------------------------
# Sun longitude (used by houses and nodes modules)
# ---------------------------------------------------------------------------

def sun_longitude(jd_ut: float, reader: KernelReader | None = None) -> float:
    """Return geocentric ecliptic longitude of the Sun (degrees, tropical)."""
    return planet_at(Body.SUN, jd_ut, reader=reader).longitude


# ---------------------------------------------------------------------------
# Utility: approximate year from JD (avoids importing julian for a circular dep)
# ---------------------------------------------------------------------------

def _body_barycentric(
    body: str,
    jd_tt: float,
    reader: KernelReader,
    _vector_cache: _VectorCache | None = None,
) -> Vec3:
    """Return SSB position of any supported body (km, ICRF)."""
    if body == Body.SUN:
        cache_key = ("body_bary_pos", Body.SUN, jd_tt)
        if _vector_cache is not None and cache_key in _vector_cache:
            return _vector_cache[cache_key]  # type: ignore[return-value]
        result = reader.position(0, 10, jd_tt)
        if _vector_cache is not None:
            _vector_cache[cache_key] = result
        return result
    if body == Body.EARTH:
        return _earth_barycentric(jd_tt, reader, _vector_cache)
    return _barycentric(body, jd_tt, reader, _vector_cache)


def _body_barycentric_state(
    body: str,
    jd_tt: float,
    reader: KernelReader,
    _vector_cache: _VectorCache | None = None,
) -> tuple[Vec3, Vec3]:
    """Return SSB position and velocity of any supported body (km, km/day, ICRF)."""
    if body == Body.SUN:
        cache_key = ("body_bary_state", Body.SUN, jd_tt)
        if _vector_cache is not None and cache_key in _vector_cache:
            return _vector_cache[cache_key]  # type: ignore[return-value]
        result = reader.position_and_velocity(0, 10, jd_tt)
        if _vector_cache is not None:
            _vector_cache[cache_key] = result
        return result
    if body == Body.EARTH:
        return _earth_barycentric_state(jd_tt, reader, _vector_cache)
    return _barycentric_state(body, jd_tt, reader, _vector_cache)


def _bisect(func, t0: float, t1: float, iterations: int = 52) -> float:
    """Bisect a bracketed root of func over [t0, t1].  f(t0) and f(t1) must differ in sign."""
    f0 = func(t0)
    for _ in range(iterations):
        tm = (t0 + t1) / 2.0
        fm = func(tm)
        if f0 * fm <= 0.0:
            t1 = tm
        else:
            t0 = tm
            f0 = fm
    return (t0 + t1) / 2.0


# ---------------------------------------------------------------------------
# Phase 2: planet_relative_to
# ---------------------------------------------------------------------------

def planet_relative_to(
    body: str,
    center_body: str,
    jd_ut: float,
    reader: KernelReader | None = None,
    _vector_cache: _VectorCache | None = None,
) -> PlanetData:
    """
    Compute the position of ``body`` as seen from ``center_body``.

    Methodology (independently derived):
        The relative ICRF position vector is the difference of the two bodies'
        DE441 SPK barycentric position vectors:

            r_rel = r_body(SSB) − r_center(SSB)

        This is the standard reduction described in Seidelmann (ed.),
        *Explanatory Supplement to the Astronomical Almanac* (1992), §3.26.
        The ICRF vector is then transformed to the true-of-date ecliptic frame
        via the IAU 2000A/2006 precession–nutation matrix stack
        (implemented in ``icrf_to_true_ecliptic``).  Longitude rate (speed)
        is estimated with a centred ±0.5-day finite difference
        (Meeus, *Astronomical Algorithms* 2nd ed., §33).

    Use this when you need the ecliptic position of a body relative to a
    centre other than Earth
    (e.g. Mars as seen from Jupiter, or any body as seen heliocentrically by
    passing ``Body.SUN`` as ``center_body``).

    For heliocentric positions of a single body, prefer
    :func:`heliocentric_planet_at`, which produces a :class:`HeliocentricData`
    vessel.  This function returns a :class:`PlanetData` vessel with the same
    fields as :func:`planet_at` but measured from ``center_body``.

    The position is geometric (no light-time or aberration corrections).  The
    ecliptic frame is the true-of-date frame (precession and nutation applied).

    Args:
        body: The body whose position is requested.  Any ``Body.*`` constant
            except ``Body.SUN`` when ``center_body`` is also ``Body.SUN``.
        center_body: The centre of the reference frame.  Any ``Body.*``
            constant, including ``Body.SUN`` for heliocentric positions.
        jd_ut: Julian Day in Universal Time (UT1).
        reader: Active ``KernelReader``. If ``None``, the default contextual or
            legacy reader returned by ``get_reader()`` is used.

    Returns:
        A :class:`PlanetData` vessel.  ``distance`` is the separation between
        ``body`` and ``center_body`` in km.  ``speed`` is the instantaneous
        rate of change of relative longitude (degrees/day), computed via a
        ±0.5-day finite difference.

    Raises:
        ValueError: If ``body == center_body``.
        MissingKernelError: If no reader is available through the active
            context or legacy fallback.
    """
    if body == center_body:
        raise ValueError(
            f"planet_relative_to: body and center_body must be different ({body!r})"
        )
    if reader is None:
        reader = get_reader()

    jd_tt = _ut1_to_ephemeris_tt(jd_ut, reader)

    def _rel_vec(jd_tt_: float) -> Vec3:
        b_bary = _body_barycentric(body, jd_tt_, reader, _vector_cache)
        c_bary = _body_barycentric(center_body, jd_tt_, reader, _vector_cache)
        return vec_sub(b_bary, c_bary)

    xyz = _rel_vec(jd_tt)
    lon, lat, dist = icrf_to_true_ecliptic(jd_tt, xyz)

    jd_tt_p = _ut1_to_ephemeris_tt(jd_ut + 0.5, reader)
    jd_tt_m = _ut1_to_ephemeris_tt(jd_ut - 0.5, reader)
    lon_p, _, _ = icrf_to_true_ecliptic(jd_tt_p, _rel_vec(jd_tt_p))
    lon_m, _, _ = icrf_to_true_ecliptic(jd_tt_m, _rel_vec(jd_tt_m))
    raw_speed = (lon_p - lon_m) % 360.0
    if raw_speed > 180.0:
        raw_speed -= 360.0

    return PlanetData(
        name=body,
        longitude=lon,
        latitude=lat,
        distance=dist,
        speed=raw_speed,
        retrograde=(raw_speed < 0.0),
    )


def planet_relative_to_with_truth(
    body: str,
    center_body: str,
    jd_ut: float,
    reader: KernelReader | None = None,
    _vector_cache: _VectorCache | None = None,
) -> PlanetRelativeWithTruth:
    """Return a relative position with its center and full reduction identity."""

    resolved_reader = get_reader() if reader is None else reader
    result = planet_relative_to(
        body,
        center_body,
        jd_ut,
        reader=resolved_reader,
        _vector_cache=_vector_cache,
    )
    bound = _bind_ephemeris_time(jd_ut, resolved_reader)
    identity = bound.identity
    return PlanetRelativeWithTruth(
        result=result,
        truth=PlanetRelativeReductionTruth(
            body=body,
            center_body=center_body,
            jd_ut1=bound.jd_ut1,
            jd_tt=bound.epoch_tt,
            jd_tdb=bound.epoch_tdb,
            delta_t_seconds=bound.delta_t_seconds,
            delta_t_source_product=bound.raw_delta_t.source_product,
            delta_t_retarget_mode=bound.raw_delta_t.retarget_mode,
            delta_t_correction_seconds=bound.delta_t_correction_seconds,
            tdb_minus_tt_seconds=bound.tdb_minus_tt_seconds,
            kernel_identity=identity.summary_label,
            planetary_ephemeris=identity.planetary_ephemeris,
            lunar_ephemeris=identity.lunar_ephemeris,
            speed_sample_half_span_days=0.5,
        ),
    )


# ---------------------------------------------------------------------------
# Phase 2: next_heliocentric_transit
# ---------------------------------------------------------------------------

class HeliocentricTransitNotFoundError(ValueError):
    """The bounded heliocentric longitude scan reached its limit without a crossing."""


def next_heliocentric_transit(
    body: str,
    target_lon: float,
    jd_start: float,
    reader: KernelReader | None = None,
    max_days: float = 400.0,
) -> float:
    """
    Find the next time ``body``'s heliocentric ecliptic longitude equals
    ``target_lon``.

    Methodology (independently derived):
        The heliocentric longitude at each epoch is computed from the body–Sun
        ICRF barycentric position difference rotated via ``icrf_to_true_ecliptic``
        (IAU 2000A/2006 precession–nutation).  The search strategy follows the
        longitude-crossing scan approach described in Meeus,
        *Astronomical Algorithms* 2nd ed., §33:

            1. Estimate the orbital angular speed from consecutive epochs to
               select an adaptive step advancing ~1.5° per iteration.
            2. Scan forward detecting sign changes in the phase function:
               ``φ(t) = (lon(t) − target + 180) mod 360 − 180``.
            3. Refine the crossing with 52-iteration deterministic bisection.

        The signed-angle formulation handles the 0°/360° wraparound without
        special cases.

    This is a heliocentric longitude crossing search over UT input epochs.

    The search scans forward from ``jd_start`` in steps proportional to the
    body's current orbital speed, then refines the crossing with 52-iteration
    bisection.  ``max_days`` limits the scan to avoid infinite loops for very
    slow bodies; increase it for Uranus/Neptune/Pluto.

    Args:
        body: A ``Body.*`` constant (not ``Body.SUN`` or ``Body.MOON``).
        target_lon: Heliocentric ecliptic longitude to find (degrees; need
            not be in [0, 360)).
        jd_start: Julian Day (UT1) to begin searching from.
        reader: Active ``KernelReader``. If ``None``, the default contextual or
            legacy reader returned by ``get_reader()`` is used.
        max_days: Maximum days to search forward.  Default 400 covers all
            inner planets and Mars comfortably; set higher for outer planets
            (e.g. 20000 for Neptune).

    Returns:
        Julian Day (UT1) of the next crossing.

    Raises:
        ValueError: If ``body`` is ``Body.SUN``.
        ValueError: If no crossing is found within ``max_days``.
        MissingKernelError: If no reader is available through the active
            context or legacy fallback.
    """
    if not math.isfinite(max_days) or max_days <= 0.0:
        raise ValueError("max_days must be finite and positive")
    if body == Body.SUN:
        raise ValueError("next_heliocentric_transit: Body.SUN has no heliocentric longitude.")
    if reader is None:
        reader = get_reader()

    target = target_lon % 360.0

    def _helio_lon(jd_ut: float) -> float:
        jd_tt = _ut1_to_ephemeris_tt(jd_ut, reader)
        body_bary = _barycentric(body, jd_tt, reader)
        sun_bary  = reader.position(0, 10, jd_tt)
        rel = vec_sub(body_bary, sun_bary)
        lon, _, _ = icrf_to_true_ecliptic(jd_tt, rel)
        return lon

    def _phase(jd_ut: float) -> float:
        """Signed angle in (-180, 180]: negative = approaching, positive = past."""
        lon = _helio_lon(jd_ut)
        d = (lon - target + 180.0) % 360.0 - 180.0
        return d

    # Estimate orbital speed to choose a safe step
    lon0 = _helio_lon(jd_start)
    sample_days = min(1.0, max_days)
    lon1 = _helio_lon(jd_start + sample_days)
    speed_deg_per_day = ((lon1 - lon0 + 360.0) % 360.0) / sample_days
    if speed_deg_per_day < 1e-6:
        speed_deg_per_day = 1e-6
    step = max(0.25, 1.5 / speed_deg_per_day)  # cover 1.5° per step

    f_prev = _phase(jd_start)
    t = jd_start

    while t < jd_start + max_days:
        t_next = min(t + step, jd_start + max_days)
        f_next = _phase(t_next)
        if f_prev < 0.0 and f_next >= 0.0:
            return _bisect(_phase, t, t_next)
        f_prev = f_next
        t = t_next

    raise HeliocentricTransitNotFoundError(
        f"next_heliocentric_transit: {body!r} did not reach {target_lon:.2f}° "
        f"within {max_days} days of JD {jd_start:.1f}."
    )


def _approx_year(jd: float) -> tuple[int, int, int, float]:
    """Fast approximate calendar date from JD — used only for ΔT lookup.

    .. deprecated::
        Import ``approx_year`` (the public alias) instead of this
        underscore-prefixed name.  The two are identical; ``_approx_year``
        is retained for internal call sites and will not be removed.
    """
    jd = jd + 0.5
    z = int(jd)
    f = jd - z
    if z < 2299161:
        a = z
    else:
        alpha = int((z - 1867216.25) / 36524.25)
        a = z + 1 + alpha - alpha // 4
    b = a + 1524
    c = int((b - 122.1) / 365.25)
    d = int(365.25 * c)
    e = int((b - d) / 30.6001)
    day   = b - d - int(30.6001 * e)
    month = e - 1 if e < 14 else e - 13
    year  = c - 4716 if month > 2 else c - 4715
    return year, month, day, f * 24.0


#: Public alias for :func:`_approx_year`.  External modules should import
#: this name rather than the underscore-prefixed internal name.
approx_year = _approx_year

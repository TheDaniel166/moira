"""
Moira — nodes.py
The Oracle of Lunar Nodes: governs computation of the Moon's true and mean
ascending node, and Black Moon Lilith (mean and true apogee).

Boundary: owns the full pipeline from Julian Day to NodeData result vessels
for the lunar nodes and Lilith points. Delegates kernel I/O to spk_reader,
coordinate transforms to coordinates, and time conversion to julian. Does
not own house calculations, aspect detection, or any display formatting.

Public surface:
    NodeData, TrueLilithReductionTruth, TrueLilithWithTruth,
    mean_node(), true_node(), mean_lilith(), true_lilith(),
    true_lilith_with_truth(),
    next_moon_node_crossing()

Import-time side effects: None

External dependency assumptions:
    - DE441 kernel must exist at kernels/de441.bsp (accessed lazily on first call).
    - true_node() and true_lilith() rely on spk_reader kernel access; for the
      standard supported planetary path this may be satisfied without jplephem.
"""

from __future__ import annotations

import math

__all__ = [
    "NodeData",
    "mean_node",
    "true_node",
    "mean_lilith",
    "true_lilith",
    "TrueLilithReductionTruth",
    "TrueLilithWithTruth",
    "true_lilith_with_truth",
    "next_moon_node_crossing",
    "NodesAndApsides",
    "nodes_and_apsides_at",
]
from dataclasses import dataclass, field

from .constants import DEG2RAD, RAD2DEG, sign_of
from .julian import _require_representable_time_jd, centuries_from_j2000, ut_to_tt
from ._ephemeris_time import _bind_ephemeris_time, _ut1_to_ephemeris_tt
from .coordinates import vec_sub, normalize_degrees, mat_vec_mul, precession_matrix_equatorial, nutation_matrix_equatorial
from .nutation_2000a import _fundamental_args
from .obliquity import mean_obliquity, nutation as _nutation
from .spk_reader import (
    _INPOP19A_MOON_ROUTE, _reader_uses_inpop19a,
    get_active_reader, KernelReader, MissingKernelError,
)

# Same half-span as moira.planets._LONGITUDE_RATE_STEP_DAYS. Do not import planets.
_LONGITUDE_RATE_STEP_DAYS = 2.0e-3
_EARTH_MOON_GM_KM3_S2 = 403503.236
# BODY3_GM from the official INPOP19a SPICE archive's text PCK (km³/s²).
# https://ftp.imcce.fr/pub/ephem/planets/inpop19a/
_INPOP19A_EARTH_MOON_GM_KM3_S2 = 403503.2356736422


def _earth_moon_gm(reader: KernelReader) -> tuple[float, str]:
    """Return the serving integration's Earth-Moon system GM and provenance."""
    if _reader_uses_inpop19a(reader):
        return _INPOP19A_EARTH_MOON_GM_KM3_S2, "INPOP19a_BODY3_GM"
    return _EARTH_MOON_GM_KM3_S2, "DE441_Earth_plus_Moon_GM_constants"


def _geocentric_moon_state(reader: KernelReader, jd_tt: float):
    """Resolve the Moon's geocentric state on the serving kernel's route."""
    if _reader_uses_inpop19a(reader):
        return reader.position_and_velocity(*_INPOP19A_MOON_ROUTE[0], jd_tt)
    moon_pos, moon_vel = reader.position_and_velocity(3, 301, jd_tt)
    earth_pos, earth_vel = reader.position_and_velocity(3, 399, jd_tt)
    return vec_sub(moon_pos, earth_pos), vec_sub(moon_vel, earth_vel)


def _circular_longitude_rate(before: float, after: float, span_days: float) -> float:
    return ((after - before + 180.0) % 360.0 - 180.0) / span_days


def _require_reader(reader: KernelReader | None) -> KernelReader:
    if reader is None:
        reader = get_active_reader()
    if reader is None:
        raise MissingKernelError(
            "No planetary kernel is provided and no active reader context was found. "
            "Pass a reader explicitly or use the Moira facade."
        )
    return reader


@dataclass(slots=True, frozen=True)
class NodeData:
    """
    RITE: The Node Data Vessel — immutable result container for a lunar node or Lilith point.

    THEOREM: Serves as the terminal result vessel carrying the tropical longitude, zodiac
    sign decomposition, and daily motion speed for a single lunar node or Lilith computation.

    RITE OF PURPOSE:
        NodeData is the canonical output type for every function in this module. It
        decouples the computation pipeline from any downstream consumer by providing a
        stable, self-describing result vessel. Without it, callers would receive raw
        floats with no sign context and no speed information.

    LAW OF OPERATION:
        Responsibilities:
            - Store the computed tropical longitude of a node or Lilith point.
            - Derive and expose the zodiac sign, sign symbol, and within-sign degree
              via __post_init__ on construction.
            - Carry the daily motion speed (degrees/day) of the point.
        Non-responsibilities:
            - Does not perform any astronomical computation.
            - Does not validate that longitude is within [0, 360).
            - Does not own or cache any kernel state.
        Dependencies:
            - sign_of() from moira.constants must be importable at construction time.
        Structural invariants:
            - sign, sign_symbol, and sign_degree are always set after __post_init__.
            - longitude is stored as provided; callers are responsible for normalisation.
        Behavioral invariants:
            - __repr__ always returns a human-readable DMS string with sign symbol.
        Failure behavior:
            - If sign_of() raises, __post_init__ propagates the exception; no partial
              state is left on the object.

    Canon: None (No applicable canon)

    [MACHINE_CONTRACT v1]
    {
      "scope": "class",
      "id": "moira.nodes.NodeData",
      "risk": "high",
      "api": {
        "frozen": ["name", "longitude", "sign", "sign_symbol", "sign_degree", "speed"],
        "internal": ["__post_init__", "__repr__"]
      },
      "state": {"mutable": false, "owners": ["NodeData"]},
      "effects": {"signals_emitted": [], "io": []},
      "concurrency": {"thread": "pure_computation", "cross_thread_calls": "safe_read_only"},
      "failures": {"policy": "raise"},
      "succession": {"stance": "terminal"},
      "agent": {"autofix": "allowed", "requires_human_for": ["api_change"]}
    }
    [/MACHINE_CONTRACT]
    """
    name:        str
    longitude:   float
    sign:        str  = field(init=False)
    sign_symbol: str  = field(init=False)
    sign_degree: float= field(init=False)
    speed:       float = 0.0

    def __post_init__(self) -> None:
        sign, sign_symbol, sign_degree = sign_of(self.longitude)
        object.__setattr__(self, "sign", sign)
        object.__setattr__(self, "sign_symbol", sign_symbol)
        object.__setattr__(self, "sign_degree", sign_degree)

    def __repr__(self) -> str:
        d = int(self.sign_degree)
        m = int((self.sign_degree - d) * 60)
        return f"{self.name}: {d}°{m:02d}′ {self.sign} {self.sign_symbol}  ({self.longitude:.4f}°)"


@dataclass(slots=True, frozen=True)
class TrueLilithReductionTruth:
    """Complete numerical and source identity for one osculating-apogee result."""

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
    lunar_tidal_acceleration_arcsec_per_cy2: float | None
    gravitational_parameter_km3_s2: float
    speed_sample_half_span_days: float
    gravitational_parameter_source: str = "DE441_Earth_plus_Moon_GM_constants"
    center: str = "Earth_geocenter"
    frame: str = "true_ecliptic_and_equinox_of_date"
    method: str = "osculating_lunar_apogee_from_eccentricity_vector"
    speed_method: str = "centered_circular_finite_difference_in_TT"
    corrections_applied: tuple[str, ...] = (
        "IAU_2006_precession",
        "IAU_2000A_nutation",
    )


@dataclass(slots=True, frozen=True)
class TrueLilithWithTruth:
    """Backward-compatible NodeData paired with its inspectable reduction truth."""

    result: NodeData
    truth: TrueLilithReductionTruth


# ---------------------------------------------------------------------------
# Mean Node — IERS 2003 lunar fundamental argument
# ---------------------------------------------------------------------------

def mean_node(
    jd_ut: float, *, nutation: bool = True, jd_tt: float | None = None,
) -> NodeData:
    """
    Compute the mean ascending node of the Moon from the IERS 2003
    fundamental argument Ω.

    ``mean`` describes the averaged lunar orbital solution, independently of
    the output frame. By default, nutation in longitude is applied so the
    result is expressed in the true ecliptic and equinox of date, matching
    Moira's default planetary and chart longitudes. Set ``nutation=False`` to
    obtain the raw IERS mean-ecliptic and mean-equinox-of-date longitude.

    The IERS expression is already the governing lunar-node argument in
    Moira's IAU 2000A nutation implementation. TT is used in place of TDB as
    permitted by IERS Conventions (2003), section 5.7.2.

    Args:
        jd_ut: Julian Day in Universal Time (UT1).
        nutation: If ``True`` (default), add IAU 2000A nutation in longitude
            to express the mean orbital node in the true equinox of date.
            If ``False``, return the raw mean-equinox-of-date argument.
        jd_tt: Optional TT Julian day for the same instant. When supplied, it
            governs the orbital argument and the nutation correction.
            Otherwise TT is derived from UT1 by the default time model.

    Returns:
        NodeData vessel with name="Mean Node", tropical longitude in degrees
        [0, 360), and the mean IERS polynomial rate in degrees/day
        (retrograde). The speed excludes the short-period derivative of
        nutation even when ``nutation=True``.

    Raises:
        ValueError: An epoch is outside the representable time domain.

    Side effects:
        None.
    """
    if jd_tt is None:
        jd_tt = ut_to_tt(jd_ut)
    else:
        _require_representable_time_jd("jd_ut", jd_ut)
        _require_representable_time_jd("jd_tt", jd_tt)
    T = centuries_from_j2000(jd_tt)

    # IERS Conventions (2003), Eq. 5.43 / SOFA-ERFA faom03. Reuse Moira's
    # admitted IAU 2000A fundamental-argument implementation rather than
    # maintaining a second polynomial with independent coefficients.
    lon = normalize_degrees(_fundamental_args(T)[4] * RAD2DEG)
    if nutation:
        dpsi_deg, _ = _nutation(jd_tt)
        lon = normalize_degrees(lon + dpsi_deg)

    # Derivative of the IERS Ω polynomial. This is the mean orbital rate; the
    # short-period derivative of Δψ is intentionally not folded into NodeData.
    omega_rate_arcsec_per_century = (
        -6962890.5431
        + 2.0 * 7.4722 * T
        + 3.0 * 0.007702 * T**2
        - 4.0 * 0.00005939 * T**3
    )
    speed = omega_rate_arcsec_per_century / (3600.0 * 36525.0)

    return NodeData(name="Mean Node", longitude=lon, speed=speed)


# ---------------------------------------------------------------------------
# True Node — computed geometrically from the serving lunar ephemeris
# ---------------------------------------------------------------------------

def true_node(
    jd_ut: float,
    reader: KernelReader | None = None,
    jd_tt: float | None = None,
) -> NodeData:
    """
    Governs computation of the true (geometric) ascending node of the Moon's
    orbit using the serving planetary kernel's geocentric lunar state.

    Method: derives the Moon's geocentric osculating orbital-plane normal
    ``h = r × v`` from that state at the requested instant. The normal is
    rotated through ICRF frame bias, precession, and nutation into the true
    equator-of-date frame. It is then intersected with the ecliptic plane
    defined in that same frame to obtain the ascending-node direction and its
    tropical longitude.

    Args:
        jd_ut: Julian Day in Universal Time (UT1).
        reader: Optional pre-opened SpkReader. If None, the module-level
            singleton from get_reader() is used (lazy kernel open on first
            call).
        jd_tt: Optional pre-computed Julian Day in Terrestrial Time. If None,
            it is derived from jd_ut internally.

    Returns:
        NodeData vessel with name="True Node", tropical longitude in degrees
        [0, 360), and speed equal to the circular finite-difference of that
        true-of-date longitude over a 0.002-day TT span. The rate is the
        geometry of the osculating node and can be large or retrograde.

    Raises:
        FileNotFoundError: if the DE441 kernel cannot be found and reader is
            None (raised inside get_reader()).
        ValueError: propagated from SpkReader if the requested body or epoch
            is outside the kernel's coverage.

    Side effects:
        None. The SpkReader kernel file is opened lazily on first call if
        reader is None, but that side effect belongs to get_reader().
    """
    reader = _require_reader(reader)
    if jd_tt is None:
        jd_tt = _ut1_to_ephemeris_tt(jd_ut, reader)
    lon = _true_node_longitude(reader, jd_tt)
    step = _LONGITUDE_RATE_STEP_DAYS
    speed = _circular_longitude_rate(
        _true_node_longitude(reader, jd_tt - step),
        _true_node_longitude(reader, jd_tt + step),
        2.0 * step,
    )
    return NodeData(name="True Node", longitude=lon, speed=speed)


def _true_node_longitude(reader: KernelReader, jd_tt: float) -> float:
    dpsi_deg, deps_deg = _nutation(jd_tt)
    obliquity = mean_obliquity(jd_tt) + deps_deg
    eps = obliquity * DEG2RAD

    r, v = _geocentric_moon_state(reader, jd_tt)

    # Osculating orbital-plane normal h = r × v, initially in ICRF.
    n_icrf = (
        r[1] * v[2] - r[2] * v[1],
        r[2] * v[0] - r[0] * v[2],
        r[0] * v[1] - r[1] * v[0],
    )

    # Bring the plane normal into the same true-equator-of-date frame in which
    # the ecliptic pole below is defined. Intersecting planes expressed in
    # different frames displaced the node increasingly far from J2000.
    P = precession_matrix_equatorial(jd_tt)
    N = nutation_matrix_equatorial(jd_tt)
    n_true = mat_vec_mul(N, mat_vec_mul(P, n_icrf))

    # True ecliptic pole in the true-equator-of-date frame.
    ecliptic_pole = (0.0, -math.sin(eps), math.cos(eps))

    # Ascending node = ecliptic_pole × orbital_normal.
    i_true = (
        ecliptic_pole[1] * n_true[2] - ecliptic_pole[2] * n_true[1],
        ecliptic_pole[2] * n_true[0] - ecliptic_pole[0] * n_true[2],
        ecliptic_pole[0] * n_true[1] - ecliptic_pole[1] * n_true[0],
    )

    # Extract ecliptic longitude from true-equator-of-date vector
    eps = (mean_obliquity(jd_tt) + deps_deg) * DEG2RAD
    iye_true = i_true[1] * math.cos(eps) + i_true[2] * math.sin(eps)
    ixe_true = i_true[0]
    return math.atan2(iye_true, ixe_true) * RAD2DEG % 360.0


# ---------------------------------------------------------------------------
# Mean Black Moon Lilith (Mean Apogee)
# ---------------------------------------------------------------------------

def mean_lilith(jd_ut: float, *, nutation: bool = True) -> NodeData:
    """
    Compute the ecliptic longitude of the secular mean lunar apogee.

    The IERS Conventions (2003), §5.8.2 Eq. (40), give the arguments for
    the node-relative orbital angle ``F − l + 180°``. Project that direction
    using the mean inclination of date from Simon et al. (1994), §3.4(b.3),
    p. 670, and add the ecliptic longitude of the ascending node. Use TT
    Julian centuries for the mean elements.

    ``mean`` describes the averaged apogee solution, independently of
    the output frame. By default, nutation in longitude is applied so
    the result is expressed in the true ecliptic and equinox of date,
    matching Moira's default planetary and chart longitudes. Set
    ``nutation=False`` to obtain the projected mean-equinox-of-date longitude.

    Args:
        jd_ut: Julian Day in Universal Time (UT1).
        nutation: If ``True`` (default), add IAU 2000A nutation in
            longitude to express the mean apogee in the true equinox
            of date. If ``False``, return the projected mean-equinox-of-date
            longitude.

    Returns:
        NodeData vessel with name="Lilith", tropical longitude in
        degrees [0, 360), and the derivative of the projected mean longitude
        in degrees per TT day. The speed excludes the short-period
        derivative of nutation even when ``nutation=True``.

    Raises:
        No exceptions under normal operation; propagates any exception
        raised by ut_to_tt() or centuries_from_j2000() on invalid
        input.

    Side effects:
        None.
    """
    jd_tt = ut_to_tt(jd_ut)
    T = centuries_from_j2000(jd_tt)

    lunar_anomaly, _, lunar_argument_of_latitude, _, ascending_node = _fundamental_args(T)[:5]
    # Simon et al. (1994), §3.4(b.3), mean ecliptic and equinox of date.
    inclination_rate_arcsec_per_century = -0.00008
    inclination = (5.15668983 + inclination_rate_arcsec_per_century * T / 3600.0) * DEG2RAD
    sin_i, cos_i = math.sin(inclination), math.cos(inclination)
    u = lunar_argument_of_latitude - lunar_anomaly + math.pi
    sin_u, cos_u = math.sin(u), math.cos(u)
    x, y = cos_u, cos_i * sin_u  # Ecliptic components in the node-aligned basis.
    lon = (ascending_node + math.atan2(y, x)) * RAD2DEG
    if nutation:
        dpsi_deg, _ = _nutation(jd_tt)
        lon += dpsi_deg

    l_rate_arcsec_per_century = (
        1717915923.2178
        + 2.0 * 31.8792 * T
        + 3.0 * 0.051635 * T**2
        + 4.0 * (-0.00024470) * T**3
    )
    f_rate_arcsec_per_century = (
        1739527262.8478
        + 2.0 * (-12.7512) * T
        + 3.0 * (-0.001037) * T**2
        + 4.0 * 0.00000417 * T**3
    )
    omega_rate_arcsec_per_century = (
        -6962890.5431
        + 2.0 * 7.4722 * T
        + 3.0 * 0.007702 * T**2
        - 4.0 * 0.00005939 * T**3
    )
    u_rate_arcsec_per_century = f_rate_arcsec_per_century - l_rate_arcsec_per_century
    # Differentiate atan2(y, x), including the secular change in inclination.
    projected_rate_arcsec_per_century = (
        cos_i * u_rate_arcsec_per_century - sin_i * sin_u * cos_u * inclination_rate_arcsec_per_century
    ) / (x * x + y * y)
    speed = (omega_rate_arcsec_per_century + projected_rate_arcsec_per_century) / (3600.0 * 36525.0)

    return NodeData(name="Lilith", longitude=normalize_degrees(lon), speed=speed)


# ---------------------------------------------------------------------------
# True Osculating Lilith (True Apogee)
# ---------------------------------------------------------------------------

def true_lilith(
    jd_ut: float,
    reader: KernelReader | None = None,
) -> NodeData:
    """
    Governs computation of True (osculating) Black Moon Lilith — the Moon's
    actual instantaneous apogee — via the eccentricity vector of the
    geocentric orbit derived from the selected planetary ephemeris.

    Method: retrieves the Moon's geocentric position and velocity from the
    kernel, computes the specific angular momentum vector h = r × v,
    then derives the eccentricity vector e = (v × h)/μ − r̂. The apogee
    direction is exactly opposite to e. The apogee vector is rotated through
    precession and nutation matrices to yield a tropical ecliptic longitude.
    μ = GM_Earth + GM_Moon from the selected model's admitted constants.

    Args:
        jd_ut: Julian Day in Universal Time (UT1).
        reader: Optional pre-opened SpkReader. If None, the module-level
            singleton from get_reader() is used (lazy kernel open on first
            call).

    Returns:
        NodeData vessel with name="True Lilith", tropical longitude in
        degrees [0, 360), and speed equal to the circular finite-difference
        of that true-of-date longitude at a ±0.002-day TT half-span. The rate
        is the geometry of the osculating apogee and can be large or
        retrograde.

    Raises:
        FileNotFoundError: if the DE441 kernel cannot be found and reader is
            None (raised inside get_reader()).
        ValueError: propagated from SpkReader if the requested body or epoch
            is outside the kernel's coverage.

    Side effects:
        None. The SpkReader kernel file is opened lazily on first call if
        reader is None, but that side effect belongs to get_reader().
    """
    return true_lilith_with_truth(jd_ut, reader=reader).result


def true_lilith_with_truth(
    jd_ut: float,
    reader: KernelReader | None = None,
) -> TrueLilithWithTruth:
    """Return True Lilith with kernel, clock, frame, method, and rate truth."""

    resolved_reader = _require_reader(reader)
    bound = _bind_ephemeris_time(jd_ut, resolved_reader)
    lon = _true_lilith_longitude(resolved_reader, bound.epoch_tt)
    step = _LONGITUDE_RATE_STEP_DAYS
    speed = _circular_longitude_rate(
        _true_lilith_longitude(resolved_reader, bound.epoch_tt - step),
        _true_lilith_longitude(resolved_reader, bound.epoch_tt + step),
        2.0 * step,
    )
    result = NodeData(name="True Lilith", longitude=lon, speed=speed)
    identity = bound.identity
    gm, gm_source = _earth_moon_gm(resolved_reader)
    return TrueLilithWithTruth(
        result=result,
        truth=TrueLilithReductionTruth(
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
            lunar_tidal_acceleration_arcsec_per_cy2=(
                identity.lunar_tidal_acceleration_arcsec_per_cy2
            ),
            gravitational_parameter_km3_s2=gm,
            gravitational_parameter_source=gm_source,
            speed_sample_half_span_days=step,
        ),
    )


def _true_lilith_longitude(reader: KernelReader, jd_tt: float) -> float:
    # Nutation and Obliquity for tropical conversion
    dpsi_deg, deps_deg = _nutation(jd_tt)
    obliquity = mean_obliquity(jd_tt) + deps_deg
    eps = obliquity * DEG2RAD

    mu, _ = _earth_moon_gm(reader)

    # Get state vector (pos, vel) of Moon relative to Earth (km, km/day)
    # Convert velocity to km/s for mu (km^3/s^2)
    r, v_d = _geocentric_moon_state(reader, jd_tt)
    v = tuple(v_i / 86400.0 for v_i in v_d)

    # Specific angular momentum h = r x v
    hx = r[1]*v[2] - r[2]*v[1]
    hy = r[2]*v[0] - r[0]*v[2]
    hz = r[0]*v[1] - r[1]*v[0]

    # Eccentricity vector e = (v x h)/mu - r/|r|
    # v x h
    vhx = v[1]*hz - v[2]*hy
    vhy = v[2]*hx - v[0]*hz
    vhz = v[0]*hy - v[1]*hx

    r_mag = math.sqrt(r[0]*r[0] + r[1]*r[1] + r[2]*r[2])

    ex = vhx/mu - r[0]/r_mag
    ey = vhy/mu - r[1]/r_mag
    ez = vhz/mu - r[2]/r_mag

    # The eccentricity vector points to PERIGEE.
    # True Lilith is the APOGEE, which is exactly opposite.
    ax, ay, az = -ex, -ey, -ez

    # Rotate apogee vector through P then N (J2000 ICRF → true equator of date)
    P = precession_matrix_equatorial(jd_tt)
    N = nutation_matrix_equatorial(jd_tt)
    a_vec = (ax, ay, az)
    a_prec = mat_vec_mul(P, a_vec)
    a_true = mat_vec_mul(N, a_prec)

    # Extract ecliptic longitude from true-equator-of-date vector
    eps = (mean_obliquity(jd_tt) + deps_deg) * DEG2RAD
    aye_true = a_true[1] * math.cos(eps) + a_true[2] * math.sin(eps)
    axe_true = a_true[0]
    return math.atan2(aye_true, axe_true) * RAD2DEG % 360.0


# ---------------------------------------------------------------------------
# Phase 2: next_moon_node_crossing
# ---------------------------------------------------------------------------

def next_moon_node_crossing(
    jd_start: float,
    reader: KernelReader | None = None,
    ascending: bool = True,
) -> float:
    """
    Find the next geocentric lunar node crossing after ``jd_start``.

    Computational object
    --------------------
    Root of the Moon's true ecliptic latitude of date, β(t) = 0, where
    ``β`` changes sign across the root.

    Direction criterion
    -------------------
    - Ascending node: β changes from negative to non-negative.
    - Descending node: β changes from non-negative to negative.

    Method
    ------
    1. Scan forward in fixed 0.5-day brackets to locate the next sign change.
    2. Refine the bracket root with deterministic bisection.

    Returns
    -------
    Julian Day (UT1) of the requested next crossing.
    """
    if reader is None:
        reader = get_active_reader()
        if reader is None:
            raise MissingKernelError(
                "No planetary kernel is provided and no active reader context was found. "
                "Pass a reader explicitly or use the Moira facade."
            )

    def _moon_latitude_deg(jd_ut: float) -> float:
        """Moon geocentric true ecliptic latitude (degrees)."""
        jd_tt = _ut1_to_ephemeris_tt(jd_ut, reader)

        if _reader_uses_inpop19a(reader):
            moon_geo = reader.position(*_INPOP19A_MOON_ROUTE[0], jd_tt)
        else:
            moon_bary = reader.position(3, 301, jd_tt)
            earth_bary = reader.position(3, 399, jd_tt)
            moon_geo = vec_sub(moon_bary, earth_bary)

        deps_deg = _nutation(jd_tt)[1]
        P = precession_matrix_equatorial(jd_tt)
        N = nutation_matrix_equatorial(jd_tt)
        moon_true_eq = mat_vec_mul(N, mat_vec_mul(P, moon_geo))

        eps = (mean_obliquity(jd_tt) + deps_deg) * DEG2RAD
        cos_eps = math.cos(eps)
        sin_eps = math.sin(eps)

        x_eq, y_eq, z_eq = moon_true_eq
        z_ecl = -y_eq * sin_eps + z_eq * cos_eps
        r = math.sqrt(x_eq * x_eq + y_eq * y_eq + z_eq * z_eq)
        if r < 1e-30:
            return 0.0
        return math.asin(max(-1.0, min(1.0, z_ecl / r))) * RAD2DEG

    def _signed_target(jd_ut: float) -> float:
        lat = _moon_latitude_deg(jd_ut)
        return lat if ascending else -lat

    step_days = 0.5
    max_span_days = 30.0
    end_jd = jd_start + max_span_days

    t0 = jd_start
    f0 = _signed_target(t0)

    while t0 < end_jd:
        t1 = min(t0 + step_days, end_jd)
        f1 = _signed_target(t1)

        if f0 <= 0.0 <= f1:
            return _bisect_lat(_signed_target, t0, t1)

        t0, f0 = t1, f1

    node_name = "ascending" if ascending else "descending"
    raise ValueError(
        f"next_moon_node_crossing: no {node_name} node crossing found "
        f"within {max_span_days} days of JD {jd_start:.1f}."
    )


def _bisect_lat(func, t0: float, t1: float, iterations: int = 52) -> float:
    """Bisect a bracketed sign-change of func over [t0, t1]."""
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
# NodesAndApsides
# ---------------------------------------------------------------------------

@dataclass(slots=True)
class NodesAndApsides:
    """Nodes and apsides for a body at a given Julian Day.

    For the Moon: ascending/descending nodes and perigee/apogee are
    computed from the lunar node engine (``true_node``, ``mean_node``).
    For planets: ascending/descending nodes and perihelion/aphelion are
    taken from the planetary-node and phenomena engines.

    Fields
    ------
    body : str
        Body name.
    jd_ut : float
        Julian Day (UT) of the computation.
    ascending_node_lon : float
        Ecliptic longitude of the ascending node, in degrees.
    descending_node_lon : float
        Ecliptic longitude of the descending node (ascending + 180°), in degrees.
    periapsis_lon : float | None
        Ecliptic longitude of perihelion / perigee, in degrees; None if not available.
    apoapsis_lon : float | None
        Ecliptic longitude of aphelion / apogee, in degrees; None if not available.
    """

    body: str
    jd_ut: float
    ascending_node_lon: float
    descending_node_lon: float
    periapsis_lon: float | None
    apoapsis_lon: float | None


_MOON_NAMES = {"moon", "luna"}
_BODY_MOON = "Moon"


def nodes_and_apsides_at(
    body: str, 
    jd_ut: float, 
    reader: KernelReader | None = None
) -> NodesAndApsides:
    """Return ascending/descending node and peri/apoapsis longitudes for ``body``.

    Moon path
    ---------
    Uses geometric lunar surfaces from this module:
    - ascending node: ``true_node``
    - apogee: ``true_lilith``
    - descending/perigee derived by 180° opposition

    Planet path
    -----------
    Uses ``moira.planetary_nodes.planetary_node`` as the single provider for
    ascending node and perihelion/aphelion outputs.
    """
    body_key = body.strip().lower()

    if body_key in _MOON_NAMES:
        if reader is None:
            reader = get_active_reader()
            if reader is None:
                raise MissingKernelError(
                    "No planetary kernel is provided and no active reader context was found. "
                    "Pass a reader explicitly or use the Moira facade."
                )
        node = true_node(jd_ut, reader=reader)
        lilith = true_lilith(jd_ut, reader=reader)

        asc = normalize_degrees(node.longitude)
        apogee = normalize_degrees(lilith.longitude)
        return NodesAndApsides(
            body=body,
            jd_ut=jd_ut,
            ascending_node_lon=asc,
            descending_node_lon=normalize_degrees(asc + 180.0),
            periapsis_lon=normalize_degrees(apogee + 180.0),
            apoapsis_lon=apogee,
        )

    from .planetary_nodes import planetary_node

    pdata = planetary_node(body, jd_ut)
    asc = normalize_degrees(pdata.ascending_node)
    peri = None if pdata.perihelion is None else normalize_degrees(pdata.perihelion)
    apo = None if pdata.aphelion is None else normalize_degrees(pdata.aphelion)

    return NodesAndApsides(
        body=body,
        jd_ut=jd_ut,
        ascending_node_lon=asc,
        descending_node_lon=normalize_degrees(asc + 180.0),
        periapsis_lon=peri,
        apoapsis_lon=apo,
    )

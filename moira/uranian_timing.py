"""Hamburg Earth Year, personal daily meridian, and four-layer forecasting."""

from __future__ import annotations

from calendar import isleap
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from fractions import Fraction
from math import floor, inf, nextafter
from typing import Literal

from ._angles import _asc_from_armc
from ._fixed_aspect_search import _FixedScanPolicy, _scan_fixed_aspects
from .constants import Body, TROPICAL_YEAR
from .houses import _local_angles_at, _mc_from_armc
from .julian import calendar_from_jd, greenwich_mean_sidereal_time, julian_day
from .midpoints import _VALID_DIALS
from .nodes import mean_node, true_node
from .planets import all_planets_at, planet_at
from .spk_reader import KernelReader, get_reader
from .transits import CrossingSearchTruth, TransitComputationPolicy, _solar_crossing_in_window
from .uranian import UranianBody, all_uranian_at, uranian_at
from .uranian_houses import UranianHouseFrame, _house_frame
from .uranian_pictures import (
    UranianAxisTerm, UranianFactor, UranianPictureProfile, UranianSensitivePoint,
    _CIRCLE, _degrees, _display_longitude, _Layer, uranian_picture_profile,
)

__all__ = [
    "UranianForecastProfile", "UranianPersonalDailyHoroscope", "UranianActivationPass",
    "UranianActivationWindow", "UranianActivationSearch", "uranian_forecast_profile",
    "uranian_personal_daily_horoscope", "uranian_activation_search",
    "UranianEarthYearChart", "uranian_earth_year_chart",
]

_FORECAST = "https://astrax.de/pdf/KEN2010_03_Prognose_Ablauf.pdf"
_INDEX = "https://astrologiewslforum.astrax.de/viewtopic.php?t=50"
_DAILY = "https://www.astrax.de/pdf/07_Das%20Tageshoroskop%20mit%20dem%20pers%20Meridian.pdf#page=2"
_EARTH_YEAR = "https://www.astrax.de/pdf/13_Das%20Jahreshoroskop%20der%20Erde%201922.pdf#page=4"
_EARTH_SYSTEM = "https://www.astrax.de/pdf/06_Das%20horoskopische%20System%20des%20Planeten%20Erde.pdf"
_CAPRICORN = 270.0
_EARTH_YEAR_FACTORS = ("Aries Point", *Body.ALL_PLANETS, Body.MEAN_NODE)
_EARTH_YEAR_SOUTH_NODES = {Body.MEAN_NODE: "Mean South Node", Body.TRUE_NODE: "True South Node"}
_DEFAULT_FACTORS = ("Aries Point", "MC", "ASC", Body.MEAN_NODE, *Body.ALL_PLANETS, *UranianBody.HAMBURG)
_TIMING_NAMES = {
    name.casefold(): name
    for name in (*_DEFAULT_FACTORS, Body.TRUE_NODE)
}
_TIMING_NAMES["ascendant"] = "ASC"
_MovingLayer = Literal["progressed", "directed", "transiting"]


@dataclass(frozen=True, slots=True)
class UranianForecastProfile:
    """The four ephemeris layers and their equations on the chosen dial."""

    natal_jd_ut1: float
    progressed_jd_ut1: float
    target_jd_ut1: float
    natal_location: tuple[float, float]
    event_location: tuple[float, float]
    solar_arc_deg: float
    natal: tuple[UranianFactor, ...]
    progressed: tuple[UranianFactor, ...]
    directed: tuple[UranianFactor, ...]
    transiting: tuple[UranianFactor, ...]
    picture_profile: UranianPictureProfile
    sources: tuple[str, str] = (_FORECAST, _INDEX)


@dataclass(frozen=True, slots=True)
class UranianPersonalDailyHoroscope:
    """Witte's daily meridian from sidereal time and his solar-arc shortcut."""

    natal_jd_ut1: float
    day_start_jd_ut1: float
    reference_jd_ut1: float
    progressed_jd_ut1: float
    natal_location: tuple[float, float]
    sidereal_ephemeris_year: int
    natal_armc_deg: float
    natal_mc_deg: float
    day_sidereal_arc_deg: float
    progressed_sidereal_arc_deg: float
    personal_armc_deg: float
    personal_mc_deg: float
    personal_ascendant_deg: float
    solar_arc_deg: float
    transiting_solar_arc_deg: float
    solar_shortcut_mc_deg: float
    transiting: tuple[UranianFactor, ...]
    source: str = _DAILY


@dataclass(frozen=True, slots=True)
class UranianEarthYearChart:
    """Witte's Earth wheel at the December ingress and its local Meridian."""

    year: int
    start_jd_ut1: float
    end_jd_ut1: float
    ingress_sun_longitude_deg: float
    greenwich_sidereal_deg: float
    obliquity_deg: float
    longitude_deg: float
    local_armc_deg: float
    local_mc_deg: float
    factors: tuple[UranianFactor, ...]
    earth_wheel: UranianHouseFrame
    sources: tuple[str, str] = (_EARTH_YEAR, _EARTH_SYSTEM)

    @property
    def local_ic_deg(self) -> float:
        """Return Witte's target for the local solar chart."""
        return _display_longitude(Fraction(self.local_mc_deg) + 180, _CIRCLE)

    def at_longitude(self, longitude_deg: float) -> UranianEarthYearChart:
        """Project the same Earth-year chart to another east-positive meridian."""
        longitude = _earth_year_longitude(longitude_deg)
        armc, mc = _earth_year_meridian(self.greenwich_sidereal_deg, self.obliquity_deg, longitude)
        return replace(self, longitude_deg=longitude, local_armc_deg=armc, local_mc_deg=mc)


@dataclass(frozen=True, slots=True)
class UranianActivationPass:
    """One exact dial contact with its motion and numerical residual."""

    jd_ut1: float
    residual_deg: float
    motion: str


@dataclass(frozen=True, slots=True)
class UranianActivationWindow:
    """One connected spell within orb, with exact or clipped boundaries."""

    start_jd_ut1: float
    end_jd_ut1: float
    entry_status: str
    exit_status: str


@dataclass(frozen=True, slots=True)
class UranianActivationSearch:
    """Finite scan of a moving position or midpoint against a fixed axis."""

    movers: tuple[str, ...]
    layer: _MovingLayer
    target_longitude_deg: float
    dial_deg: float
    orb_deg: float
    start_jd_ut1: float
    end_jd_ut1: float
    passes: tuple[UranianActivationPass, ...]
    windows: tuple[UranianActivationWindow, ...]
    complete: bool
    reasons: tuple[str, ...]
    evaluations: int
    scanned_intervals: tuple[tuple[float, float], ...]


def _midnight(jd: float) -> float:
    return floor(jd + 0.5) - 0.5


def _epochs(natal: float, target: float) -> tuple[float, float]:
    birth = float(_degrees(natal, "natal UT1 Julian date"))
    event = float(_degrees(target, "target UT1 Julian date"))
    if _midnight(event) < _midnight(birth):
        raise ValueError("the target UT1 day precedes the birth day")
    return birth, event


def _location(latitude: float, longitude: float) -> tuple[float, float]:
    lat = float(_degrees(latitude, "latitude"))
    lon = float(_degrees(longitude, "longitude"))
    if not -90 < lat < 90 or not -180 <= lon <= 180:
        raise ValueError("Hamburg timing needs latitude in (-90°, 90°) and longitude in [-180°, 180°]")
    return lat, lon


def _factor_names(factors: Iterable[str] | None) -> tuple[str, ...]:
    if factors is None:
        return _DEFAULT_FACTORS
    if isinstance(factors, str):
        factors = (factors,)
    canonical = []
    for name in factors:
        if not isinstance(name, str) or name.strip().casefold() not in _TIMING_NAMES:
            raise ValueError(f"unsupported Hamburg timing factor {name!r}")
        canonical.append(_TIMING_NAMES[name.strip().casefold()])
    if len(set(canonical)) != len(canonical):
        raise ValueError("duplicate Hamburg timing factor")
    return tuple(canonical)


def _observed(
    jd: float, location: tuple[float, float], names: tuple[str, ...], reader: KernelReader,
) -> dict[str, float]:
    positions: dict[str, float] = {"Aries Point": 0.0}
    if "MC" in names or "ASC" in names:
        angles = _local_angles_at(jd, *location)
        positions.update(MC=angles.mc, ASC=angles.asc)
    if Body.MEAN_NODE in names:
        positions[Body.MEAN_NODE] = mean_node(jd).longitude
    if Body.TRUE_NODE in names:
        positions[Body.TRUE_NODE] = true_node(jd, reader=reader).longitude
    planets = [name for name in names if name in Body.ALL_PLANETS]
    if len(planets) == 1:
        positions[planets[0]] = planet_at(planets[0], jd, reader=reader).longitude
    elif planets:
        positions.update((name, body.longitude) for name, body in all_planets_at(jd, bodies=planets, reader=reader).items())
    hypothetical = tuple(name for name in names if name in UranianBody.HAMBURG)
    if len(hypothetical) == 1:
        name = hypothetical[0]
        positions[name] = uranian_at(name, jd, reader=reader).longitude
    elif hypothetical:
        positions.update((name, body.longitude) for name, body in all_uranian_at(jd, reader=reader).items())
    return {name: positions[name] for name in names}


def _index_epoch(natal: float, event_day: float, birth_sidereal: float) -> float:
    """Unwrap Kröncke's midnight index-clock difference as ephemeris days."""
    elapsed = event_day - _midnight(natal)
    phase = ((greenwich_mean_sidereal_time(event_day) - birth_sidereal) / 360) % 1
    # Mean-year age identifies the complete revolutions of the index clock.
    return natal + round(elapsed / TROPICAL_YEAR - phase) + phase


def _layer_factors(positions: dict[str, float], names: tuple[str, ...], layer: _Layer) -> tuple[UranianFactor, ...]:
    return tuple(UranianFactor(name, positions[name], layer) for name in names)


def uranian_forecast_profile(
    natal_jd_ut1: float, target_jd_ut1: float, latitude_deg: float, longitude_deg: float,
    *,
    factors: Iterable[str] | None = None,
    event_location: tuple[float, float] | None = None,
    axis: float | UranianFactor | None = None,
    dial_deg: float = 22.5,
    orb_deg: float = 1.0,
    sensitive_points: Iterable[UranianSensitivePoint] = (),
    reader: KernelReader | None = None,
) -> UranianForecastProfile:
    """Calculate Kröncke's radix, index progression, solar arc and transit layers.

    Epoch inputs are UT1 Julian dates. Event-day midnight sets the index clock,
    while the transit layer uses the exact event time. Angles in the progression
    and transit use the event location when supplied. The progressed MC is the
    default search axis. The dial and its inclusive orb are configurable.
    """
    natal, target = _epochs(natal_jd_ut1, target_jd_ut1)
    birthplace = _location(latitude_deg, longitude_deg)
    event_place = birthplace if event_location is None else _location(*event_location)
    names = _factor_names(factors)
    reader = reader if reader is not None else get_reader()
    ephemeris_epoch = _index_epoch(natal, _midnight(target), greenwich_mean_sidereal_time(_midnight(natal)))
    natal_positions = _observed(natal, birthplace, tuple(dict.fromkeys((*names, Body.SUN))), reader)
    progressed_required = (*names, Body.SUN) if axis is not None else (*names, Body.SUN, "MC")
    progressed_positions = _observed(ephemeris_epoch, event_place, tuple(dict.fromkeys(progressed_required)), reader)
    arc = (progressed_positions[Body.SUN] - natal_positions[Body.SUN]) % 360
    radix = _layer_factors(natal_positions, names, "natal")
    progressed = _layer_factors(progressed_positions, names, "progressed")
    directed = tuple(UranianFactor(factor.name, (factor.longitude_deg + arc) % 360, "directed") for factor in radix)
    transiting = _layer_factors(_observed(target, event_place, names, reader), names, "transiting")
    if axis is None:
        axis = UranianFactor("MC", progressed_positions["MC"], "progressed")
    profile = uranian_picture_profile(
        axis, (*radix, *progressed, *directed, *transiting), dial_deg=dial_deg, orb_deg=orb_deg,
        sensitive_points=sensitive_points,
    )
    return UranianForecastProfile(natal, ephemeris_epoch, target, birthplace, event_place, arc,
                                  radix, progressed, directed, transiting, profile)


def _daily_meridian(natal_armc: float, date_arc: float, progression_arc: float, obliquity: float) -> tuple[float, float]:
    armc = (natal_armc + date_arc + progression_arc) % 360
    return armc, _mc_from_armc(armc, obliquity)


def uranian_personal_daily_horoscope(
    natal_jd_ut1: float, target_jd_ut1: float, latitude_deg: float, longitude_deg: float,
    *, factors: Iterable[str] | None = None, sidereal_ephemeris_year: int | None = None,
    reader: KernelReader | None = None,
) -> UranianPersonalDailyHoroscope:
    """Cast Witte's fixed daily meridian for the target UT1 date at the birthplace.

    The sidereal construction advances natal RA by the two ephemeris clock
    differences from a single reference year's sidereal ephemeris. The year
    defaults to 1919 in a common target year and 1920 in a leap target year
    or for a February 29 birth. The event's day offset from the birthday
    in its own year is carried into the reference calendar. The solar
    shortcut adds the solar direction and transit Sun's displacement in
    ecliptic longitude. Transit positions use the natal UT1 clock on the
    real target day.
    """
    natal, target = _epochs(natal_jd_ut1, target_jd_ut1)
    birthplace = _location(latitude_deg, longitude_deg)
    birth_day, event_day = _midnight(natal), _midnight(target)
    _, birth_month, birth_date, _ = calendar_from_jd(birth_day)
    event_year, event_month, event_date, _ = calendar_from_jd(event_day)
    leap_birth = (birth_month, birth_date) == (2, 29)
    leap_event_year = isleap(event_year)
    needs_leap_day = leap_birth or (event_month, event_date) == (2, 29)
    year = sidereal_ephemeris_year
    if year is None:
        year = 1920 if leap_birth or leap_event_year else 1919
    if type(year) is not int or not 1583 <= year <= 9999 or (needs_leap_day and not isleap(year)):
        raise ValueError("sidereal_ephemeris_year must be a Gregorian year supporting both dates")
    birth_reference = julian_day(year, birth_month, birth_date, 0.0)
    anniversary_month, anniversary_date = (3, 1) if leap_birth and not leap_event_year else (birth_month, birth_date)
    anniversary = julian_day(event_year, anniversary_month, anniversary_date, 0.0)
    event_reference = birth_reference + (event_day - anniversary)
    birth_sidereal = greenwich_mean_sidereal_time(birth_reference)
    # The ephemeris clock gains about four minutes per ephemeris day. The
    # 360° sidereal rotation during a fractional day must not enter this sum.
    age_days = (event_day - birth_day) / TROPICAL_YEAR
    whole_days = floor(age_days)
    progressed_day = birth_reference + whole_days
    progressed_sidereal = greenwich_mean_sidereal_time(progressed_day)
    next_sidereal = greenwich_mean_sidereal_time(progressed_day + 1)
    fraction_arc = ((next_sidereal - progressed_sidereal) % 360) * (age_days - whole_days)
    progressed_arc = (progressed_sidereal - birth_sidereal + fraction_arc) % 360
    day_arc = (greenwich_mean_sidereal_time(event_reference) - birth_sidereal) % 360
    angles = _local_angles_at(natal, *birthplace)
    armc, mc = _daily_meridian(angles.armc, day_arc, progressed_arc, angles.obliquity)
    asc = _asc_from_armc(armc, angles.obliquity, birthplace[0])

    reader = reader if reader is not None else get_reader()
    reference = natal + (event_day - birth_day)
    progressed = natal + age_days
    names = _factor_names(factors)
    positions = _observed(reference, birthplace, tuple(dict.fromkeys((*names, Body.SUN))), reader)
    natal_sun = planet_at(Body.SUN, natal, reader=reader).longitude
    solar_arc = (planet_at(Body.SUN, progressed, reader=reader).longitude - natal_sun) % 360
    transit_arc = (positions[Body.SUN] - natal_sun) % 360
    solar_mc = (angles.mc + solar_arc + transit_arc) % 360
    return UranianPersonalDailyHoroscope(
        natal, event_day, reference, progressed, birthplace, year, angles.armc, angles.mc,
        day_arc, progressed_arc, armc, mc, asc, solar_arc, transit_arc, solar_mc,
        _layer_factors(positions, names, "transiting"),
    )


def _earth_year_longitude(value: float) -> float:
    longitude = _degrees(value, "longitude")
    if not -180 <= longitude <= 180:
        raise ValueError("Earth Year longitude must be in [-180°, 180°]")
    return float(longitude)


def _earth_year_meridian(greenwich: float, obliquity: float, longitude: float) -> tuple[float, float]:
    armc = _display_longitude(Fraction(greenwich) + Fraction(longitude), _CIRCLE)
    return armc, _mc_from_armc(armc, obliquity)


def _december_capricorn_crossing(
    calendar_year: int, sun_longitude: Callable[[float], float],
) -> CrossingSearchTruth:
    crossing = _solar_crossing_in_window(
        _CAPRICORN, sun_longitude, julian_day(calendar_year, 12, 15),
        julian_day(calendar_year + 1, 1, 1), TransitComputationPolicy(),
    )
    if crossing is None:
        raise ValueError(f"No tropical Capricorn ingress found in December {calendar_year}")
    return crossing


def _first_direct_crossing_bracket(
    residual: Callable[[float], float], low: float, high: float,
) -> tuple[float, float]:
    """Narrow a negative-to-nonnegative crossing to adjacent time samples."""
    while nextafter(low, inf) < high:
        middle = low + (high - low) / 2
        if residual(middle) < 0:
            low = middle
        else:
            high = middle
    return low, high


def _certify_capricorn_ingress(
    crossing: CrossingSearchTruth, calendar_year: int, sun_longitude: Callable[[float], float],
) -> float:
    low, high = crossing.bracket_start_jd_ut, crossing.bracket_end_jd_ut
    # At exact equality the generic solver may collapse the bracket,
    # including when several adjacent epochs share that longitude.
    if low == high:
        low = nextafter(high, -inf)
        if sun_longitude(low) >= _CAPRICORN:
            low = crossing.search_start_jd_ut
    if not sun_longitude(low) < _CAPRICORN <= sun_longitude(high):
        raise ValueError(f"Cannot certify the December {calendar_year} Capricorn ingress bracket")
    return _first_direct_crossing_bracket(lambda jd: sun_longitude(jd) - _CAPRICORN, low, high)[1]


def uranian_earth_year_chart(
    year: int,
    longitude_deg: float = 0.0,
    *,
    factors: Iterable[str] | None = None,
    reader: KernelReader | None = None,
) -> UranianEarthYearChart:
    """Cast the Earth year named for the Gregorian year after its opening ingress.

    The chart covers the half-open UT1 interval from the Sun's tropical
    Capricorn ingress in December of year minus one to the next ingress.
    The fixed Earth wheel starts house four at 270°. East longitude adds
    to Greenwich apparent sidereal time before projecting the local MC.
    The local MC is Witte's lunar target and its opposite is his solar target.
    """
    if type(year) is not int:
        raise ValueError("Earth Year must be a Gregorian year given as an integer")
    longitude = _earth_year_longitude(longitude_deg)
    names = _factor_names(_EARTH_YEAR_FACTORS if factors is None else factors)
    if "MC" in names or "ASC" in names:
        raise ValueError("Earth Year factors use the fixed Earth wheel. Use local_mc_deg for the local Meridian.")
    names = tuple(dict.fromkeys((*names, Body.SUN)))
    reader = reader if reader is not None else get_reader()

    def sun_longitude(jd_ut1: float) -> float:
        return planet_at(Body.SUN, jd_ut1, reader=reader).longitude

    opening = _december_capricorn_crossing(year - 1, sun_longitude)
    closing = _december_capricorn_crossing(year, sun_longitude)
    start = _certify_capricorn_ingress(opening, year - 1, sun_longitude)
    end = _certify_capricorn_ingress(closing, year, sun_longitude)
    greenwich = _local_angles_at(start, 0.0, 0.0)
    armc, mc = _earth_year_meridian(greenwich.armc, greenwich.obliquity, longitude)
    positions = _observed(start, (0.0, 0.0), names, reader)
    sampled_sun = positions[Body.SUN]
    positions[Body.SUN] = _CAPRICORN
    for north, south in _EARTH_YEAR_SOUTH_NODES.items():
        if north in positions:
            positions[south] = _display_longitude(Fraction(positions[north]) + 180, _CIRCLE)
    earth_wheel = _house_frame(
        "earth", Fraction(90), 10,
        {name.casefold(): (name, Fraction(value)) for name, value in positions.items()},
    )
    return UranianEarthYearChart(
        year, start, end, sampled_sun, greenwich.armc, greenwich.obliquity,
        longitude, armc, mc, _layer_factors(positions, tuple(positions), "natal"), earth_wheel,
    )


def uranian_activation_search(
    target: float | UranianAxisTerm | UranianSensitivePoint | UranianPictureProfile,
    movers: Iterable[str],
    start_jd_ut1: float, end_jd_ut1: float,
    *,
    natal_jd_ut1: float,
    latitude_deg: float,
    longitude_deg: float,
    layer: _MovingLayer = "transiting",
    event_location: tuple[float, float] | None = None,
    dial_deg: float = 22.5,
    orb_deg: float = 1.0,
    max_evaluations: int = 20000,
    reader: KernelReader | None = None,
) -> UranianActivationSearch:
    """Scan a fixed axis or sensitive formula for one moving factor or midpoint.

    A midpoint on either side of a full-wheel comparison can contact at
    either end of its axis. For the
    progressed and directed tracks, interpolate the daily index epoch between
    consecutive dates at the natal UT1 clock. A finite adaptive scan publishes
    its coverage and unresolved cases along with exact passes and orb windows.
    """
    names = _factor_names(movers)
    if len(names) not in (1, 2):
        raise ValueError("choose one moving factor or two distinct midpoint operands")
    if layer not in ("progressed", "directed", "transiting"):
        raise ValueError("activation layer must be progressed, directed, or transiting")
    natal, start = _epochs(natal_jd_ut1, start_jd_ut1)
    _, end = _epochs(natal, end_jd_ut1)
    if start < natal or end <= start:
        raise ValueError("activation bounds must be ordered and at or after birth")
    birthplace = _location(latitude_deg, longitude_deg)
    place = birthplace if event_location is None else _location(*event_location)
    if isinstance(target, UranianAxisTerm):
        focus = target.geometry.matched_longitude_deg
    elif isinstance(target, UranianSensitivePoint):
        focus = target.longitude_deg
    elif isinstance(target, UranianPictureProfile):
        focus = target.axis_longitude_deg
    else:
        focus = _display_longitude(_degrees(target, "activation target"), _CIRCLE)
    dial = float(_degrees(dial_deg, "dial"))
    if dial not in _VALID_DIALS:
        raise ValueError("Uranian dial must be 360°, 90°, 45°, or 22.5°")
    midpoint_axis = isinstance(target, UranianAxisTerm) and len(target.factors) == 2
    period = min(dial, 180.0) if len(names) == 2 or midpoint_axis else dial
    orb = float(_degrees(orb_deg, "orb"))
    if not 0 <= orb < period / 2:
        raise ValueError("activation orb must be nonnegative and smaller than half the contact period")
    if type(max_evaluations) is not int or max_evaluations < 1:
        raise ValueError("max_evaluations must be a positive integer")
    reader = reader if reader is not None else get_reader()

    birth_sidereal = greenwich_mean_sidereal_time(_midnight(natal))
    birth_clock = natal - _midnight(natal)
    phase_scale = len(names)
    phase_period = period * phase_scale
    fixed = _observed(natal, birthplace, tuple(dict.fromkeys((*names, Body.SUN))), reader) if layer == "directed" else {}

    def moving_longitude(jd: float) -> float:
        if layer == "transiting":
            positions = _observed(jd, place, names, reader)
        else:
            day = _midnight(jd - birth_clock)
            before = _index_epoch(natal, day, birth_sidereal)
            after = _index_epoch(natal, day + 1, birth_sidereal)
            epoch = before + (after - before) * (jd - day - birth_clock)
            if layer == "progressed":
                positions = _observed(epoch, place, names, reader)
            else:
                arc = planet_at(Body.SUN, epoch, reader=reader).longitude - fixed[Body.SUN]
                positions = {name: fixed[name] + arc for name in names}
        # A midpoint axis uses twice its longitude. The position helper
        # can return both local angles even when only one was requested.
        return sum(positions[name] for name in names) % 360

    fast_angle = layer == "transiting" and any(name in ("MC", "ASC") for name in names)
    policy = _FixedScanPolicy(
        step_days=1 / 48 if fast_angle else 0.5,
        time_tolerance_days=0.25 / 86400,
        angular_tolerance_deg=2e-5 * phase_scale,
        curvature_tolerance_deg=0.1 * phase_scale,
        max_evaluations=max_evaluations,
        max_subdivisions=max_evaluations,
        max_depth=18,
        velocity_step_days=1 / 1440,
        stationary_rate_tolerance=2e-5 * phase_scale,
    )
    # Subdivide the full motion before testing the equivalent dial
    # branches. Sampling an already folded dial can alias a rapid sweep
    # into almost no change between the endpoints and midpoint.
    phase_origin = focus * phase_scale % phase_period
    targets = tuple(
        (phase_origin + i * phase_period, 0.0, orb * phase_scale)
        for i in range(round(360 / phase_period))
    )
    scan = _scan_fixed_aspects(
        moving_longitude, targets, ((start, end, "clipped", "clipped"),), policy,
    )
    return UranianActivationSearch(
        names, layer, focus, dial, orb, start, end,
        tuple(UranianActivationPass(p.jd_ut1, p.residual_deg / phase_scale, p.motion) for p in scan.passes),
        tuple(UranianActivationWindow(w.start, w.end, w.entry_status, w.exit_status) for w in scan.windows),
        scan.complete, scan.reasons, scan.evaluations, scan.scanned_intervals,
    )

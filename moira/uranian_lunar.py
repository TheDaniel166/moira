"""Witte's natal synodic cycle, lunation profection, and daily lunar chart."""

from __future__ import annotations

from bisect import bisect_right
from calendar import isleap
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from math import remainder

from .constants import Body
from .houses import _local_angles_at
from .julian import calendar_from_jd, julian_day
from .lunar_month import _angular_crossings
from .planets import all_planets_at
from .spk_reader import KernelReader, get_reader
from .transits import _refine_solar_crossing
from .uranian_houses import UranianHouseFrame, _house_frame, _meridian_cusps
from .uranian_pictures import UranianFactor, _CIRCLE, _degrees, _display_longitude
from .uranian_timing import _factor_names, _layer_factors, _location, _observed

__all__ = [
    "UranianLunationPhase", "UranianSynodicLunation", "UranianLunationProfection",
    "UranianDailyLunarChart", "UranianLunarProjection", "UranianLunarProjectionPoint",
    "uranian_synodic_lunation", "uranian_lunation_profection", "uranian_daily_lunar_chart",
]

_SYNODIC = "https://www.astrax.de/pdf/14_Die%20Synodische%20Lunation.pdf#page=3"
_PROFECTION = "https://www.astrax.de/pdf/15_Die%20Profektion%20und%20die%20Lunation.pdf#page=3"
_DAILY = "https://www.astrax.de/pdf/43_Das%20Lunarhoroskop%20eines%20Tages%201924%20AstrBlaetter%20187-188.pdf#page=2"
_DAY_MIRRORS = "https://www.astrax.de/pdf/33_Das%20Tageshoroskop_AstrBlaetter_1924_26-28.pdf#page=3"
_ROOT_SECONDS = 0.01
_Luminaries = Callable[[float], tuple[float, float]]


@dataclass(frozen=True, slots=True)
class UranianLunationPhase:
    """A twelfth aspect and its recurring position within a life year."""

    elongation_deg: int
    jd_ut1: float
    sun_longitude_deg: float
    moon_longitude_deg: float
    life_year_fraction: float


@dataclass(frozen=True, slots=True)
class UranianSynodicLunation:
    """One symbolic life year bounded by returns to the natal elongation."""

    natal_jd_ut1: float
    ordinal: int
    natal_elongation_deg: float
    start_jd_ut1: float
    end_jd_ut1: float
    start_sun_deg: float
    start_moon_deg: float
    end_sun_deg: float
    end_moon_deg: float
    moon_arc_deg: float
    phases: tuple[UranianLunationPhase, ...]
    source: str = _SYNODIC


@dataclass(frozen=True, slots=True)
class UranianLunationProfection:
    """The symbolic lunar epoch and the resulting solar arc applied to the radix."""

    lunation: UranianSynodicLunation
    target_jd_ut1: float
    year_start_jd_ut1: float
    year_end_jd_ut1: float
    symbolic_jd_ut1: float
    symbolic_sun_deg: float
    synodic_meridian_deg: float
    profection_arc_deg: float
    natal: tuple[UranianFactor, ...]
    profected: tuple[UranianFactor, ...]
    source: str = _PROFECTION


@dataclass(frozen=True, slots=True)
class UranianLunarProjectionPoint:
    """An original daily factor, its rotated longitude, and its reflection."""

    factor: str
    longitude_deg: float
    projected_longitude_deg: float
    mirror_longitude_deg: float


@dataclass(frozen=True, slots=True)
class UranianLunarProjection:
    """One direction of a daily-chart comparison on a stated meridian axis."""

    name: str
    rotation_deg: float
    mirror_axis_deg: float
    points: tuple[UranianLunarProjectionPoint, ...]


@dataclass(frozen=True, slots=True)
class UranianDailyLunarChart:
    """Witte's five wheels and the reciprocal lunar rotations at an event."""

    jd_ut1: float
    latitude_deg: float
    longitude_deg: float
    place_longitude_deg: float
    frames: tuple[UranianHouseFrame, ...]
    projections: tuple[UranianLunarProjection, ...]
    sources: tuple[str, str] = (_DAILY, _DAY_MIRRORS)


def _luminaries_at(reader: KernelReader) -> _Luminaries:
    @lru_cache(maxsize=512)
    def positions(jd: float) -> tuple[float, float]:
        bodies = all_planets_at(jd, bodies=(Body.SUN, Body.MOON), reader=reader)
        return bodies[Body.SUN].longitude, bodies[Body.MOON].longitude

    return positions


def _elongation(positions: tuple[float, float]) -> float:
    sun, moon = positions
    return (moon - sun) % 360.0


def _phase_hits(start: float, end: float, natal_phase: float, positions: _Luminaries) -> dict[int, float]:
    # The first and last times can themselves be the natal phase. The cycle
    # owns those through its endpoints, so keep only interior twelfth aspects.
    hits = {}
    for phase, lower, upper in _angular_crossings(
        start, end, lambda jd: _elongation(positions(jd)), 30.0, _ROOT_SECONDS, scan_step_days=0.75,
    ):
        jd = (lower + upper) / 2.0
        if phase != natal_phase and start < jd < end:
            hits[int(phase)] = jd
    return hits


def _synodic_lunation(natal: float, ordinal: int, positions: _Luminaries) -> UranianSynodicLunation:
    natal_positions = positions(natal)
    natal_sun = natal_positions[0]
    natal_phase = _elongation(natal_positions)
    first_end = natal
    start = natal
    for index, (_, lower, upper) in enumerate(_angular_crossings(
        natal, natal + 32.0 * (ordinal + 1),
        lambda jd: (_elongation(positions(jd)) - natal_phase) % 360.0,
        360.0, _ROOT_SECONDS, scan_step_days=8.0,
    )):
        end = (lower + upper) / 2.0
        if index == 0:
            first_end = end
        if index == ordinal:
            break
        start = end
    else:
        raise ValueError(f"Could not locate both boundaries of synodic lunation {ordinal}")

    initial_hits = _phase_hits(natal, first_end, natal_phase, positions)
    cycle_hits = initial_hits if ordinal == 0 else _phase_hits(start, end, natal_phase, positions)
    phase_angles = set(range(0, 360, 30)) - {natal_phase}
    if initial_hits.keys() != phase_angles or cycle_hits.keys() != phase_angles:
        raise RuntimeError("Could not resolve all interior phases of the synodic lunation")
    first_arc = 360.0 + (positions(first_end)[0] - natal_sun) % 360.0
    phases = []
    for angle, jd in cycle_hits.items():
        reference_sun, _ = positions(initial_hits[angle])
        travel = (angle - natal_phase) % 360.0 + (reference_sun - natal_sun) % 360.0
        phases.append(UranianLunationPhase(angle, jd, *positions(jd), travel / first_arc))
    start_sun, start_moon = positions(start)
    end_sun, end_moon = positions(end)
    return UranianSynodicLunation(
        natal, ordinal, natal_phase, start, end, start_sun, start_moon, end_sun, end_moon,
        360.0 + (end_sun - start_sun) % 360.0, tuple(phases),
    )


def uranian_synodic_lunation(
    natal_jd_ut1: float, ordinal: int = 0, *, reader: KernelReader | None = None,
) -> UranianSynodicLunation:
    """Find one annual symbol cycle, with ordinal zero starting at birth.

    Each boundary returns to the directed natal Moon–Sun elongation. Witte's
    phase calendar uses the Moon's unwrapped travel in the first cycle.
    Later ephemeris phases keep those first-cycle life-year fractions.
    """
    natal = float(_degrees(natal_jd_ut1, "natal UT1 Julian date"))
    if type(ordinal) is not int or ordinal < 0:
        raise ValueError("Synodic lunation ordinal must be a nonnegative integer")
    return _synodic_lunation(natal, ordinal, _luminaries_at(reader if reader is not None else get_reader()))


def _life_year(natal: float, event: float) -> tuple[int, float, float]:
    birth_year, month, day, hour = calendar_from_jd(natal)
    year, _, _, _ = calendar_from_jd(event)

    def anniversary(y: int) -> float:
        if y == birth_year:
            return natal
        if (month, day) == (2, 29) and not isleap(y):
            return julian_day(y, 3, 1, hour)
        return julian_day(y, month, day, hour)

    start = anniversary(year)
    if event < start:
        year, start = year - 1, anniversary(year - 1)
    return year - birth_year, start, anniversary(year + 1)


def _symbolic_epoch(lunation: UranianSynodicLunation, fraction: float, positions: _Luminaries) -> float:
    progress = (0.0, *(phase.life_year_fraction for phase in lunation.phases), 1.0)
    epochs = (lunation.start_jd_ut1, *(phase.jd_ut1 for phase in lunation.phases), lunation.end_jd_ut1)
    index = bisect_right(progress, fraction) - 1
    left, right = epochs[index:index + 2]
    if fraction == progress[index]:
        return left
    start_moon, end_moon = positions(left)[1], positions(right)[1]
    ratio = (fraction - progress[index]) / (progress[index + 1] - progress[index])
    target = (start_moon + ratio * ((end_moon - start_moon) % 360.0)) % 360.0
    low, high = _refine_solar_crossing(
        lambda jd: remainder(positions(jd)[1] - target, 360.0), left, right, _ROOT_SECONDS / 86400,
    )
    return (low + high) / 2.0


def uranian_lunation_profection(
    natal_jd_ut1: float, target_jd_ut1: float, latitude_deg: float, longitude_deg: float,
    *, factors: Iterable[str] | None = None, reader: KernelReader | None = None,
) -> UranianLunationProfection:
    """Map a target UT1 instant to the symbolic lunation and direct the radix.

    The life year starts at the UT1 birthday clock. A February 29 birthday
    uses March 1 in a common year. Within each phase interval, interpolate
    the Moon's travel and solve for that Moon longitude in the chosen cycle.
    The Sun there supplies the profection arc and the Moon the symbolic MC.
    """
    natal = float(_degrees(natal_jd_ut1, "natal UT1 Julian date"))
    event = float(_degrees(target_jd_ut1, "target UT1 Julian date"))
    if event < natal:
        raise ValueError("Lunation profection target precedes birth")
    location = _location(latitude_deg, longitude_deg)
    names = _factor_names(factors)
    ordinal, start, end = _life_year(natal, event)
    reader = reader if reader is not None else get_reader()
    positions = _luminaries_at(reader)
    lunation = _synodic_lunation(natal, ordinal, positions)
    epoch = _symbolic_epoch(lunation, (event - start) / (end - start), positions)
    sun, moon = positions(epoch)
    arc = (sun - positions(natal)[0]) % 360.0
    radix = _layer_factors(_observed(natal, location, names, reader), names, "natal")
    directed = tuple(UranianFactor(p.name, (p.longitude_deg + arc) % 360.0, "directed") for p in radix)
    return UranianLunationProfection(lunation, event, start, end, epoch, sun, moon, arc, radix, directed)


def _daily_longitude_projection(
    name: str, delta: Fraction, reference: Fraction, positions: Mapping[str, tuple[str, Fraction]],
) -> UranianLunarProjection:
    points = tuple(
        UranianLunarProjectionPoint(
            label, _display_longitude(value, _CIRCLE), _display_longitude(value + delta, _CIRCLE),
            _display_longitude(2 * reference - value - delta, _CIRCLE),
        )
        for label, value in positions.values()
    )
    return UranianLunarProjection(
        name, _display_longitude(delta, _CIRCLE), _display_longitude(reference, _CIRCLE), points,
    )


def _daily_lunar_geometry(
    inputs: Mapping[str, float], obliquity: float,
) -> tuple[float, tuple[UranianHouseFrame, ...], tuple[UranianLunarProjection, ...]]:
    positions = {key: (key, Fraction(value) % _CIRCLE) for key, value in inputs.items()}
    sun, moon, asc, mc = (positions[key][1] for key in ("Sun", "Moon", "ASC", "MC"))
    place = (asc - 90) % _CIRCLE
    positions["Place Longitude"] = ("Place Longitude", place)
    frames = (
        _house_frame("earth", Fraction(90), 10, positions),
        _house_frame("sun", sun, 4, positions),
        _house_frame("moon", moon, 10, positions),
        _house_frame("ascendant", asc, 1, positions),
        _house_frame("meridian", mc, 10, positions, cusps=_meridian_cusps(mc, obliquity)),
    )
    projections = (
        _daily_longitude_projection("moon_to_cancer", 90 - moon, Fraction(90), positions),
        _daily_longitude_projection("cancer_to_moon", moon - 90, Fraction(90), positions),
        _daily_longitude_projection("moon_opposite_sun", sun + 180 - moon, sun, positions),
        _daily_longitude_projection("sun_opposite_moon", moon + 180 - sun, sun, positions),
    )
    return _display_longitude(place, _CIRCLE), frames, projections


def uranian_daily_lunar_chart(
    jd_ut1: float, latitude_deg: float, longitude_deg: float,
    *, factors: Iterable[str] | None = None, reader: KernelReader | None = None,
) -> UranianDailyLunarChart:
    """Calculate Witte's daily lunar chart for a specified UT1 instant and place.

    The five wheels expose the placements from the five questions on p. 187.
    The place's astronomical longitude is Ascendant minus 90°. The lunar
    rotations and their mirrors use the Earth meridian or the solar meridian.
    """
    jd = float(_degrees(jd_ut1, "daily lunar UT1 Julian date"))
    latitude, longitude = _location(latitude_deg, longitude_deg)
    names = tuple(dict.fromkeys((*_factor_names(factors), Body.SUN, Body.MOON)))
    reader = reader if reader is not None else get_reader()
    angles = _local_angles_at(jd, latitude, longitude)
    positions = _observed(jd, (latitude, longitude), tuple(name for name in names if name not in {"MC", "ASC"}), reader)
    positions.update(MC=angles.mc, ASC=angles.asc)
    place, frames, projections = _daily_lunar_geometry(positions, angles.obliquity)
    return UranianDailyLunarChart(jd, latitude, longitude, place, frames, projections)

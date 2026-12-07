"""Dane Rudhyar's natal, progressed, and prenatal soli-lunar techniques."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterator
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
from functools import lru_cache
from math import ceil, floor, isfinite, nextafter, remainder
from numbers import Rational, Real

from .chart import ChartContext, create_chart
from .constants import Body, HouseSystem
from .houses import HousePolicy
from .lunar_month import _angular_crossings
from .planets import all_planets_at
from .progressions import ProgressionTimeKeyPolicy
from .spk_reader import KernelReader, get_reader
from .transits import SyzygySearchWithTruth, _refine_solar_crossing, last_new_moon_with_truth

__all__ = [
    "RudhyarLunationPhase", "RudhyarLunationType", "RudhyarLunationEvent",
    "RudhyarProgressedLunationCycle", "RudhyarProgressedNewMoonChart",
    "RudhyarPrenatalNewMoonChart", "RudhyarPrenatalPosition",
    "rudhyar_lunation_type", "rudhyar_progressed_lunation_cycle",
    "rudhyar_progressed_new_moon_chart", "rudhyar_prenatal_new_moon_chart",
]

_NATAL_SOURCE = "https://www.khaldea.com/rudhyar/astroarticles/lunationbirthday_4.php"
_PROGRESSED_SOURCE = "https://www.khaldea.com/rudhyar/astroarticles/progressedlunationcharts.php"
_PRENATAL_SOURCE = "https://www.khaldea.com/rudhyar/astroarticles/newmoonbeforebirth.php"
_PHASE_SPAN = 45
# A synodic month is about 29.5 days. Padding locates the preceding New Moon
# and lets adjacent queries refine their shared phase on the same daily grid.
_CONTEXT_DAYS = 33


class RudhyarLunationPhase(str, Enum):
    """The eight sectors in the order published in Your Lunation Birthday."""

    NEW_MOON = "new_moon"
    CRESCENT = "crescent"
    FIRST_QUARTER = "first_quarter"
    GIBBOUS = "gibbous"
    FULL_MOON = "full_moon"
    DISSEMINATING = "disseminating"
    LAST_QUARTER = "last_quarter"
    BALSAMIC = "balsamic"


_PHASES = tuple(RudhyarLunationPhase)


@dataclass(frozen=True, slots=True)
class RudhyarLunationType:
    """Directed natal elongation and its half-open Rudhyar sector."""

    phase: RudhyarLunationPhase
    elongation_deg: float
    start_deg: int
    end_deg: int
    source: str = _NATAL_SOURCE


@dataclass(frozen=True, slots=True)
class RudhyarLunationEvent:
    """An exact phase with separate ephemeris and symbolic life epochs."""

    phase: RudhyarLunationPhase
    target_elongation_deg: int
    ephemeris_jd_ut1: float
    age_years: float
    life_jd_ut1: float
    sun_longitude_deg: float
    moon_longitude_deg: float
    residual_deg: float
    bracket_ut1: tuple[float, float]


@dataclass(frozen=True, slots=True)
class RudhyarProgressedLunationCycle:
    """Events in a half-open life-age interval and its preceding New Moon."""

    natal_jd_ut1: float
    start_age_years: float
    end_age_years: float
    time_key: ProgressionTimeKeyPolicy
    preceding_new_moon: RudhyarLunationEvent | None
    events: tuple[RudhyarLunationEvent, ...]
    source: str = _PROGRESSED_SOURCE


@dataclass(frozen=True, slots=True)
class RudhyarProgressedNewMoonChart:
    """A standard located chart at the actual ephemeris New Moon."""

    event: RudhyarLunationEvent
    chart: ChartContext
    source: str = _PROGRESSED_SOURCE


@dataclass(frozen=True, slots=True)
class RudhyarPrenatalPosition:
    """A raw geocentric longitude and its house in the symbolic wheel."""

    body: str
    longitude_deg: float
    house: int


@dataclass(frozen=True, slots=True)
class RudhyarPrenatalNewMoonChart:
    """The strictly preceding conjunction and its conjunction-anchored houses."""

    natal_jd_ut1: float
    conjunction: SyzygySearchWithTruth
    conjunction_longitude_deg: float
    cusp_longitudes_deg: tuple[float, ...]
    positions: tuple[RudhyarPrenatalPosition, ...]
    source: str = _PRENATAL_SOURCE


def _finite(value: Real, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a finite number")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} must be a finite number") from exc
    if not isfinite(result):
        raise ValueError(f"{name} must be a finite number")
    return result


def _exact_longitude(value: Real, name: str) -> Fraction:
    finite = _finite(value, name)
    if isinstance(value, Rational):
        return Fraction(int(value.numerator), int(value.denominator))
    return Fraction(finite)


def rudhyar_lunation_type(
    sun_longitude: Real, moon_longitude: Real,
) -> RudhyarLunationType:
    """Classify the directed Moon–Sun elongation in Rudhyar's 45° sectors.

    The lower boundary starts each sector. The returned angle stays on the
    classified side if a value immediately below a boundary rounds upward.
    """
    sun = _exact_longitude(sun_longitude, "Sun longitude")
    moon = _exact_longitude(moon_longitude, "Moon longitude")
    angle = (moon - sun) % 360
    index = int(angle // _PHASE_SPAN)
    start, end = index * _PHASE_SPAN, (index + 1) * _PHASE_SPAN
    return RudhyarLunationType(
        _PHASES[index], min(float(angle), nextafter(float(end), float(start))), start, end,
    )


def _progressed_events(
    natal: float, start: float, end: float, year_days: float, reader: KernelReader,
) -> Iterator[RudhyarLunationEvent]:
    """Refine each bracket to the closest representable UT1 epoch."""
    @lru_cache(maxsize=256)
    def luminaries(jd: float) -> tuple[float, float]:
        planets = all_planets_at(jd, bodies=(Body.SUN, Body.MOON), reader=reader)
        return planets[Body.SUN].longitude, planets[Body.MOON].longitude

    def elongation(jd: float) -> float:
        sun, moon = luminaries(jd)
        return (moon - sun) % 360.0

    for angle, lower, upper in _angular_crossings(
        start, end, elongation, _PHASE_SPAN, 0.01, scan_step_days=1.0,
    ):
        def difference(jd: float) -> float:
            sun, moon = luminaries(jd)
            return remainder(moon - sun - angle, 360.0)

        low_residual, high_residual = difference(lower), difference(upper)
        if low_residual == 0.0:
            upper = lower
        elif high_residual == 0.0:
            lower = upper
        elif low_residual < 0.0 < high_residual:
            lower, upper = _refine_solar_crossing(difference, lower, upper, 0.0)
        else:
            raise RuntimeError("progressed lunation search did not bracket its phase")
        jd = min((lower, upper), key=lambda epoch: abs(difference(epoch)))
        age = jd - natal
        sun, moon = luminaries(jd)
        yield RudhyarLunationEvent(
            _PHASES[int(angle) // _PHASE_SPAN], int(angle), jd, age,
            natal + age * year_days, sun, moon, difference(jd), (lower, upper),
        )


def rudhyar_progressed_lunation_cycle(
    natal_jd_ut1: Real,
    start_age_years: Real,
    end_age_years: Real,
    *,
    time_key: ProgressionTimeKeyPolicy = ProgressionTimeKeyPolicy(),
    reader: KernelReader | None = None,
) -> RudhyarProgressedLunationCycle:
    """Find all progressed-to-progressed phase events in [start_age, end_age).

    One ephemeris day after the natal epoch represents one year of life. The
    preceding New Moon supplies context if the interval starts within a cycle.
    """
    natal = _finite(natal_jd_ut1, "natal JD UT1")
    start_age = _finite(start_age_years, "start age")
    end_age = _finite(end_age_years, "end age")
    if not 0.0 <= start_age <= end_age:
        raise ValueError("ages must satisfy 0 <= start age <= end age")
    if not isinstance(time_key, ProgressionTimeKeyPolicy):
        raise ValueError("time_key must be a ProgressionTimeKeyPolicy")
    year_days = _finite(time_key.tropical_year_days, "tropical year days")
    if year_days <= 0:
        raise ValueError("tropical year days must be positive")
    start_jd, end_jd = natal + start_age, natal + end_age
    if not (
        isfinite(start_jd) and isfinite(end_jd)
        and isfinite(natal + end_age * year_days)
        and start_jd + 1.0 > start_jd and end_jd + 1.0 > end_jd
    ):
        raise ValueError("age range must map to finite progression epochs with day resolution")
    reader = get_reader() if reader is None else reader
    preceding = None
    events = []
    for event in _progressed_events(
        natal, float(floor(start_jd) - _CONTEXT_DAYS), float(ceil(end_jd) + 1),
        year_days, reader,
    ):
        if event.phase is RudhyarLunationPhase.NEW_MOON and event.age_years <= start_age:
            preceding = event if event.age_years < start_age else None
        if start_age <= event.age_years < end_age:
            events.append(event)
    return RudhyarProgressedLunationCycle(natal, start_age, end_age, time_key, preceding, tuple(events))


def rudhyar_progressed_new_moon_chart(
    event: RudhyarLunationEvent,
    latitude: Real,
    longitude: Real,
    *,
    house_system: str = HouseSystem.PLACIDUS,
    house_policy: HousePolicy | None = None,
    reader: KernelReader | None = None,
) -> RudhyarProgressedNewMoonChart:
    """Cast the solved New Moon chart at the person's actual childhood location.

    Supply the location at the post-birth ephemeris event. Placidus is Moira's
    ordinary chart default. Supply the source system when reproducing a plate.
    """
    if not (
        isinstance(event, RudhyarLunationEvent)
        and event.phase is RudhyarLunationPhase.NEW_MOON
        and event.target_elongation_deg == 0
        and 0.0 <= event.age_years < float("inf")
    ):
        raise ValueError("event must be a New Moon at or after birth")
    chart = create_chart(
        _finite(event.ephemeris_jd_ut1, "ephemeris JD UT1"),
        _finite(latitude, "latitude"), _finite(longitude, "longitude"),
        house_system=house_system, reader=reader, policy=house_policy,
    )
    return RudhyarProgressedNewMoonChart(event, chart)


def rudhyar_prenatal_new_moon_chart(
    natal_jd_ut1: Real, *, reader: KernelReader | None = None,
) -> RudhyarPrenatalNewMoonChart:
    """Place the strictly preceding New Moon on cusp I of a symbolic equal wheel.

    The Sun supplies the conjunction longitude. Both luminaries own cusp I,
    while their raw ephemeris longitudes remain available in the result.
    """
    natal = _finite(natal_jd_ut1, "natal JD UT1")
    reader = get_reader() if reader is None else reader
    conjunction = last_new_moon_with_truth(natal, reader=reader)
    planets = all_planets_at(conjunction.jd_ut, bodies=Body.ALL_PLANETS, reader=reader)
    anchor = planets[Body.SUN].longitude
    cusps = tuple((anchor + 30 * index) % 360.0 for index in range(12))
    sorted_houses = sorted((cusp, house) for house, cusp in enumerate(cusps, 1))
    sorted_cusps, house_numbers = zip(*sorted_houses)
    positions = tuple(
        RudhyarPrenatalPosition(
            body, planets[body].longitude, 1 if body in (Body.SUN, Body.MOON)
            else house_numbers[bisect_right(sorted_cusps, planets[body].longitude) - 1],
        )
        for body in Body.ALL_PLANETS
    )
    return RudhyarPrenatalNewMoonChart(natal, conjunction, anchor, cusps, positions)

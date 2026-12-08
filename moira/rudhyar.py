"""Dane Rudhyar's natal, progressed, and prenatal soli-lunar techniques."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from enum import Enum
from fractions import Fraction
from functools import lru_cache
from math import floor, fsum, inf, isfinite, nextafter, remainder, ulp
from numbers import Rational, Real

from .chart import ChartContext, create_chart
from .constants import Body, HouseSystem
from .houses import HousePolicy
from .planets import all_planets_at
from .progressions import ProgressionTimeKeyPolicy
from .spk_reader import KernelReader, get_reader
from .transits import CrossingSearchTruth, SyzygySearchWithTruth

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
_PHASE_TARGETS = tuple(range(0, 360, _PHASE_SPAN))
_MAX_DAILY_ADVANCE = _PHASE_SPAN / 2
# Look back far enough to bracket the previous New Moon even at an exact birth conjunction.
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
    start_age_years: float | Fraction
    end_age_years: float | Fraction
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


def _exact_number(value: Real, name: str) -> Fraction:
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
    sun = _exact_number(sun_longitude, "Sun longitude")
    moon = _exact_number(moon_longitude, "Moon longitude")
    angle = (moon - sun) % 360
    index = int(angle // _PHASE_SPAN)
    start, end = index * _PHASE_SPAN, (index + 1) * _PHASE_SPAN
    return RudhyarLunationType(
        _PHASES[index], min(float(angle), nextafter(float(end), float(start))), start, end,
    )


def _phase_residual(sun: float, moon: float, target: int) -> float:
    """Reduce to a signed residual while preserving the sign near a phase."""
    turns = round((moon - sun - target) / 360.0)
    return fsum((moon, -sun, -target, -360.0 * turns))


def _refine_phase(
    residual: Callable[[float], float], lower: float, upper: float,
) -> tuple[float, float]:
    """Retain the first non-negative sample and its predecessor or an exact root."""
    while lower < (midpoint := lower + (upper - lower) / 2.0) < upper:
        if residual(midpoint) < 0.0:
            lower = midpoint
        else:
            upper = midpoint
    if residual(upper) == 0.0:
        return upper, upper
    return lower, upper


def _phase_crossings(
    start: float, end: float, reader: KernelReader, targets: tuple[int, ...],
) -> Iterator[tuple[int, float, float, tuple[float, float]]]:
    """Scan daily and refine to an exact root or adjacent UT1 floats."""
    @lru_cache(maxsize=256)
    def luminaries(jd: float) -> tuple[float, float]:
        planets = all_planets_at(jd, bodies=(Body.SUN, Body.MOON), reader=reader)
        return planets[Body.SUN].longitude, planets[Body.MOON].longitude

    left, left_luminaries = start, luminaries(start)
    while left < end:
        right = min(left + 1.0, end)
        if not 0.0 < right - left <= 1.0:
            raise ValueError("Rudhyar lunation search requires day resolution")
        right_luminaries = luminaries(right)
        left_sun, left_moon = left_luminaries
        right_sun, right_moon = right_luminaries
        advance = remainder(fsum((right_moon, -right_sun, -left_moon, left_sun)), 360.0)
        if not 0.0 <= advance < _MAX_DAILY_ADVANCE or (advance == 0.0 and right - left == 1.0):
            raise RuntimeError("Rudhyar lunation search exceeded its forward daily angular bound")
        for target in targets:
            low = _phase_residual(*left_luminaries, target)
            high = _phase_residual(*right_luminaries, target)
            if -_MAX_DAILY_ADVANCE < low < 0.0 <= high < _MAX_DAILY_ADVANCE:
                lower, upper = _refine_phase(
                    lambda jd: _phase_residual(*luminaries(jd), target), left, right,
                )
                yield target, lower, upper, luminaries(upper)
        left, left_luminaries = right, right_luminaries


def _age_value(age: Fraction) -> float | Fraction:
    """Preserve exact cutoffs while keeping float output for ordinary ages."""
    rounded = float(age)
    return rounded if rounded == age else age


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
    start_age = _exact_number(start_age_years, "start age")
    end_age = _exact_number(end_age_years, "end age")
    if not 0.0 <= start_age <= end_age:
        raise ValueError("ages must satisfy 0 <= start age <= end age")
    if not isinstance(time_key, ProgressionTimeKeyPolicy):
        raise ValueError("time_key must be a ProgressionTimeKeyPolicy")
    year_days = _finite(time_key.tropical_year_days, "tropical year days")
    if year_days <= 0:
        raise ValueError("tropical year days must be positive")
    start_epoch = Fraction(natal) + start_age
    end_epoch = Fraction(natal) + end_age
    start_jd = _finite(start_epoch, "start epoch")
    end_jd = _finite(end_epoch, "end epoch")
    if not (
        isfinite(natal + float(end_age) * year_days)
        and start_jd + 1.0 > start_jd and end_jd + 1.0 > end_jd
    ):
        raise ValueError("age range must map to finite progression epochs with day resolution")
    reader = get_reader() if reader is None else reader
    preceding = None
    events = []
    # A reported root is never below its true crossing. The last float at or
    # before the requested end therefore suffices, including for an empty interval.
    scan_end = nextafter(end_jd, -inf) if end_jd > end_epoch else end_jd
    for target, lower, jd, (sun, moon) in _phase_crossings(
        float(floor(start_jd) - _CONTEXT_DAYS), scan_end, reader, _PHASE_TARGETS,
    ):
        age = jd - natal
        event = RudhyarLunationEvent(
            _PHASES[target // _PHASE_SPAN], target, jd, age,
            natal + age * year_days, sun, moon, _phase_residual(sun, moon, target), (lower, jd),
        )
        if target == 0 and jd <= start_epoch:
            preceding = event if jd < start_epoch else None
        if start_epoch <= jd < end_epoch:
            events.append(event)
    return RudhyarProgressedLunationCycle(
        natal, _age_value(start_age), _age_value(end_age), time_key, preceding, tuple(events),
    )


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
        and _exact_number(event.target_elongation_deg, "target elongation") == 0
        and _exact_number(event.age_years, "event age") >= 0
    ):
        raise ValueError("event must be a New Moon at or after birth")
    jd = _finite(event.ephemeris_jd_ut1, "ephemeris JD UT1")
    _finite(event.life_jd_ut1, "life JD UT1")
    if not isinstance(event.bracket_ut1, tuple) or len(event.bracket_ut1) != 2:
        raise ValueError("event must carry a two-epoch New Moon bracket")
    lower, upper = (_finite(epoch, "New Moon bracket epoch") for epoch in event.bracket_ut1)
    if not lower <= jd <= upper <= nextafter(lower, inf):
        raise ValueError("event epoch must lie in its exact or adjacent-float New Moon bracket")
    event_sun = _finite(event.sun_longitude_deg, "event Sun longitude")
    event_moon = _finite(event.moon_longitude_deg, "event Moon longitude")
    event_residual = _finite(event.residual_deg, "event angular residual")
    if not (0.0 <= event_sun < 360.0 and 0.0 <= event_moon < 360.0):
        raise ValueError("event luminary longitudes must lie in [0, 360)")

    chart = create_chart(
        jd, _finite(latitude, "latitude"), _finite(longitude, "longitude"),
        house_system=house_system, reader=reader, policy=house_policy,
    )
    sun, moon = chart.planets[Body.SUN].longitude, chart.planets[Body.MOON].longitude
    residual = _phase_residual(sun, moon, 0)
    angular_roundoff = 4 * ulp(360.0)
    if abs(residual) > (upper - lower) * _MAX_DAILY_ADVANCE + angular_roundoff:
        raise ValueError("chart epoch does not contain a New Moon within the supplied bracket precision")
    if max(abs(sun - event_sun), abs(moon - event_moon), abs(residual - event_residual)) > angular_roundoff:
        raise ValueError("event luminary positions or residual do not agree with the New Moon chart")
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
    start = float(floor(natal) - _CONTEXT_DAYS)
    preceding = None
    for _, lower, upper, _ in _phase_crossings(start, natal, reader, (0,)):
        if upper < natal:
            preceding = lower, upper
    if preceding is None:
        raise RuntimeError("Rudhyar prenatal search did not find a strictly preceding New Moon")
    lower, upper = preceding
    conjunction = SyzygySearchWithTruth(
        jd_ut=upper, phase_kind="New Moon", target_elongation_deg=0.0,
        reference_frame="apparent_geocentric_true_ecliptic_of_date",
        search_truth=CrossingSearchTruth(
            search_start_jd_ut=start, search_end_jd_ut=natal, step_days=1.0,
            bracket_start_jd_ut=lower, bracket_end_jd_ut=upper, crossing_jd_ut=upper,
            solver_tolerance_days=max(upper - lower, ulp(upper)),
        ),
    )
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

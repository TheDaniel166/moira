"""Dane Rudhyar's natal, progressed, and prenatal soli-lunar techniques."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace
from enum import Enum
from fractions import Fraction
from functools import lru_cache
from math import floor, fsum, inf, isfinite, nextafter, remainder, ulp
from numbers import Rational, Real
from typing import Literal

from .chart import ChartContext, create_chart
from .constants import Body, HouseSystem
from .houses import HousePolicy
from .planets import all_planets_at
from .progressions import ProgressionTimeKeyPolicy
from .spk_reader import S_PER_DAY, T0, KernelReader, get_reader
from .transits import CrossingSearchTruth, SyzygySearchWithTruth

__all__ = [
    "RudhyarLunationPhase", "RudhyarLunationType", "RudhyarLunationEvent",
    "RudhyarProgressedLunationCycle", "RudhyarProgressedNewMoonChart",
    "RudhyarConverseLunationCycle", "RudhyarDirectedPosition",
    "RudhyarProgressedNewMoonDirections",
    "RudhyarPrenatalNewMoonChart", "RudhyarPrenatalPosition",
    "rudhyar_lunation_type", "rudhyar_progressed_lunation_cycle",
    "rudhyar_progressed_new_moon_chart", "rudhyar_prenatal_new_moon_chart",
    "rudhyar_converse_lunation_cycle", "rudhyar_progressed_new_moon_directions",
    "rudhyar_progressed_new_moon_directions_at",
]

_NATAL_SOURCE = "https://www.khaldea.com/rudhyar/astroarticles/lunationbirthday_4.php"
_PROGRESSED_SOURCE = "https://www.khaldea.com/rudhyar/astroarticles/progressedlunationcharts.php"
_PRENATAL_SOURCE = "https://www.khaldea.com/rudhyar/astroarticles/newmoonbeforebirth.php"
_CONVERSE_SOURCE = "https://www.khaldea.com/rudhyar/astroarticles/converseprogressions.php"
_PHASE_SPAN = 45
_PHASE_TARGETS = tuple(range(0, 360, _PHASE_SPAN))
_MAX_DAILY_ADVANCE = _PHASE_SPAN / 2
_ANGULAR_ROUNDOFF = 4 * ulp(360.0)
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
    age_years: float | Fraction
    life_jd_ut1: float
    sun_longitude_deg: float
    moon_longitude_deg: float
    residual_deg: float
    bracket_ut1: tuple[float, float]
    direction: Literal["direct", "converse"] = "direct"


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
class RudhyarConverseLunationCycle:
    """Prenatal phase events in increasing life-age order."""

    natal_jd_ut1: float
    start_age_years: float | Fraction
    end_age_years: float | Fraction
    time_key: ProgressionTimeKeyPolicy
    phases: tuple[RudhyarLunationPhase, ...]
    events: tuple[RudhyarLunationEvent, ...]
    direction: Literal["converse"] = "converse"
    source: str = _CONVERSE_SOURCE


@dataclass(frozen=True, slots=True)
class RudhyarProgressedNewMoonChart:
    """A standard located chart at the actual ephemeris New Moon."""

    event: RudhyarLunationEvent
    chart: ChartContext
    source: str = _PROGRESSED_SOURCE


@dataclass(frozen=True, slots=True)
class RudhyarDirectedPosition:
    """One planet's longitudes and exact assignment in the fixed radix houses."""

    body: str
    radix_longitude_deg: float
    longitude_deg: float
    radix_house: int | None = None


@dataclass(frozen=True, slots=True)
class RudhyarProgressedNewMoonDirections:
    """A uniform 1° per symbolic month projection against a fixed lunation radix."""

    radix: RudhyarProgressedNewMoonChart
    elapsed_months: float | Fraction
    wrapped_arc_deg: float
    lunation_longitude_deg: float
    positions: tuple[RudhyarDirectedPosition, ...]
    life_jd_ut1: float | Fraction | None = None
    next_new_moon: RudhyarLunationEvent | None = None
    time_key: ProgressionTimeKeyPolicy | None = None
    source: str = _PROGRESSED_SOURCE

    @property
    def arc_deg(self) -> float | Fraction:
        """Return the accumulated arc, before wrapping to one revolution."""
        return self.elapsed_months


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
        # Keep the requested endpoints and take interior samples on integer
        # days. Adding 1 to a fractional JD can round up across a spacing seam.
        right = min(float(floor(left) + 1), end)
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


def _exact_when_needed(value: Fraction) -> float | Fraction:
    """Represent exact inputs as floats when their values survive rounding."""
    rounded = float(value)
    return rounded if rounded == value else value


def _symbolic_epoch(natal: float, exact_age: Fraction, year_days: float) -> tuple[float | Fraction, float]:
    """Keep the age inside its exact search window when JD subtraction rounds."""
    age = _exact_when_needed(exact_age)
    if isinstance(age, Fraction):
        life_jd = _finite(Fraction(natal) + age * Fraction(year_days), "life JD UT1")
    else:
        life_jd = natal + age * year_days
    return age, life_jd


def _age_bounds(start_age_years: Real, end_age_years: Real) -> tuple[Fraction, Fraction]:
    start = _exact_number(start_age_years, "start age")
    end = _exact_number(end_age_years, "end age")
    if not 0 <= start <= end:
        raise ValueError("ages must satisfy 0 <= start age <= end age")
    return start, end


def _tropical_year_days(time_key: ProgressionTimeKeyPolicy) -> float:
    if not isinstance(time_key, ProgressionTimeKeyPolicy):
        raise ValueError("time_key must be a ProgressionTimeKeyPolicy")
    year_days = _finite(time_key.tropical_year_days, "tropical year days")
    if year_days <= 0:
        raise ValueError("tropical year days must be positive")
    return year_days


def _floor_epoch(epoch: Fraction, rounded: float) -> float:
    """Return the last representable Julian Day at or before an exact bound."""
    return nextafter(rounded, -inf) if rounded > epoch else rounded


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
    start_age, end_age = _age_bounds(start_age_years, end_age_years)
    year_days = _tropical_year_days(time_key)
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
    scan_end = _floor_epoch(end_epoch, end_jd)
    for target, lower, jd, (sun, moon) in _phase_crossings(
        float(floor(start_jd) - _CONTEXT_DAYS), scan_end, reader, _PHASE_TARGETS,
    ):
        age, life_jd = _symbolic_epoch(natal, Fraction(jd) - Fraction(natal), year_days)
        event = RudhyarLunationEvent(
            _PHASES[target // _PHASE_SPAN], target, jd, age,
            life_jd, sun, moon, _phase_residual(sun, moon, target), (lower, jd),
        )
        if target == 0 and jd <= start_epoch:
            preceding = event if jd < start_epoch else None
        if start_epoch <= jd < end_epoch:
            events.append(event)
    return RudhyarProgressedLunationCycle(
        natal, _exact_when_needed(start_age), _exact_when_needed(end_age),
        time_key, preceding, tuple(events),
    )


def rudhyar_converse_lunation_cycle(
    natal_jd_ut1: Real,
    start_age_years: Real,
    end_age_years: Real,
    *,
    phases: Sequence[RudhyarLunationPhase] = (RudhyarLunationPhase.NEW_MOON,),
    time_key: ProgressionTimeKeyPolicy = ProgressionTimeKeyPolicy(),
    reader: KernelReader | None = None,
) -> RudhyarConverseLunationCycle:
    """Find strictly prenatal phases in a half-open symbolic life-age interval.

    Each ephemeris day before birth represents a year of life. New Moons are
    the default. Phase labels continue to use forward astronomical motion.
    """
    natal = _finite(natal_jd_ut1, "natal JD UT1")
    start_age, end_age = _age_bounds(start_age_years, end_age_years)
    year_days = _tropical_year_days(time_key)
    if not isinstance(phases, Sequence):
        raise ValueError("phases must be a nonempty sequence of RudhyarLunationPhase")
    selected = tuple(phases)
    if not selected or any(not isinstance(phase, RudhyarLunationPhase) for phase in selected):
        raise ValueError("phases must be a nonempty sequence of RudhyarLunationPhase")
    if len(set(selected)) != len(selected):
        raise ValueError("phases must not contain duplicate phase selections")
    targets = tuple(index * _PHASE_SPAN for index, phase in enumerate(_PHASES) if phase in selected)

    # Reversing age [a, b) gives (natal - b, natal - a] in ephemeris time.
    natal_epoch = Fraction(natal)
    lower_epoch, upper_epoch = natal_epoch - end_age, natal_epoch - start_age
    first_jd = _finite(lower_epoch, "lower ephemeris epoch")
    last_jd = _finite(upper_epoch, "upper ephemeris epoch")
    if not (
        isfinite(natal + float(end_age) * year_days)
        and first_jd + 1.0 > first_jd and last_jd + 1.0 > last_jd
    ):
        raise ValueError("age range must map to finite progression epochs with day resolution")
    scan_start = _floor_epoch(lower_epoch, first_jd)
    scan_end = min(_floor_epoch(upper_epoch, last_jd), nextafter(natal, -inf))
    events = []
    if start_age < end_age and scan_start < scan_end:
        reader = get_reader() if reader is None else reader
        for target, lower, jd, (sun, moon) in _phase_crossings(scan_start, scan_end, reader, targets):
            age, life_jd = _symbolic_epoch(natal, natal_epoch - Fraction(jd), year_days)
            events.append(RudhyarLunationEvent(
                _PHASES[target // _PHASE_SPAN], target, jd, age,
                life_jd, sun, moon, _phase_residual(sun, moon, target), (lower, jd),
                direction="converse",
            ))
    return RudhyarConverseLunationCycle(
        natal, _exact_when_needed(start_age), _exact_when_needed(end_age),
        time_key, selected, tuple(reversed(events)),
    )


def _new_moon_receipt(event: RudhyarLunationEvent) -> tuple[float, float]:
    """Validate a direct event's fields and derive its angular error bound."""
    if not (
        isinstance(event, RudhyarLunationEvent)
        and event.direction == "direct"
        and event.phase is RudhyarLunationPhase.NEW_MOON
        and _exact_number(event.target_elongation_deg, "target elongation") == 0
        and _exact_number(event.age_years, "event age") >= 0
    ):
        raise ValueError("event must be a direct New Moon at or after birth")
    jd = _finite(event.ephemeris_jd_ut1, "ephemeris JD UT1")
    _finite(event.life_jd_ut1, "life JD UT1")
    if not isinstance(event.bracket_ut1, tuple) or len(event.bracket_ut1) != 2:
        raise ValueError("event must carry a two-epoch New Moon bracket")
    lower, upper = (_finite(epoch, "New Moon bracket epoch") for epoch in event.bracket_ut1)
    if not lower <= jd <= upper <= nextafter(lower, inf):
        raise ValueError("event epoch must lie in its exact or adjacent-float New Moon bracket")
    event_sun = _finite(event.sun_longitude_deg, "event Sun longitude")
    event_moon = _finite(event.moon_longitude_deg, "event Moon longitude")
    _finite(event.residual_deg, "event angular residual")
    if not (0.0 <= event_sun < 360.0 and 0.0 <= event_moon < 360.0):
        raise ValueError("event luminary longitudes must lie in [0, 360)")
    width = upper - lower
    if width:
        # SPK evaluates (JD - J2000) in binary64 days and then seconds.
        # Near JD zero both grids are coarser than consecutive UT1 floats.
        # An exact root (zero width) still requires zero angular separation.
        offset_days = jd - T0
        width = max(width, ulp(offset_days), ulp(offset_days * S_PER_DAY) / S_PER_DAY)
    return jd, width * _MAX_DAILY_ADVANCE + _ANGULAR_ROUNDOFF


def _check_new_moon_geometry(
    event: RudhyarLunationEvent, sun: float, moon: float, angular_bound: float, subject: str,
) -> None:
    """Check conjunction geometry and agreement with the event's receipt."""
    sun = _finite(sun, "Sun longitude")
    moon = _finite(moon, "Moon longitude")
    if not (0.0 <= sun < 360.0 and 0.0 <= moon < 360.0):
        raise ValueError(f"{subject} luminary longitudes must lie in [0, 360)")
    residual = _phase_residual(sun, moon, 0)
    if abs(residual) > angular_bound:
        raise ValueError(f"{subject} epoch does not contain a New Moon within the supplied bracket precision")
    if max(
        abs(sun - event.sun_longitude_deg),
        abs(moon - event.moon_longitude_deg),
        abs(residual - event.residual_deg),
    ) > _ANGULAR_ROUNDOFF:
        raise ValueError(f"event luminary positions or residual do not agree with the {subject}")


def _check_new_moon_chart(
    event: RudhyarLunationEvent, chart: ChartContext, jd: float, angular_bound: float,
) -> None:
    """Verify a located chart against the event it represents."""
    if chart.jd_ut != jd:
        raise ValueError("chart epoch must match its New Moon event epoch")
    _check_new_moon_geometry(
        event, chart.planets[Body.SUN].longitude, chart.planets[Body.MOON].longitude,
        angular_bound, "chart",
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
    jd, angular_bound = _new_moon_receipt(event)

    chart = create_chart(
        jd, _finite(latitude, "latitude"), _finite(longitude, "longitude"),
        house_system=house_system, reader=reader, policy=house_policy,
    )
    _check_new_moon_chart(event, chart, jd, angular_bound)
    return RudhyarProgressedNewMoonChart(event, chart)


def _wrapped_longitude(angle: Fraction) -> float:
    """Display a wrapped angle without rounding upward across 360°."""
    return min(float(angle % 360), nextafter(360.0, 0.0))


def _directed_position(
    body: str, radix: float, arc: Fraction, cusps: tuple[Fraction, ...],
) -> RudhyarDirectedPosition:
    """Assign the exact directed angle to the radix's half-open house arcs."""
    exact = (Fraction(radix) + arc) % 360
    rounded = _wrapped_longitude(exact)
    if rounded > exact and rounded in cusps:
        rounded = nextafter(rounded, -inf)
    house = next((
        index
        for index, (lower, upper) in enumerate(zip(cusps, cusps[1:] + cusps[:1]), 1)
        if (exact - lower) % 360 < (upper - lower) % 360
    ), None)
    return RudhyarDirectedPosition(body, radix, rounded, house)


def rudhyar_progressed_new_moon_directions(
    chart: RudhyarProgressedNewMoonChart, elapsed_months: Real,
) -> RudhyarProgressedNewMoonDirections:
    """Advance the chart's planets by 1° per elapsed symbolic month."""
    if not isinstance(chart, RudhyarProgressedNewMoonChart):
        raise ValueError("chart must be a RudhyarProgressedNewMoonChart")
    jd, angular_bound = _new_moon_receipt(chart.event)
    _check_new_moon_chart(chart.event, chart.chart, jd, angular_bound)
    months = _exact_number(elapsed_months, "elapsed symbolic months")
    if months < 0:
        raise ValueError("elapsed symbolic months must be nonnegative")
    arc = months % 360
    cusps = () if chart.chart.houses is None else tuple(map(Fraction, chart.chart.houses.cusps))
    positions = tuple(
        _directed_position(body, planet.longitude, arc, cusps)
        for body, planet in chart.chart.planets.items()
    )
    lunation_point = next(position.longitude_deg for position in positions if position.body == Body.SUN)
    return RudhyarProgressedNewMoonDirections(
        chart, _exact_when_needed(months), _wrapped_longitude(arc), lunation_point, positions,
    )


def rudhyar_progressed_new_moon_directions_at(
    chart: RudhyarProgressedNewMoonChart,
    cycle: RudhyarProgressedLunationCycle,
    life_jd_ut1: Real,
) -> RudhyarProgressedNewMoonDirections:
    """Direct a chart at a life JD within its opening and closing New Moons.

    The cycle must include the immediate next New Moon. Its time key defines
    twelve equal symbolic months per year.
    """
    if not isinstance(chart, RudhyarProgressedNewMoonChart):
        raise ValueError("chart must be a RudhyarProgressedNewMoonChart")
    if not isinstance(cycle, RudhyarProgressedLunationCycle):
        raise ValueError("cycle must be a forward RudhyarProgressedLunationCycle")
    life_jd = _exact_number(life_jd_ut1, "life JD UT1")
    year_days = _tropical_year_days(cycle.time_key)
    opening = chart.event
    if opening != cycle.preceding_new_moon and opening not in cycle.events:
        raise ValueError("cycle must contain the chart's opening New Moon")
    closing = min((
        event for event in cycle.events
        if event.phase is RudhyarLunationPhase.NEW_MOON and event.ephemeris_jd_ut1 > opening.ephemeris_jd_ut1
    ), key=lambda event: event.ephemeris_jd_ut1, default=None)
    if closing is None or closing.ephemeris_jd_ut1 - opening.ephemeris_jd_ut1 > _CONTEXT_DAYS:
        raise ValueError("cycle must contain the immediate next New Moon")
    _, angular_bound = _new_moon_receipt(closing)
    _check_new_moon_geometry(
        closing, closing.sun_longitude_deg, closing.moon_longitude_deg, angular_bound, "closing event",
    )
    for event in (opening, closing):
        exact_age = Fraction(event.ephemeris_jd_ut1) - Fraction(cycle.natal_jd_ut1)
        age, expected_life_jd = _symbolic_epoch(cycle.natal_jd_ut1, exact_age, year_days)
        if event.age_years != age or event.life_jd_ut1 != expected_life_jd:
            raise ValueError("the cycle's bounding New Moons must agree with its natal epoch and time key")
    if closing.life_jd_ut1 <= opening.life_jd_ut1:
        raise ValueError("the bounding New Moons must have distinct, increasing life epochs")
    if not opening.life_jd_ut1 <= life_jd < closing.life_jd_ut1:
        raise ValueError("life JD UT1 must lie in the chart's half-open New Moon cycle")

    months = 12 * (life_jd - Fraction(opening.life_jd_ut1)) / Fraction(year_days)
    return replace(
        rudhyar_progressed_new_moon_directions(chart, months),
        life_jd_ut1=_exact_when_needed(life_jd), next_new_moon=closing, time_key=cycle.time_key,
    )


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

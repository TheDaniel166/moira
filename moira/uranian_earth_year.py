"""Witte's local Earth Year return charts and solar displacement."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from math import inf, nextafter, remainder

from .constants import Body
from .planets import planet_at
from .spk_reader import KernelReader, get_reader
from .uranian_houses import UranianHouseFrame, _house_frame
from .uranian_pictures import UranianFactor, _CIRCLE, _degrees, _display_longitude, _rotate_factors
from .uranian_timing import (
    UranianEarthYearChart, _EARTH_YEAR_SOUTH_NODES, _factor_names, _first_direct_crossing_bracket,
    _layer_factors, _observed,
)

__all__ = [
    "UranianEarthYearActivation", "UranianEarthYearReturn", "UranianEarthYearLocalReturns",
    "uranian_earth_year_activation_from_geometry", "uranian_earth_year_activation", "uranian_earth_year_local_returns",
]

_CAPRICORN = Fraction(270)


@dataclass(frozen=True, slots=True)
class UranianEarthYearActivation:
    """Fixed annual factors and their reverse solar shift at one instant."""

    chart: UranianEarthYearChart
    target_jd_ut1: float
    transit_sun_deg: float
    solar_displacement_deg: float
    shifted_factors: tuple[UranianFactor, ...]
    transiting: tuple[UranianFactor, ...]


@dataclass(frozen=True, slots=True)
class UranianEarthYearReturn:
    """One direct return to the Meridian or its opposite fixed at ingress."""

    body: str
    target_longitude_deg: float
    jd_ut1: float
    lower_jd_ut1: float
    upper_jd_ut1: float
    residual_deg: float
    activation: UranianEarthYearActivation
    solar_wheel: UranianHouseFrame | None = None


@dataclass(frozen=True, slots=True)
class UranianEarthYearLocalReturns:
    """The local solar return and all lunar returns in one Earth Year."""

    chart: UranianEarthYearChart
    solar: UranianEarthYearReturn
    lunar: tuple[UranianEarthYearReturn, ...]


def _event_epoch(chart: UranianEarthYearChart, jd_ut1: float) -> float:
    if not isinstance(chart, UranianEarthYearChart):
        raise ValueError("an Earth Year chart is required")
    event = float(_degrees(jd_ut1, "event UT1 Julian date"))
    if not chart.start_jd_ut1 <= event < chart.end_jd_ut1:
        raise ValueError("the event must lie within the half-open Earth Year")
    return event


def uranian_earth_year_activation_from_geometry(
    chart: UranianEarthYearChart, target_jd_ut1: float, transit_sun_deg: float | Fraction, *,
    transiting: Iterable[UranianFactor] = (),
) -> UranianEarthYearActivation:
    """Shift the Earth Year factors by 270° minus the event Sun."""
    event = _event_epoch(chart, target_jd_ut1)
    sample = _degrees(transit_sun_deg, "event Sun") % _CIRCLE
    display_sun = _display_longitude(sample, _CIRCLE)
    solar_displacement = (sample - _CAPRICORN) % _CIRCLE if event != chart.start_jd_ut1 else Fraction()
    actual = tuple(transiting)
    if any(not isinstance(factor, UranianFactor) or factor.layer != "transiting" for factor in actual):
        raise ValueError("event positions must be transiting Uranian factors")
    names = {factor.name.casefold() for factor in actual}
    if len(names) != len(actual):
        raise ValueError("event positions require unique factor names")
    for factor in actual:
        if factor.name.casefold() == "sun" and factor.longitude_deg not in (sample, display_sun):
            raise ValueError("event Sun must agree with the transiting Sun factor")
    return UranianEarthYearActivation(
        chart, event, display_sun, _display_longitude(solar_displacement, _CIRCLE),
        _rotate_factors(chart.factors, -solar_displacement), actual,
    )


def _event_names(
    chart: UranianEarthYearChart, factors: Iterable[str] | None, *required: str,
) -> tuple[str, ...]:
    if factors is None:
        factors = (factor.name for factor in chart.factors if factor.name not in _EARTH_YEAR_SOUTH_NODES.values())
    names = _factor_names(factors)
    if {"MC", "ASC"}.intersection(names):
        raise ValueError("the Earth Year uses the ingress meridian and geocentric transit factors")
    return tuple(dict.fromkeys((*names, Body.SUN, *required)))


def _event_factors(
    chart: UranianEarthYearChart, jd: float, names: tuple[str, ...], reader: KernelReader,
) -> tuple[UranianFactor, ...]:
    positions = _observed(jd, (0.0, chart.longitude_deg), names, reader)
    selected = {name: positions[name] for name in names}
    for north, south in _EARTH_YEAR_SOUTH_NODES.items():
        if north in selected:
            selected[south] = _display_longitude(Fraction(selected[north]) + 180, _CIRCLE)
    return _layer_factors(selected, tuple(selected), "transiting")


def uranian_earth_year_activation(
    chart: UranianEarthYearChart, target_jd_ut1: float, *,
    factors: Iterable[str] | None = None, reader: KernelReader | None = None,
) -> UranianEarthYearActivation:
    """Calculate the shift and actual transit factors within this annual chart."""
    event = _event_epoch(chart, target_jd_ut1)
    names = _event_names(chart, factors)
    reader = reader if reader is not None else get_reader()
    actual = _event_factors(chart, event, names, reader)
    sun = next(factor.longitude_deg for factor in actual if factor.name == Body.SUN)
    return uranian_earth_year_activation_from_geometry(chart, event, sun, transiting=actual)


def _direct_returns(
    longitude: Callable[[float], float], target: float, start: float, end: float, *,
    include_closing_bracket: bool = False,
) -> Iterator[tuple[float, float]]:
    """Bracket direct luminary crossings and retain the first representable time."""
    def residual(jd: float) -> float:
        return remainder(longitude(jd) - target, 360.0)

    left = start
    prev = residual(left)
    if prev == 0:
        yield (left, left)
    elif 0 < prev < 90:
        before_start = nextafter(start, -inf)
        if -90 < residual(before_start) < 0:
            yield (before_start, start)
    while left < end:
        right = min(left + 1, end)
        current = residual(right)
        motion = remainder(current - prev, 360.0)
        if not 0 <= motion < 180:
            raise RuntimeError("Earth Year luminary motion exceeded the direct scan bound")
        if prev < 0 <= current:
            low, high = _first_direct_crossing_bracket(residual, left, right)
            if high < end or include_closing_bracket:
                yield (high, high) if residual(high) == 0 else (low, high)
        left, prev = right, current


def uranian_earth_year_local_returns(
    chart: UranianEarthYearChart, *, factors: Iterable[str] | None = None,
    reader: KernelReader | None = None,
) -> UranianEarthYearLocalReturns:
    """Find the solar IC return and all lunar MC returns at the ingress site.

    Roots use the year from its opening ingress inclusive to the next
    ingress exclusive. Each root retains actual ephemeris positions.
    A solar return proven to precede the closing ingress within the same
    floating-point bracket uses the last in-year epoch for its chart.
    """
    if not isinstance(chart, UranianEarthYearChart):
        raise ValueError("an Earth Year chart is required")
    start = _event_epoch(chart, chart.start_jd_ut1)
    end = float(_degrees(chart.end_jd_ut1, "closing ingress"))
    # Earth-year charts come from two consecutive Capricorn ingresses.
    if not 360 < end - start < 370:
        raise ValueError("local returns require one complete Earth Year")
    names = _event_names(chart, factors, Body.MOON)
    reader = reader if reader is not None else get_reader()

    @lru_cache(maxsize=2048)
    def longitude(body: str, jd: float) -> float:
        return planet_at(body, jd, reader=reader).longitude

    def returns(body: str, target: float) -> Iterator[UranianEarthYearReturn]:
        # The Sun reaches targets below Capricorn before ingress, even
        # when both crossings share the same pair of representable epochs.
        precedes_ingress = body == Body.SUN and target < _CAPRICORN
        for lower, upper in _direct_returns(
            lambda jd: longitude(body, jd), target, start, end, include_closing_bracket=precedes_ingress,
        ):
            if precedes_ingress and upper == start:
                continue
            epoch = lower if upper == end else upper
            actual = _event_factors(chart, epoch, names, reader)
            event_sun = next(factor.longitude_deg for factor in actual if factor.name == Body.SUN)
            activation = uranian_earth_year_activation_from_geometry(chart, epoch, event_sun, transiting=actual)
            solar_wheel = None
            if body == Body.SUN:
                positions = {factor.name: (factor.name, Fraction(factor.longitude_deg)) for factor in actual}
                positions[Body.SUN] = (Body.SUN, Fraction(target))
                solar_wheel = _house_frame("sun", Fraction(target), 4, positions)
            yield UranianEarthYearReturn(
                body, target, epoch, lower, upper, remainder(longitude(body, epoch) - target, 360.0),
                activation, solar_wheel,
            )

    solar = tuple(returns(Body.SUN, chart.local_ic_deg))
    if len(solar) != 1:
        raise RuntimeError("expected one crossing of the fixed Earth Year solar target")
    return UranianEarthYearLocalReturns(chart, solar[0], tuple(returns(Body.MOON, chart.local_mc_deg)))

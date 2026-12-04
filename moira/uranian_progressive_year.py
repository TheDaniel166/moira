"""Witte's December-ingress progressive year and Greenwich-noon index."""

from __future__ import annotations

from calendar import isleap
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from fractions import Fraction
from math import ceil, floor, inf, nextafter

from .constants import Body
from .houses import _local_angles_at
from .julian import calendar_from_jd, greenwich_mean_sidereal_time, julian_day
from .planets import planet_at
from .spk_reader import KernelReader, get_reader
from .uranian_houses import UranianHouseFrame, _house_frame, _meridian_cusps
from .uranian_lunar import UranianLunarProjection, _daily_longitude_projection, _life_year
from .uranian_pictures import UranianFactor, _degrees
from .uranian_timing import _december_capricorn_crossing, _factor_names, _layer_factors, _location, _observed

__all__ = [
    "UranianProgressiveYearChart", "UranianProgressiveYearMoment", "uranian_progressive_year_horoscope",
]

_YEAR = "https://astrax.de/pdf/37_Das%20progressive%20Jahreshoroskop_1924_AstrBlaetter_37-40.pdf#page=2"
_CLOCK = "https://astrax.de/pdf/24_Berechnung%20e%20Konstanten%20f%20Tage%20d%20progr%20Horoskops.pdf#page=3"
_DAILY = "https://astrax.de/pdf/33_Das%20Tageshoroskop_AstrBlaetter_1924_26-28.pdf#page=2"
_CAPRICORN = Fraction(270)


@dataclass(frozen=True, slots=True)
class UranianProgressiveYearMoment:
    """The progressed daily chart and real transits for an annual reference."""

    target_jd_ut1: float
    progressed_jd_ut1: float
    solar_arc_deg: float
    progressed_armc_deg: float
    progressed_mc_deg: float
    progressed_ascendant_deg: float
    solar_shortcut_mc_deg: float
    progressed: tuple[UranianFactor, ...]
    transiting: tuple[UranianFactor, ...]
    earth_wheel: UranianHouseFrame
    solar_wheel: UranianHouseFrame
    transit_meridian_wheel: UranianHouseFrame
    solar_projections: tuple[UranianLunarProjection, UranianLunarProjection]


@dataclass(frozen=True, slots=True)
class UranianProgressiveYearChart:
    """One December-to-December year with Witte's personal progression clock."""

    year: int
    start_jd_ut1: float
    end_jd_ut1: float
    natal_jd_ut1: float
    natal_location: tuple[float, float]
    natal_sun_deg: float
    natal_mc_deg: float
    sidereal_constant_deg: float
    opening: UranianProgressiveYearMoment
    greenwich_noon: UranianProgressiveYearMoment | None
    event: UranianProgressiveYearMoment | None
    sources: tuple[str, str, str] = (_YEAR, _CLOCK, _DAILY)


def _progressive_year_constant(natal: float) -> float:
    civil_noon = floor(natal + 0.5)
    previous = greenwich_mean_sidereal_time(civil_noon - 1)
    table_sum = previous + greenwich_mean_sidereal_time(civil_noon)
    if natal > civil_noon:
        # Witte's morning examples use the two noon columns as printed.
        # Over the afternoon interpolate to the next civil date's columns.
        next_noon = greenwich_mean_sidereal_time(civil_noon + 1)
        table_sum += ((next_noon - previous) % 360) * (2 * (natal - civil_noon))
    return (table_sum - greenwich_mean_sidereal_time(natal)) % 360


def _noon_clock(epoch: float, reference_year: int, constant: float) -> float:
    _, month, day, _ = calendar_from_jd(epoch)
    if (month, day) == (2, 29) and not isleap(reference_year):
        february = greenwich_mean_sidereal_time(julian_day(reference_year, 2, 28, 12))
        march = greenwich_mean_sidereal_time(julian_day(reference_year, 3, 1, 12))
        sidereal = february + ((march - february) % 360) / 2
    else:
        sidereal = greenwich_mean_sidereal_time(julian_day(reference_year, month, day, 12))
    return ((sidereal - constant) % 360) / 360


def _progressive_epoch(natal: float, target: float, fraction_after_noon: float, table_offset_days: int) -> float:
    if target == natal:
        return natal
    age, birthday, next_birthday = _life_year(natal, target)
    # One day per birthday year selects the ephemeris date. The index
    # supplies the clock; a named table birth noon can shift the date.
    estimate = natal + age + (target - birthday) / (next_birthday - birthday)
    noon = floor(estimate - fraction_after_noon + 0.5) + table_offset_days
    return max(natal, noon + fraction_after_noon)


def _first_capricorn_epoch(calendar_year: int, sun_longitude: Callable[[float], float]) -> float:
    crossing = _december_capricorn_crossing(calendar_year, sun_longitude)
    low, high = crossing.bracket_start_jd_ut, crossing.bracket_end_jd_ut
    # The generic solver may collapse the bracket at equality. Reopen its
    # lower side in case multiple representable epochs share that longitude.
    if low == high:
        low = nextafter(high, -inf)
        if sun_longitude(low) >= _CAPRICORN:
            low = crossing.search_start_jd_ut
    if not sun_longitude(low) < _CAPRICORN <= sun_longitude(high):
        raise ValueError(f"Cannot certify the December {calendar_year} Capricorn ingress bracket")
    while nextafter(low, inf) < high:
        middle = low + (high - low) / 2
        if sun_longitude(middle) < _CAPRICORN:
            low = middle
        else:
            high = middle
    return high


def _solar_shortcut_mc(natal_mc: float, natal_sun: float, solar_arc: float, transit_sun: float) -> float:
    return (natal_mc + solar_arc + transit_sun - natal_sun) % 360


def uranian_progressive_year_horoscope(
    natal_jd_ut1: float, year: int, latitude_deg: float, longitude_deg: float, *,
    target_jd_ut1: float | None = None, factors: Iterable[str] | None = None,
    birth_table_noon_jd_ut1: float | None = None, reader: KernelReader | None = None,
) -> UranianProgressiveYearChart:
    """Cast Witte's personal progressive year at the December Capricorn ingress.

    The year is named for the civil year after its opening ingress. Use
    Witte's Greenwich-noon sidereal constant on the natal-year calendar
    to get the progressed clock. The progressed local MC places the real
    transits in Meridian houses. The progressed positions retain Earth and
    Sun houses and the reciprocal solar projections of his daily chart.
    The original approximate solar MC is returned for comparison.
    A published birth-table noon can supply the ephemeris date convention
    for a historical replay while retaining the actual birth instant.
    """
    natal = float(_degrees(natal_jd_ut1, "natal UT1 Julian date"))
    birthplace = _location(latitude_deg, longitude_deg)
    natal_year = calendar_from_jd(natal)[0]
    if type(year) is not int or year <= natal_year:
        raise ValueError("Progressive Year must be an integer year after the birth year")
    target = None if target_jd_ut1 is None else float(_degrees(target_jd_ut1, "target UT1 Julian date"))
    table_offset_days = 0
    if birth_table_noon_jd_ut1 is not None:
        table_noon = float(_degrees(birth_table_noon_jd_ut1, "birth table noon"))
        if not table_noon.is_integer() or abs(table_noon - natal) >= 1:
            raise ValueError("Birth table noon must be a Greenwich noon less than one day from birth")
        table_offset_days = int(table_noon) - floor(natal + 0.5)
    names = tuple(dict.fromkeys((*_factor_names(factors), Body.SUN, Body.MOON)))
    reader = reader if reader is not None else get_reader()

    def sun_longitude(jd_ut1: float) -> float:
        return planet_at(Body.SUN, jd_ut1, reader=reader).longitude

    start = _first_capricorn_epoch(year - 1, sun_longitude)
    end = _first_capricorn_epoch(year, sun_longitude)
    if start < natal:
        raise ValueError("Progressive Year's opening ingress must be at or after the birth instant")
    if target is not None and not start <= target < end:
        raise ValueError("Target must be inside the half-open Progressive Year")

    natal_sun = sun_longitude(natal)
    natal_mc = _local_angles_at(natal, *birthplace).mc
    constant = _progressive_year_constant(natal)

    def epoch_for(real: float, fraction: float | None = None) -> float:
        clock = _noon_clock(real, natal_year, constant) if fraction is None else fraction
        return _progressive_epoch(natal, real, clock, table_offset_days)

    def moment(real: float, progressed_epoch: float) -> UranianProgressiveYearMoment:
        angles = _local_angles_at(progressed_epoch, *birthplace)
        progressed = _observed(progressed_epoch, birthplace, names, reader)
        transiting = _observed(real, birthplace, names, reader)
        # The fixed Earth wheel labels the certified boundary as 0 Capricorn.
        if real == start:
            transiting[Body.SUN] = float(_CAPRICORN)
        solar_arc = 0.0 if progressed_epoch == natal else (progressed[Body.SUN] - natal_sun) % 360
        sun = Fraction(progressed[Body.SUN])
        mc = Fraction(angles.mc)
        symbolic = {name: (name, Fraction(value)) for name, value in progressed.items()}
        actual = {name: (name, Fraction(value)) for name, value in transiting.items()}
        return UranianProgressiveYearMoment(
            real, progressed_epoch, solar_arc, angles.armc, angles.mc, angles.asc,
            _solar_shortcut_mc(natal_mc, natal_sun, solar_arc, transiting[Body.SUN]),
            _layer_factors(progressed, names, "progressed"),
            _layer_factors(transiting, names, "transiting"),
            _house_frame("earth", _CAPRICORN, 4, symbolic),
            _house_frame("sun", sun, 4, symbolic),
            _house_frame("meridian", mc, 10, actual, cusps=_meridian_cusps(mc, angles.obliquity)),
            (
                _daily_longitude_projection("sun_to_capricorn", _CAPRICORN - sun, _CAPRICORN, symbolic),
                _daily_longitude_projection("capricorn_to_sun", sun - _CAPRICORN, _CAPRICORN, symbolic),
            ),
        )

    opening = moment(start, epoch_for(start))
    noon_reference = None
    previous_clock = _noon_clock(ceil(start) - 1, natal_year, constant)
    for noon in range(ceil(start), ceil(end)):
        clock = _noon_clock(noon, natal_year, constant)
        if clock < previous_clock:
            # First real Greenwich noon after the index wraps to ephemeris noon.
            noon_reference = moment(float(noon), epoch_for(noon, 0.0))
            break
        previous_clock = clock
    event = None
    if target is not None:
        event = opening if target == start else moment(target, epoch_for(target))
    return UranianProgressiveYearChart(
        year, start, end, natal, birthplace, natal_sun, natal_mc, constant, opening, noon_reference, event,
    )

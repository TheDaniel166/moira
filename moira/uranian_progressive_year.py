"""Witte's December-ingress progressive year and Greenwich-noon index."""

from __future__ import annotations

from calendar import isleap
from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction
from math import ceil, floor

from .constants import Body
from .houses import _local_angles_at
from .julian import calendar_from_jd, greenwich_mean_sidereal_time, julian_day
from .planets import planet_at
from .spk_reader import KernelReader, get_reader
from .uranian_houses import UranianHouseFrame, _house_frame, _meridian_cusps
from .uranian_lunar import UranianLunarProjection, _daily_longitude_projection, _life_year
from .uranian_pictures import UranianFactor, _degrees
from .uranian_timing import _factor_names, _layer_factors, _location, _observed, uranian_earth_year_chart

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
    prior_noon = floor(natal)
    birth_sidereal_arc = (greenwich_mean_sidereal_time(natal) - greenwich_mean_sidereal_time(prior_noon)) % 360
    return (greenwich_mean_sidereal_time(prior_noon + 1) - birth_sidereal_arc) % 360


def _noon_clock(epoch: float, reference_year: int, constant: float) -> float:
    _, month, day, _ = calendar_from_jd(epoch)
    if (month, day) == (2, 29) and not isleap(reference_year):
        february = greenwich_mean_sidereal_time(julian_day(reference_year, 2, 28, 12))
        march = greenwich_mean_sidereal_time(julian_day(reference_year, 3, 1, 12))
        sidereal = february + ((march - february) % 360) / 2
    else:
        sidereal = greenwich_mean_sidereal_time(julian_day(reference_year, month, day, 12))
    return ((sidereal - constant) % 360) / 360


def _progressive_epoch(natal: float, target: float, fraction_after_noon: float) -> float:
    age, birthday, next_birthday = _life_year(natal, target)
    # The one-day-per-year estimate selects the ephemeris date. Witte's
    # Greenwich-noon index then supplies the clock on that date.
    estimate = natal + age + (target - birthday) / (next_birthday - birthday)
    return floor(estimate - fraction_after_noon + 0.5) + fraction_after_noon


def _solar_shortcut_mc(natal_mc: float, natal_sun: float, solar_arc: float, transit_sun: float) -> float:
    return (natal_mc + solar_arc + transit_sun - natal_sun) % 360


def uranian_progressive_year_horoscope(
    natal_jd_ut1: float, year: int, latitude_deg: float, longitude_deg: float, *,
    target_jd_ut1: float | None = None, factors: Iterable[str] | None = None, reader: KernelReader | None = None,
) -> UranianProgressiveYearChart:
    """Cast Witte's personal progressive year at the December Capricorn ingress.

    The year is named for the civil year after its opening ingress. Use
    Witte's Greenwich-noon sidereal constant on the natal-year calendar
    to get the progressed clock. The progressed local MC places the real
    transits in Meridian houses. The progressed positions retain Earth and
    Sun houses and the reciprocal solar projections of his daily chart.
    The original approximate solar MC is returned for comparison.
    """
    natal = float(_degrees(natal_jd_ut1, "natal UT1 Julian date"))
    birthplace = _location(latitude_deg, longitude_deg)
    natal_year = calendar_from_jd(natal)[0]
    if type(year) is not int or year <= natal_year:
        raise ValueError("Progressive Year must be an integer year after the birth year")
    target = None if target_jd_ut1 is None else float(_degrees(target_jd_ut1, "target UT1 Julian date"))
    names = tuple(dict.fromkeys((*_factor_names(factors), Body.SUN, Body.MOON)))
    reader = reader if reader is not None else get_reader()
    earth_year = uranian_earth_year_chart(year, birthplace[1], factors=(Body.SUN,), reader=reader)
    start, end = earth_year.start_jd_ut1, earth_year.end_jd_ut1
    if start < natal:
        raise ValueError("Progressive Year's opening ingress must be at or after the birth instant")
    if target is not None and not start <= target < end:
        raise ValueError("Target must be inside the half-open Progressive Year")

    natal_sun = planet_at(Body.SUN, natal, reader=reader).longitude
    natal_mc = _local_angles_at(natal, *birthplace).mc
    constant = _progressive_year_constant(natal)

    def moment(real: float, progressed_epoch: float) -> UranianProgressiveYearMoment:
        angles = _local_angles_at(progressed_epoch, *birthplace)
        progressed = _observed(progressed_epoch, birthplace, names, reader)
        transiting = _observed(real, birthplace, names, reader)
        # Own the opening on the exact ingress, as in the Earth Year wheel.
        if real == start:
            transiting[Body.SUN] = float(_CAPRICORN)
        solar_arc = (progressed[Body.SUN] - natal_sun) % 360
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

    opening = moment(start, _progressive_epoch(natal, start, _noon_clock(start, natal_year, constant)))
    noon_reference = None
    previous_clock = _noon_clock(ceil(start) - 1, natal_year, constant)
    for noon in range(ceil(start), ceil(end)):
        clock = _noon_clock(noon, natal_year, constant)
        if clock < previous_clock:
            # First real Greenwich noon after the index wraps to ephemeris noon.
            noon_reference = moment(float(noon), _progressive_epoch(natal, noon, 0.0))
            break
        previous_clock = clock
    event = None
    if target is not None:
        event = opening if target == start else moment(
            target, _progressive_epoch(natal, target, _noon_clock(target, natal_year, constant)),
        )
    return UranianProgressiveYearChart(
        year, start, end, natal, birthplace, natal_sun, natal_mc, constant, opening, noon_reference, event,
    )

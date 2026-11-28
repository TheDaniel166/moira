"""Abū Maʿshar's annual-revolution evidence with an Almagest reconstruction.

The profile applies Persian Nativities IV I.2, I.4, I.6–7 and II.3 to
two charts at the birthplace. It uses Alcabitius for their quadrant
cusps and keeps the profected sign, return ruler and natal overlay distinct.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from ._almagest import EPOCH_JD_UT1, MEAN_SOLAR_YEAR_DAYS, OBLIQUITY, almagest_chart_data
from .constants import HouseSystem, sign_of
from .dignities import DOMICILE, EXALTATION
from .houses import (
    HouseAngularity,
    HouseCusps,
    HousePolicy,
    assign_house,
    describe_angularity,
    house_of,
    houses_from_armc,
)
from .profections import DOMICILE_RULERS, annual_profection

__all__ = [
    "AbuMasharAnnualRevolution",
    "AnnualRevolutionChart",
    "AnnualRevolutionPlacement",
    "AnnualRevolutionProfection",
    "ReturnAscendantOverlay",
    "abu_mashar_annual_revolution",
]

_END_JD_UT1 = 5_373_484.5  # The start of proleptic Gregorian year 10000.


@dataclass(frozen=True, slots=True)
class AnnualRevolutionPlacement:
    """Almagest longitude, sign, quadrant house, and two sign dignities."""

    body: str
    longitude: float
    sign: str
    house: int | None
    in_domicile: bool
    in_exaltation: bool


@dataclass(frozen=True, slots=True)
class AnnualRevolutionChart:
    """One epoch and its historical longitudes and local house geometry."""

    jd_ut1: float
    mean_sun_longitude: float
    armc: float
    ascendant: float | None
    midheaven: float | None
    house_cusps: tuple[float, ...] | None
    house_unavailable_reason: str | None
    planets: tuple[AnnualRevolutionPlacement, ...]


@dataclass(frozen=True, slots=True)
class AnnualRevolutionProfection:
    """The counted annual sign and its domicile lord's placements."""

    house_from_natal_rising_sign: int
    sign: str
    lord_of_year: str
    natal_placement: AnnualRevolutionPlacement
    return_placement: AnnualRevolutionPlacement


@dataclass(frozen=True, slots=True)
class ReturnAscendantOverlay:
    """The natal quadrant house and angularity of the return Ascendant."""

    natal_house: int
    angularity: HouseAngularity


@dataclass(frozen=True, slots=True)
class AbuMasharAnnualRevolution:
    """Computed annual testimony, chart pair, and reconstruction policies."""

    ordinal: int
    year_of_life: int
    latitude: float
    longitude: float
    natal: AnnualRevolutionChart
    revolution: AnnualRevolutionChart
    profection: AnnualRevolutionProfection | None
    return_ascendant_ruler: str | None
    return_ascendant_overlay: ReturnAscendantOverlay | None
    policy: Literal["abu_mashar_almagest_v1"] = "abu_mashar_almagest_v1"
    table_model: Literal["ptolemy_almagest_longitude_v1"] = "ptolemy_almagest_longitude_v1"
    clock: Literal["almagest_mean_solar_circuit"] = "almagest_mean_solar_circuit"
    frame: Literal["almagest_geocentric_tropical"] = "almagest_geocentric_tropical"
    location_policy: Literal["birthplace"] = "birthplace"
    house_system: Literal["Alcabitius"] = "Alcabitius"
    mean_solar_year_days: float = MEAN_SOLAR_YEAR_DAYS
    obliquity: float = OBLIQUITY


def _figure(
    jd_ut1: float, latitude: float, longitude: float,
) -> tuple[AnnualRevolutionChart, HouseCusps | None]:
    mean_sun, armc, longitudes = almagest_chart_data(jd_ut1, longitude)
    reason = None
    try:
        cusps = houses_from_armc(armc, OBLIQUITY, latitude, HouseSystem.ALCABITIUS, policy=HousePolicy.strict())
    except ValueError as exc:
        cusps = None
        reason = str(exc)
    return _chart_from_positions(jd_ut1, mean_sun, armc, longitudes, cusps, reason), cusps


def _chart_from_positions(
    jd_ut1: float,
    mean_sun: float,
    armc: float,
    longitudes: dict[str, float],
    cusps: HouseCusps | None,
    reason: str | None = None,
) -> AnnualRevolutionChart:
    planets = []
    for body, longitude in longitudes.items():
        sign, _, _ = sign_of(longitude)
        planets.append(AnnualRevolutionPlacement(
            body, longitude, sign, house_of(longitude, cusps) if cusps is not None else None,
            sign in DOMICILE[body], sign in EXALTATION[body],
        ))
    return AnnualRevolutionChart(
        jd_ut1=jd_ut1,
        mean_sun_longitude=mean_sun,
        armc=armc,
        ascendant=cusps.asc if cusps is not None else None,
        midheaven=cusps.mc if cusps is not None else None,
        house_cusps=cusps.cusps if cusps is not None else None,
        house_unavailable_reason=reason,
        planets=tuple(planets),
    )


def _profection(
    ordinal: int, natal: AnnualRevolutionChart, revolution: AnnualRevolutionChart,
) -> AnnualRevolutionProfection | None:
    if natal.ascendant is None:
        return None
    annual = annual_profection(natal.ascendant, ordinal)
    lord = annual.lord_of_year
    return AnnualRevolutionProfection(
        annual.profected_house, annual.profected_sign, lord,
        next(planet for planet in natal.planets if planet.body == lord),
        next(planet for planet in revolution.planets if planet.body == lord),
    )


def _overlay(
    return_ascendant: float | None, natal_cusps: HouseCusps | None,
) -> ReturnAscendantOverlay | None:
    if return_ascendant is None or natal_cusps is None:
        return None
    angularity = describe_angularity(assign_house(return_ascendant, natal_cusps))
    return ReturnAscendantOverlay(angularity.house, angularity.category)


def abu_mashar_annual_revolution(
    birth_jd_ut1: float,
    ordinal: int,
    latitude: float,
    longitude: float,
) -> AbuMasharAnnualRevolution:
    """Compute the requested numbered annual revolution at the birthplace.

    Pass the birth time as a UT1 Julian day and the birthplace coordinates
    in degrees north and east. Ordinal 1 is the return that starts year 2
    of life. Both charts use the historical Almagest longitude model. The
    input and return must lie between that model's epoch and year 10000.
    If unique Alcabitius geometry is unavailable, the affected house
    results are absent and the chart reports the reason.
    """
    if type(ordinal) is not int or ordinal < 1:
        raise ValueError("ordinal must be a positive integer")
    if not EPOCH_JD_UT1 <= birth_jd_ut1 < _END_JD_UT1:
        raise ValueError("birth_jd_ut1 is outside the supported Almagest epoch range")
    if isinstance(latitude, bool) or not -90.0 <= latitude <= 90.0:
        raise ValueError("latitude must be in [-90, 90] degrees")
    if isinstance(longitude, bool) or not -180.0 <= longitude <= 180.0:
        raise ValueError("longitude must be in [-180, 180] degrees")
    if ordinal >= (_END_JD_UT1 - birth_jd_ut1) / MEAN_SOLAR_YEAR_DAYS:
        raise ValueError("return epoch is outside the supported Almagest epoch range")
    return_jd_ut1 = birth_jd_ut1 + ordinal * MEAN_SOLAR_YEAR_DAYS
    if return_jd_ut1 >= _END_JD_UT1:
        raise ValueError("return epoch is outside the supported Almagest epoch range")

    natal, natal_cusps = _figure(birth_jd_ut1, latitude, longitude)
    revolution, _ = _figure(return_jd_ut1, latitude, longitude)
    ruler = None
    if revolution.ascendant is not None:
        sign, _, _ = sign_of(revolution.ascendant)
        ruler = DOMICILE_RULERS[sign]
    return AbuMasharAnnualRevolution(
        ordinal=ordinal,
        year_of_life=ordinal + 1,
        latitude=latitude,
        longitude=longitude,
        natal=natal,
        revolution=revolution,
        profection=_profection(ordinal, natal, revolution),
        return_ascendant_ruler=ruler,
        return_ascendant_overlay=_overlay(revolution.ascendant, natal_cusps),
    )

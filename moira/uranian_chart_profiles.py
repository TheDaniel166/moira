"""Witte's differentiated and reciprocal natal chart calculations."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from fractions import Fraction
from typing import Literal

from .constants import Body
from .spk_reader import KernelReader, get_reader
from .uranian_pictures import UranianFactor, _CIRCLE, _degrees, _display_longitude, _rotate_factors, _signed_offset
from .uranian_timing import _factor_names, _layer_factors, _location, _observed
from .uranian_lunar import _life_year

__all__ = [
    "UranianDifferentiatedLayer", "UranianDifferentiatedChartProfile", "UranianBirthChart",
    "UranianComparisonRadix", "UranianComparisonContact", "UranianComparisonDirection",
    "UranianComparisonProfile", "uranian_differentiation_from_geometry", "uranian_differentiated_chart_profile",
    "uranian_comparison_from_geometry", "uranian_comparison_profile",
]

_DIFFERENTIATION = (
    "https://www.astrax.de/pdf/34_35_Die%20Differenzierung%20der%20Radixsonne%20und%20die%20des%20unteren%20Geburtsme.pdf#page=3",
    "https://www.astrax.de/pdf/35_Die%20Differenzierung%20der%20Planeten.pdf#page=3",
)
_COMPARISON = "https://www.astrax.de/pdf/10_Die%20Ereignisse%20mit%20anderen%20Menschen%20aus%20dem%20eigenen%20Radixhoroskop.pdf#page=3"
_CAPRICORN = Fraction(270)
_COMPARISON_ASPECTS = (0, 60, 90, 120, 180)
_MeridianMethod = Literal["solar_shortcut", "sidereal"]


def _natal_factors(factors: Iterable[UranianFactor]) -> tuple[UranianFactor, ...]:
    values = tuple(factors)
    if any(not isinstance(factor, UranianFactor) or factor.layer != "natal" for factor in values):
        raise ValueError("provide natal Uranian factors")
    keys = {factor.name.casefold() for factor in values}
    if len(keys) != len(values) or "sun" not in keys:
        raise ValueError("natal factors require one Sun and unique factor names")
    return values


def _sun(factors: tuple[UranianFactor, ...]) -> Fraction:
    return Fraction(next(f.longitude_deg for f in factors if f.name.casefold() == "sun"))


@dataclass(frozen=True, slots=True)
class UranianDifferentiatedLayer:
    """A named rotation of the source radix, in the same factor order."""

    name: Literal["forward", "reverse", "progressed_ic"]
    rotation_deg: float
    positions: tuple[UranianFactor, ...]


@dataclass(frozen=True, slots=True)
class UranianDifferentiatedChartProfile:
    """Witte's solar-arc rotations and progressed lunar reflection."""

    natal: tuple[UranianFactor, ...]
    progressed_sun_deg: float
    progressed_ic_deg: float
    progressed_moon_deg: float | None
    solar_arc_deg: float
    forward: UranianDifferentiatedLayer
    reverse: UranianDifferentiatedLayer
    progressed_ic: UranianDifferentiatedLayer
    lunar_reflection_deg: float | None
    meridian_method: _MeridianMethod | Literal["supplied"] = "supplied"
    progression_clock: Literal["supplied", "birthday_interpolation", "supplied_epoch"] = "supplied"
    natal_jd_ut1: float | None = None
    target_jd_ut1: float | None = None
    progressed_jd_ut1: float | None = None
    natal_location: tuple[float, float] | None = None
    transiting_sun_deg: float | None = None
    natal_ic_deg: float | None = None
    sources: tuple[str, str] = _DIFFERENTIATION


def uranian_differentiation_from_geometry(
    natal: Iterable[UranianFactor], *, progressed_sun_deg: float,
    progressed_ic_deg: float, progressed_moon_deg: float | None = None,
) -> UranianDifferentiatedChartProfile:
    """Apply the printed solar and progressed-IC rotations to a supplied radix."""
    radix = _natal_factors(natal)
    sun = _degrees(progressed_sun_deg, "progressed Sun") % _CIRCLE
    ic = _degrees(progressed_ic_deg, "progressed IC") % _CIRCLE
    moon = None if progressed_moon_deg is None else _degrees(progressed_moon_deg, "progressed Moon") % _CIRCLE
    arc = (sun - _sun(radix)) % _CIRCLE
    reference = sun - ic
    return UranianDifferentiatedChartProfile(
        radix, _display_longitude(sun, _CIRCLE), _display_longitude(ic, _CIRCLE),
        None if moon is None else _display_longitude(moon, _CIRCLE), _display_longitude(arc, _CIRCLE),
        UranianDifferentiatedLayer("forward", _display_longitude(arc, _CIRCLE), _rotate_factors(radix, arc)),
        UranianDifferentiatedLayer("reverse", _display_longitude(-arc, _CIRCLE), _rotate_factors(radix, -arc)),
        UranianDifferentiatedLayer("progressed_ic", _display_longitude(reference, _CIRCLE), _rotate_factors(radix, reference)),
        None if moon is None else _display_longitude(2 * sun - moon, _CIRCLE),
    )


def uranian_differentiated_chart_profile(
    natal_jd_ut1: float, target_jd_ut1: float, latitude_deg: float, longitude_deg: float, *,
    factors: Iterable[str] | None = None, meridian_method: _MeridianMethod = "solar_shortcut",
    progressed_jd_ut1: float | None = None, reader: KernelReader | None = None,
) -> UranianDifferentiatedChartProfile:
    """Calculate Witte's differentiated chart with a recorded UT1 clock and IC method.

    The default date key interpolates one day per birthday year. Supply a
    progressed epoch to replay a historical ephemeris directly.
    """
    natal = float(_degrees(natal_jd_ut1, "natal UT1 Julian date"))
    target = float(_degrees(target_jd_ut1, "event UT1 Julian date"))
    place = _location(latitude_deg, longitude_deg)
    if target < natal:
        raise ValueError("the event must be at or after birth")
    if meridian_method not in ("solar_shortcut", "sidereal"):
        raise ValueError("meridian method must be solar_shortcut or sidereal")
    if progressed_jd_ut1 is None:
        age, birthday, next_birthday = _life_year(natal, target)
        progressed = natal + age + (target - birthday) / (next_birthday - birthday)
        clock = "birthday_interpolation"
    else:
        progressed = float(_degrees(progressed_jd_ut1, "progressed UT1 Julian date"))
        if progressed < natal:
            raise ValueError("the progressed epoch must be at or after birth")
        clock = "supplied_epoch"

    names = tuple(dict.fromkeys((*_factor_names(factors), Body.SUN)))
    reader = reader if reader is not None else get_reader()
    birth = _observed(natal, place, tuple(dict.fromkeys((*names, "MC"))), reader)
    progressing = _observed(progressed, place, (Body.SUN, Body.MOON, "MC"), reader)
    event_sun = _observed(target, place, (Body.SUN,), reader)[Body.SUN]
    natal_ic = (Fraction(birth["MC"]) + 180) % _CIRCLE
    arc = Fraction(progressing[Body.SUN]) - Fraction(birth[Body.SUN])
    if meridian_method == "solar_shortcut":
        ic = natal_ic + arc + Fraction(event_sun) - Fraction(birth[Body.SUN])
    else:
        ic = Fraction(progressing["MC"]) + 180
    profile = uranian_differentiation_from_geometry(
        _layer_factors(birth, names, "natal"), progressed_sun_deg=progressing[Body.SUN],
        progressed_ic_deg=ic, progressed_moon_deg=progressing[Body.MOON],
    )
    return replace(
        profile, meridian_method=meridian_method, progression_clock=clock,
        natal_jd_ut1=natal, target_jd_ut1=target, progressed_jd_ut1=progressed,
        natal_location=place, transiting_sun_deg=event_sun, natal_ic_deg=_display_longitude(natal_ic, _CIRCLE),
    )


def _subject(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("chart subject must be a nonempty name")
    return value.strip()


@dataclass(frozen=True, slots=True)
class UranianBirthChart:
    """Subject identity, birth time, and site for a dated comparison."""

    subject: str
    jd_ut1: float
    latitude_deg: float
    longitude_deg: float

    def __post_init__(self) -> None:
        lat, lon = _location(self.latitude_deg, self.longitude_deg)
        object.__setattr__(self, "subject", _subject(self.subject))
        object.__setattr__(self, "jd_ut1", float(_degrees(self.jd_ut1, "birth UT1 Julian date")))
        object.__setattr__(self, "latitude_deg", lat)
        object.__setattr__(self, "longitude_deg", lon)


@dataclass(frozen=True, slots=True)
class UranianComparisonRadix:
    """Named subject and their supplied or calculated natal factors."""

    subject: str
    factors: tuple[UranianFactor, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "subject", _subject(self.subject))
        object.__setattr__(self, "factors", _natal_factors(self.factors))


@dataclass(frozen=True, slots=True)
class UranianComparisonContact:
    """An event factor's aspect to a rotated natal factor."""

    natal_subject: str
    transit: UranianFactor
    rotated_factor: UranianFactor
    aspect_deg: float
    signed_residual_deg: float


@dataclass(frozen=True, slots=True)
class UranianComparisonDirection:
    """One subject's radix expressed in the other subject's solar reference."""

    subject: str
    reference_subject: str
    reference_sun_deg: float
    rotation_deg: float
    positions: tuple[UranianFactor, ...]
    contacts: tuple[UranianComparisonContact, ...]


@dataclass(frozen=True, slots=True)
class UranianComparisonProfile:
    """Both Capricorn rotations, solar figures, and event geometry."""

    first: UranianComparisonRadix
    second: UranianComparisonRadix
    first_in_second: UranianComparisonDirection
    second_in_first: UranianComparisonDirection
    sun_sum_deg: float
    sun_midpoint_ends_deg: tuple[float, float]
    transits: tuple[UranianFactor, ...]
    aspect_degrees: tuple[float, ...]
    orb_deg: float
    births: tuple[UranianBirthChart, UranianBirthChart] | None = None
    event_jd_ut1: float | None = None
    event_location: tuple[float, float] | None = None
    source: str = _COMPARISON


def uranian_comparison_from_geometry(
    first: UranianComparisonRadix, second: UranianComparisonRadix, *,
    transits: Iterable[UranianFactor] = (), aspect_degrees: Iterable[float] = _COMPARISON_ASPECTS,
    orb_deg: float = 1.0,
) -> UranianComparisonProfile:
    """Rotate each radix into the other Sun's Capricorn reference."""
    if not isinstance(first, UranianComparisonRadix) or not isinstance(second, UranianComparisonRadix):
        raise ValueError("comparison requires two typed radices")
    if first.subject.casefold() == second.subject.casefold():
        raise ValueError("comparison subjects must be distinct")
    moving = tuple(transits)
    if any(not isinstance(f, UranianFactor) or f.layer != "transiting" for f in moving):
        raise ValueError("event factors must be transiting Uranian factors")
    if len({f.name.casefold() for f in moving}) != len(moving):
        raise ValueError("event factor names must be unique")
    aspects = tuple(dict.fromkeys(_degrees(angle, "comparison aspect") for angle in aspect_degrees))
    orb = _degrees(orb_deg, "comparison orb")
    if not aspects or any(not 0 <= angle <= 180 for angle in aspects) or not 0 <= orb <= 180:
        raise ValueError("comparison aspects and orb require values in [0°, 180°]")

    def direction(radix: UranianComparisonRadix, reference: UranianComparisonRadix) -> UranianComparisonDirection:
        sun = _sun(reference.factors)
        rotation = _CAPRICORN - sun
        positions = _rotate_factors(radix.factors, rotation)
        contacts = []
        for transit in moving:
            for factor, rotated in zip(radix.factors, positions, strict=True):
                separation = abs(_signed_offset(Fraction(transit.longitude_deg) - Fraction(factor.longitude_deg) - rotation, _CIRCLE))
                for aspect in aspects:
                    residual = separation - aspect
                    if abs(residual) <= orb:
                        contacts.append(UranianComparisonContact(radix.subject, transit, rotated, float(aspect), float(residual)))
        return UranianComparisonDirection(
            radix.subject, reference.subject, float(sun), _display_longitude(rotation, _CIRCLE),
            positions, tuple(contacts),
        )

    sun_sum = _sun(first.factors) + _sun(second.factors)
    midpoint = (sun_sum / 2) % 180
    return UranianComparisonProfile(
        first, second, direction(first, second), direction(second, first), _display_longitude(sun_sum, _CIRCLE),
        (_display_longitude(midpoint, _CIRCLE), _display_longitude(midpoint + 180, _CIRCLE)),
        moving, tuple(map(float, aspects)), float(orb),
    )


def uranian_comparison_profile(
    first: UranianBirthChart, second: UranianBirthChart, *, factors: Iterable[str] | None = None,
    event_jd_ut1: float | None = None, event_location: tuple[float, float] | None = None,
    transit_factors: Iterable[str] | None = None, aspect_degrees: Iterable[float] = _COMPARISON_ASPECTS,
    orb_deg: float = 1.0, reader: KernelReader | None = None,
) -> UranianComparisonProfile:
    """Cast both radices and optionally compare the same event against their rotations."""
    if not isinstance(first, UranianBirthChart) or not isinstance(second, UranianBirthChart):
        raise ValueError("comparison requires two typed birth charts")
    if first.subject.casefold() == second.subject.casefold():
        raise ValueError("comparison subjects must be distinct")
    if event_jd_ut1 is None and (event_location is not None or transit_factors is not None):
        raise ValueError("an event date is required for transit options")
    event = None if event_jd_ut1 is None else float(_degrees(event_jd_ut1, "event UT1 Julian date"))
    if event is not None and event < max(first.jd_ut1, second.jd_ut1):
        raise ValueError("the event must be at or after both births")
    place = None if event_location is None else _location(*event_location)
    names = tuple(dict.fromkeys((*_factor_names(factors), Body.SUN)))
    moving_names = _factor_names(transit_factors) if transit_factors is not None else names
    if event is not None and place is None:
        if transit_factors is not None and {"MC", "ASC"}.intersection(moving_names):
            raise ValueError("event location is required for angles")
        moving_names = tuple(name for name in moving_names if name not in ("MC", "ASC"))
    reader = reader if reader is not None else get_reader()

    def radix(chart: UranianBirthChart) -> UranianComparisonRadix:
        positions = _observed(chart.jd_ut1, (chart.latitude_deg, chart.longitude_deg), names, reader)
        return UranianComparisonRadix(chart.subject, _layer_factors(positions, names, "natal"))

    transits = () if event is None else _layer_factors(
        _observed(event, place or (0.0, 0.0), moving_names, reader), moving_names, "transiting",
    )
    profile = uranian_comparison_from_geometry(
        radix(first), radix(second), transits=transits, aspect_degrees=aspect_degrees, orb_deg=orb_deg,
    )
    return replace(profile, births=(first, second), event_jd_ut1=event, event_location=place)

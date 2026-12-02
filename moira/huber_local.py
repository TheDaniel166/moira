"""Huber Local Horoscope and Local Age Point for tropical Koch charts.

Bruno and Louise Huber, *Transformaciones* (API Ediciones España, 2004),
pp. 168–174, preserves the natal zodiac and aspects, changes the houses to
those of the destination, and runs the ordinary Age Point on those houses.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

from .chart import ChartContext
from .constants import Body, HouseSystem
from .geodetic import GeodeticLocation
from .geodetic_analysis import GeodeticHouseChart, geodetic_house_chart
from .houses import HousePolicy, house_of
from .huber import CYCLE_YEARS, AgePointPosition
from .huber_charts import _cusp_offsets, _koch_cusps, _longitude
from .huber_patterns import HuberAspectLink, _iter_aspect_links
from .lifeclock import LifeClockEvent, huber_lifeclock
from .obliquity import true_obliquity

__all__ = [
    "HuberLocalAgePoint", "HuberLocalHoroscope", "HuberLocalPlacement",
    "huber_local_age_point", "huber_local_horoscope",
]

_SOURCE = "https://neoastrologia.es/assets/biblioteca/Transformaciones-Huber.pdf"


@dataclass(frozen=True, slots=True)
class HuberLocalPlacement:
    """One shared tropical longitude and its natal and destination houses."""

    point: str
    zodiac_longitude_deg: float
    natal_house: int
    local_house: int


@dataclass(frozen=True, slots=True)
class HuberLocalHoroscope:
    """Natal and geodetic Koch frames with paired placements and shared aspects."""

    natal: ChartContext
    local: GeodeticHouseChart
    placements: tuple[HuberLocalPlacement, ...]
    aspects: tuple[HuberAspectLink, ...]
    source: str = _SOURCE + "#page=171"


@dataclass(frozen=True, slots=True)
class HuberLocalAgePoint:
    """Optional same-age positions and exact events over a shared age window."""

    natal: AgePointPosition | None
    local: AgePointPosition | None
    natal_events: tuple[LifeClockEvent, ...]
    local_events: tuple[LifeClockEvent, ...]
    start_age: float
    end_age: float
    birth_date: date | None
    date_basis: Literal["civil_birth_anniversaries"] | None
    source: str = _SOURCE + "#page=176"


def huber_local_horoscope(
    natal_chart: ChartContext, latitude: float, longitude: float,
) -> HuberLocalHoroscope:
    """Place a geocentric natal Koch chart in a site's Greenwich-anchored houses.

    Latitude and east longitude are in degrees. Both frames must be Koch
    without fallback. The destination meridian is its geographic longitude
    on the tropical zodiac. The natal epoch supplies the reference obliquity.
    Placements and aspects share the supplied natal planets and True North Node.
    """
    natal_houses = natal_chart.houses
    if natal_houses is None:
        raise ValueError("Huber Local Horoscope requires a natal Koch house frame")
    _cusp_offsets(_koch_cusps(natal_houses, "Huber Local Horoscope"), 1)
    local = geodetic_house_chart(
        GeodeticLocation(latitude, longitude),
        obliquity=true_obliquity(natal_chart.jd_tt), system=HouseSystem.KOCH,
        house_policy=HousePolicy.strict(), jd_ut1=natal_chart.jd_ut, jd_tt=natal_chart.jd_tt,
    )

    points = {
        name: _longitude(natal_chart.planets[name].longitude, name)
        for name in Body.ALL_PLANETS if name in natal_chart.planets
    }
    if Body.TRUE_NODE in natal_chart.nodes:
        points[Body.TRUE_NODE] = _longitude(natal_chart.nodes[Body.TRUE_NODE].longitude, "True North Node")
    placements = tuple(
        HuberLocalPlacement(point, degree, house_of(degree, natal_houses), house_of(degree, local.houses))
        for point, degree in points.items()
    )
    aspects = tuple(link for link in _iter_aspect_links(points) if link.state != "absent")
    return HuberLocalHoroscope(natal_chart, local, placements, aspects)


def huber_local_age_point(
    horoscope: HuberLocalHoroscope, age_years: float | None = None, *,
    start_age: float = 0.0, end_age: float = CYCLE_YEARS, birth_date: date | None = None,
) -> HuberLocalAgePoint:
    """Compare the ordinary Age Point in the natal and destination Koch frames.

    Both clocks begin at birth, from their respective Ascendants. Events use
    LifeClock's half-open age window and optional civil birth date. Set equal
    window bounds to query positions without returning timeline events.
    """
    natal_houses = horoscope.natal.houses
    if natal_houses is None:
        raise ValueError("Huber Local Age Point requires a natal Koch house frame")
    points = {placement.point: placement.zodiac_longitude_deg for placement in horoscope.placements}
    natal = huber_lifeclock(
        natal_houses, points, start_age=start_age, end_age=end_age, age_years=age_years, birth_date=birth_date,
    )
    local = huber_lifeclock(
        horoscope.local.houses, points, start_age=start_age, end_age=end_age, age_years=age_years, birth_date=birth_date,
    )
    return HuberLocalAgePoint(
        natal=natal.natal, local=local.natal,
        natal_events=tuple(event for event in natal.events if event.track == "natal"),
        local_events=tuple(event for event in local.events if event.track == "natal"),
        start_age=natal.start_age, end_age=natal.end_age, birth_date=natal.birth_date, date_basis=natal.date_basis,
    )

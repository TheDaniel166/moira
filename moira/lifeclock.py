"""LifeClock geometry from the Hubers' published Age Point methods.

Bruno and Louise Huber, *El reloj de la vida* (API Ediciones España, 2003),
pp. 25–27, 37–38, 65, 100–114, 340–342 and 391; *Astrología del Nodo
Lunar* (2002), pp. 174–177 and 273–277; *Transformaciones* (2004),
chapter 6 and plate 224A.
"""

from __future__ import annotations

import math
from bisect import bisect_right
from calendar import isleap
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, replace
from datetime import date, timedelta
from typing import Literal

from .constants import SIGNS, Body
from .coordinates import normalize_degrees
from .houses import HouseCusps
from .huber import (
    CYCLE_YEARS, PHI, PHI_COMPLEMENT, YEARS_PER_HOUSE, AgePointPosition,
    _age_point_in_house, age_point,
)
from .huber_charts import _cusp_offsets, _koch_cusps, _longitude

__all__ = [
    "LifeClockEvent", "LifeClockResult", "huber_lifeclock",
    "huber_nodal_age_point", "huber_temperament_age_point",
]

LIFECLOCK_MAX_SPAN_YEARS = 2 * CYCLE_YEARS
_HALF_CYCLE_YEARS = CYCLE_YEARS / 2
_HOUSE_DEGREES = 30.0
_NODAL_DEGREES_PER_YEAR = _HOUSE_DEGREES / YEARS_PER_HOUSE
_TEMPERAMENT_HOUSES = (1, 5, 9, 10, 2, 6, 7, 11, 3, 4, 8, 12)
_LIFECLOCK_SOURCES = (
    "https://www.astrologiaespecial.com/wp-content/uploads/2016/10/El_reloj_de_la_vida-Huber.pdf#page=24",
    "https://neoastrologia.es/wp-content/uploads/2021/11/Astrologia-del-Nodo-Lunar-Huber.pdf#page=175",
    "https://neoastrologia.es/assets/biblioteca/Transformaciones-Huber.pdf#page=228",
)
_Track = Literal["natal", "nodal", "temperament", "natal_nodal"]
_EventKind = Literal[
    "house_cusp", "balance_point", "low_point", "sign_ingress",
    "aspect", "crossing", "opposition",
]


@dataclass(frozen=True, slots=True)
class LifeClockEvent:
    """An exact contact or landmark in tropical ecliptic degrees and age years.

    Aspect phase is measured forward along the specified track from the
    conjunction. For a paired event, house and longitude refer to the natal
    Age Point, with a separate longitude for the Nodal Age Point.
    """

    age_years: float
    track: _Track
    kind: _EventKind
    longitude_deg: float
    house: int
    event_date: date | None = None
    target: str | None = None
    aspect_angle_deg: int | None = None
    phase_deg: int | None = None
    entered_sign: str | None = None
    nodal_longitude_deg: float | None = None
    crossing: Literal["K1", "K2"] | None = None


@dataclass(frozen=True, slots=True)
class LifeClockResult:
    """A chronological timeline and optional positions at a requested age."""

    start_age: float
    end_age: float
    natal: AgePointPosition | None
    nodal: AgePointPosition | None
    temperament: AgePointPosition | None
    true_north_node_deg: float | None
    birth_date: date | None
    events: tuple[LifeClockEvent, ...]
    date_basis: Literal["civil_birth_anniversaries"] | None
    sources: tuple[str, ...] = _LIFECLOCK_SOURCES


def _age(value: float) -> float:
    if not math.isfinite(value) or value < 0.0:
        raise ValueError("LifeClock age must be finite and non-negative")
    return value


def _clock_slot(age_years: float) -> tuple[int, int, float]:
    cycle, age_in_cycle = divmod(_age(age_years), CYCLE_YEARS)
    slot, years_into_house = divmod(age_in_cycle, YEARS_PER_HOUSE)
    return int(cycle) + 1, int(slot), years_into_house


def huber_nodal_age_point(age_years: float, true_north_node_deg: float) -> AgePointPosition:
    """Move retrograde from the natal True North Node at exactly 5° per year."""
    cycle, slot, years_into_house = _clock_slot(age_years)
    anchor = _longitude(true_north_node_deg, "natal True North Node")
    return _age_point_in_house(
        age_years, cycle, slot + 1, years_into_house,
        normalize_degrees(anchor - _HOUSE_DEGREES * slot), -_HOUSE_DEGREES,
    )


def _temperament_position(age_years: float, cusps: tuple[float, ...]) -> AgePointPosition:
    cycle, slot, years_into_house = _clock_slot(age_years)
    house = _TEMPERAMENT_HOUSES[slot]
    cusp = cusps[house - 1]
    width = normalize_degrees(cusps[house % 12] - cusp)
    return _age_point_in_house(age_years, cycle, house, years_into_house, cusp, width)


def huber_temperament_age_point(age_years: float, house_cusps: HouseCusps) -> AgePointPosition:
    """Traverse the published temperament spiral in six-year house visits."""
    cusps = _koch_cusps(house_cusps, "The Temperament Age Point")
    _cusp_offsets(cusps, 1)
    return _temperament_position(age_years, cusps)


def _invert(offset: float, boundaries: tuple[float, ...]) -> tuple[float, int]:
    index = bisect_right(boundaries, offset) - 1
    left, right = boundaries[index:index + 2]
    age = YEARS_PER_HOUSE * (index + (offset - left) / (right - left))
    # Preserve the opening-cusp convention if a value just below a cusp
    # rounds up to the age at that cusp.
    end_age = YEARS_PER_HOUSE * (index + 1)
    return min(age, math.nextafter(end_age, -math.inf)), index + 1


def _circle_events(
    track: Literal["natal", "nodal"], cusps: tuple[float, ...], direction: int,
    boundaries: tuple[float, ...], targets: Mapping[str, float],
) -> Iterator[LifeClockEvent]:
    origin = cusps[0]
    cusp_indices = {cusp: index for index, cusp in enumerate(cusps)}

    def age_at(longitude: float) -> tuple[float, int]:
        if longitude in cusp_indices:
            index = cusp_indices[longitude]
            return index * YEARS_PER_HOUSE, index + 1
        return _invert(normalize_degrees(direction * (longitude - origin)), boundaries)

    for index, cusp in enumerate(cusps):
        age = index * YEARS_PER_HOUSE
        left, right = boundaries[index:index + 2]
        yield LifeClockEvent(age, track, "house_cusp", cusp, index + 1)
        if track == "natal":
            for fraction, kind in ((PHI_COMPLEMENT, "balance_point"), (PHI, "low_point")):
                longitude = normalize_degrees(cusp + fraction * (right - left))
                yield LifeClockEvent(age + fraction * YEARS_PER_HOUSE, track, kind, longitude, index + 1)
        sign_longitude = index * _HOUSE_DEGREES
        sign = SIGNS[index if direction == 1 else (index - 1) % 12]
        age, house = age_at(sign_longitude)
        yield LifeClockEvent(age, track, "sign_ingress", sign_longitude, house, entered_sign=sign)

    for target, longitude in targets.items():
        for phase in range(0, 360, 30):
            contact = normalize_degrees(longitude + direction * phase)
            age, house = age_at(contact)
            yield LifeClockEvent(
                age, track, "aspect", contact, house, target=target,
                aspect_angle_deg=min(phase, 360 - phase), phase_deg=phase,
            )


def _nodal_pairs(
    house_cusps: HouseCusps, node: float, origin: float, boundaries: tuple[float, ...],
) -> Iterator[LifeClockEvent]:
    # In 36 years the natal point advances 180° and the nodal point retreats
    # 180°. Their relative displacement climbs 0–360° in six linear pieces.
    relative = tuple(offset + index * _HOUSE_DEGREES for index, offset in enumerate(boundaries[:6])) + (360.0,)
    for requested_angle, kind in ((0.0, "crossing"), (180.0, "opposition")):
        offset = normalize_degrees(node - origin + requested_angle)
        first_age, _ = _invert(offset, relative)
        second_age = min(first_age + _HALF_CYCLE_YEARS, math.nextafter(CYCLE_YEARS, -math.inf))
        for age, label in ((first_age, "K1"), (second_age, "K2")):
            natal = age_point(age, house_cusps)
            nodal = huber_nodal_age_point(age, node)
            yield LifeClockEvent(
                age, "natal_nodal", kind, natal.longitude, natal.house,
                nodal_longitude_deg=nodal.longitude, crossing=label if kind == "crossing" else None,
            )


def _anniversary(birth_date: date, age: int) -> date:
    year = birth_date.year + age
    month, day = birth_date.month, birth_date.day
    if (month, day) == (2, 29) and not isleap(year):
        month, day = 3, 1
    return date(year, month, day)


def _date_at_age(birth_date: date, age: float) -> date:
    whole_age = int(age)
    start = _anniversary(birth_date, whole_age)
    if age == whole_age:
        return start
    end = _anniversary(birth_date, whole_age + 1)
    return start + timedelta(days=int((age - whole_age) * (end - start).days))


def huber_lifeclock(
    house_cusps: HouseCusps,
    planet_longitudes: Mapping[str, float],
    *,
    start_age: float = 0.0,
    end_age: float = CYCLE_YEARS,
    age_years: float | None = None,
    birth_date: date | None = None,
) -> LifeClockResult:
    """Calculate exact events in the half-open age interval [start_age, end_age).

    Supply natal tropical planets and a Koch house frame without fallback.
    The `True Node` entry enables the nodal timeline and paired events.
    The optional civil birth date projects fractional ages between
    anniversaries. February 29 uses March 1 in non-leap years.
    """
    if _age(end_age) < _age(start_age):
        raise ValueError("end_age must be greater than or equal to start_age")
    if end_age - start_age > LIFECLOCK_MAX_SPAN_YEARS:
        raise ValueError(f"LifeClock span may not exceed {LIFECLOCK_MAX_SPAN_YEARS:g} years")
    if age_years is not None:
        _age(age_years)
    if birth_date is not None and math.ceil(end_age) > date.max.year - birth_date.year:
        raise ValueError("LifeClock date window exceeds the supported civil calendar")

    cusps = _koch_cusps(house_cusps, "LifeClock")
    boundaries = _cusp_offsets(cusps, 1)
    planets = {
        name: _longitude(planet_longitudes[name], name)
        for name in Body.ALL_PLANETS if name in planet_longitudes
    }
    node = (
        _longitude(planet_longitudes[Body.TRUE_NODE], "natal True North Node")
        if Body.TRUE_NODE in planet_longitudes else None
    )
    natal_targets = planets if node is None else {**planets, Body.TRUE_NODE: node}
    base_events = list(_circle_events("natal", cusps, 1, boundaries, natal_targets))
    base_events.extend(
        LifeClockEvent(slot * YEARS_PER_HOUSE, "temperament", "house_cusp", cusps[house - 1], house)
        for slot, house in enumerate(_TEMPERAMENT_HOUSES)
    )
    if node is not None:
        nodal_boundaries = tuple(_HOUSE_DEGREES * index for index in range(13))
        nodal_cusps = tuple(normalize_degrees(node - offset) for offset in nodal_boundaries[:-1])
        nodal_targets = {**planets, "North Node": cusps[0]}
        base_events.extend(_circle_events("nodal", nodal_cusps, -1, nodal_boundaries, nodal_targets))
        base_events.extend(_nodal_pairs(house_cusps, node, cusps[0], boundaries))

    events = []
    for cycle in range(int(start_age // CYCLE_YEARS), int(end_age // CYCLE_YEARS) + 1):
        cycle_start = cycle * CYCLE_YEARS
        for event in base_events:
            age = cycle_start + event.age_years
            # The subtraction is exact within the cycle. Round a lifted age
            # down if nearest rounding could move a contact across a cutoff.
            if age - cycle_start > event.age_years:
                age = math.nextafter(age, cycle_start)
            if start_age <= age < end_age:
                day = _date_at_age(birth_date, age) if birth_date is not None else None
                events.append(replace(event, age_years=age, event_date=day))
    events.sort(key=lambda event: (event.age_years, event.track, event.kind, event.target or ""))
    return LifeClockResult(
        start_age=start_age,
        end_age=end_age,
        natal=age_point(age_years, house_cusps) if age_years is not None else None,
        nodal=huber_nodal_age_point(age_years, node) if age_years is not None and node is not None else None,
        temperament=_temperament_position(age_years, cusps) if age_years is not None else None,
        true_north_node_deg=node,
        birth_date=birth_date,
        events=tuple(events),
        date_basis="civil_birth_anniversaries" if birth_date is not None else None,
    )

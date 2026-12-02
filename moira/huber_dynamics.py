"""Huber Dynamic Counting and Dynamic Quadrants for tropical Koch frames.

Bruno and Louise Huber, *Transformaciones* (API Ediciones España, 2004),
pp. 32–71 and 209–211, gives the dynamic quadrant construction and counting
totals. The counting arithmetic follows Beth Jerram's published English
Huber School worksheet based on Michael Huber's *Dynamische Auszählung*.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from .constants import SIGNS, Body
from .coordinates import normalize_degrees
from .houses import HouseCusps
from .huber import PHI, PHI_COMPLEMENT
from .huber_charts import _cusp_offsets, _exact_cusp_ring, _exact_house_arc, _koch_cusps, _longitude, _natal_house

__all__ = [
    "HuberCountingContribution", "HuberCountingTotals", "HuberDynamicCounting",
    "HuberDynamicQuadrants", "HuberQuadrant", "HuberQuadrantPosition",
    "HuberPartnerDynamicQuadrants", "HuberPartnerQuadrantPhase", "huber_partner_dynamic_quadrants",
    "huber_dynamic_counting", "huber_dynamic_quadrants",
]

_TRANSFORMACIONES = "https://neoastrologia.es/assets/biblioteca/Transformaciones-Huber.pdf"
_COUNTING_SOURCES = (
    _TRANSFORMACIONES + "#page=213",
    "https://astrologicalpsychology.org/wp-content/uploads/2023/12/c02f6-beth-jerram-chart-dynamics.pdf",
)
_QUADRANT_SOURCE = _TRANSFORMACIONES + "#page=37"
_PARTNER_QUADRANT_SOURCE = _TRANSFORMACIONES + "#page=71"
_BASE_POINTS = {
    Body.SUN: 12, Body.MOON: 12, Body.MERCURY: 8, Body.VENUS: 8, Body.MARS: 8,
    Body.JUPITER: 8, Body.SATURN: 12, Body.URANUS: 6, Body.NEPTUNE: 6,
    Body.PLUTO: 6, Body.TRUE_NODE: 4,
}
_COUNTING_ZONE_STARTS = (
    PHI / 3, 2 * PHI / 3, PHI + 2 / 30, PHI + PHI_COMPLEMENT / 3,
    PHI + 2 * PHI_COMPLEMENT / 3,
)
_ONE_HOUSE_DEGREE = Fraction(1, 30)
_QUADRANT_OPENING_HOUSES = (11, 2, 5, 8)
_QUADRANT_AXES = ("Ascendant", "IC", "Descendant", "Midheaven")
_QUADRANT_PHASES = (
    "doubt_and_criticism", "idea_formation", "deepening", "will_formation",
    "action", "expansion", "consolidation", "utilization", "preservation",
)


@dataclass(frozen=True, slots=True)
class HuberCountingContribution:
    """One point's sign and house scores, before total aggregation."""

    point: str
    zodiac_longitude_deg: float
    base_points: int
    sign: str
    sign_points: int
    ascendant_sign_bonus: int
    adjacent_sign: str | None
    adjacent_sign_points: int
    natal_house: int
    scoring_house: int
    house_zone: int
    house_points: int
    shadow_house: int | None


@dataclass(frozen=True, slots=True)
class HuberCountingTotals:
    """The total plus its distribution by the three crosses and four elements."""

    total: int
    cardinal: int
    fixed: int
    mutable: int
    fire: int
    earth: int
    air: int
    water: int


@dataclass(frozen=True, slots=True)
class HuberDynamicCounting:
    """The two tally rows, houses minus signs, and the strongest signed houses."""

    signs: HuberCountingTotals
    houses: HuberCountingTotals
    difference: HuberCountingTotals
    plus_houses: tuple[int, ...]
    minus_houses: tuple[int, ...]
    contributions: tuple[HuberCountingContribution, ...]
    sources: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class HuberQuadrant:
    """A dynamic quadrant bounded by the low points of two fixed houses."""

    number: int
    axis: str
    opening_fixed_house: int
    closing_fixed_house: int
    start_longitude_deg: float
    end_longitude_deg: float


@dataclass(frozen=True, slots=True)
class HuberQuadrantPosition:
    """A point's row, behavior phase and left-to-right position on the overlay."""

    point: str
    zodiac_longitude_deg: float
    natal_house: int
    degree_in_house: float
    quadrant: int
    phase: int
    phase_name: str
    sequence_degree: float
    closed_circuit: bool


@dataclass(frozen=True, slots=True)
class HuberDynamicQuadrants:
    """Four dynamic quadrants and one continuous sequence in 0–90 house degrees."""

    quadrants: tuple[HuberQuadrant, ...]
    sequence: tuple[HuberQuadrantPosition, ...]
    source: str


@dataclass(frozen=True, slots=True)
class HuberPartnerQuadrantPhase:
    """Occupancy of one phase in both sequences on the common 90-degree axis."""

    phase: int
    phase_name: str
    first_positions: tuple[HuberQuadrantPosition, ...]
    second_positions: tuple[HuberQuadrantPosition, ...]

    @property
    def occupancy(self) -> Literal["both", "first_only", "second_only", "empty"]:
        """Identify shared occupancy, a one-sided gap, or a shared gap."""
        if self.first_positions:
            return "both" if self.second_positions else "first_only"
        return "second_only" if self.second_positions else "empty"


@dataclass(frozen=True, slots=True)
class HuberPartnerDynamicQuadrants:
    """Two complete Dynamic Quadrants results and their nine aligned phases."""

    first: HuberDynamicQuadrants
    second: HuberDynamicQuadrants
    phases: tuple[HuberPartnerQuadrantPhase, ...]
    source: str = _PARTNER_QUADRANT_SOURCE


def _dynamics_geometry(
    house_cusps: HouseCusps, longitudes: Mapping[str, float], method: str,
) -> tuple[tuple[float, ...], dict[str, float]]:
    cusps = _koch_cusps(house_cusps, method)
    _cusp_offsets(cusps, 1)
    points = {point: _longitude(longitudes[point], point) for point in _BASE_POINTS if point in longitudes}
    if not points:
        raise ValueError(f"{method} requires a natal planet or True North Node")
    return cusps, points


def _house_widths(cusps: tuple[float, ...]) -> tuple[float, ...]:
    return tuple(normalize_degrees(end - start) for start, end in zip(cusps, (*cusps[1:], cusps[0])))


def _tally(points: list[int]) -> HuberCountingTotals:
    return HuberCountingTotals(
        sum(points),
        *(sum(points[index::3]) for index in range(3)),
        *(sum(points[index::4]) for index in range(4)),
    )


def _strongest_houses(difference: HuberCountingTotals, direction: int) -> tuple[int, ...]:
    crosses = tuple(direction * value for value in (difference.cardinal, difference.fixed, difference.mutable))
    elements = tuple(direction * value for value in (difference.fire, difference.earth, difference.air, difference.water))
    strongest_cross, strongest_element = max(crosses), max(elements)
    if min(strongest_cross, strongest_element) < 5:
        return ()
    return tuple(
        index + 1 for index in range(12)
        if crosses[index % 3] == strongest_cross and elements[index % 4] == strongest_element
    )


def huber_dynamic_counting(
    house_cusps: HouseCusps, planet_longitudes: Mapping[str, float],
) -> HuberDynamicCounting:
    """Tally the supplied natal planets and optional True North Node by sign and Koch house."""
    cusps, points = _dynamics_geometry(house_cusps, planet_longitudes, "Huber Dynamic Counting")
    widths = _house_widths(cusps)
    exact_cusps, cusp_order = _exact_cusp_ring(house_cusps.cusps)
    asc_sign = int(normalize_degrees(house_cusps.asc) // 30)
    asc_sign_count = sum(int(longitude // 30) == asc_sign for longitude in points.values())
    ascendant_sign_bonus = 5 if asc_sign_count == 1 else 3
    sign_scores = [0] * 12
    house_scores = [0] * 12
    rows = []

    for point, longitude in points.items():
        base = _BASE_POINTS[point]
        sign_number, degree = divmod(longitude, 30.0)
        sign = int(sign_number)
        sign_points = base
        if 7 <= degree <= 18:
            sign_points += 3
        elif degree <= 2 or degree >= 27:
            sign_points -= 3
        adjacent_sign = None
        adjacent_points = 0
        if degree <= 1 or degree >= 29:
            adjacent_sign = (sign + (-1 if degree <= 1 else 1)) % 12
            adjacent_points = max(1, sign_points // 2)
            sign_scores[adjacent_sign] += adjacent_points
        bonus = ascendant_sign_bonus if sign == asc_sign else 0
        sign_points += bonus
        sign_scores[sign] += sign_points

        exact_longitude = Fraction(planet_longitudes[point]) % 360
        natal_house = _natal_house(exact_longitude, cusp_order)
        house = natal_house
        offset, width = _exact_house_arc(exact_longitude, exact_cusps, house)
        if 30 * offset >= 29 * width:
            house = (house + 1) % 12
            zone = 1
        else:
            cusp, width_deg = cusps[house], widths[house]
            zone = 1 + sum(
                _reaches_landmark(longitude, cusp, normalize_degrees(cusp + width_deg * start))
                for start in _COUNTING_ZONE_STARTS
            )
        house_points = base
        if zone in (1, 6):
            cusp_house = house if zone == 1 else (house + 1) % 12
            house_points += 5 if cusp_house % 3 == 0 else 3
        elif zone in (3, 4):
            house_points -= 3
        shadow_house = (house + 1) % 12 if zone >= 4 else None
        house_scores[house] += house_points
        if shadow_house is not None:
            house_scores[shadow_house] += house_points
        rows.append(HuberCountingContribution(
            point, longitude, base, SIGNS[sign], sign_points, bonus,
            SIGNS[adjacent_sign] if adjacent_sign is not None else None, adjacent_points,
            natal_house + 1, house + 1, zone, house_points,
            shadow_house + 1 if shadow_house is not None else None,
        ))

    difference = _tally([house - sign for house, sign in zip(house_scores, sign_scores)])
    return HuberDynamicCounting(
        _tally(sign_scores), _tally(house_scores), difference, _strongest_houses(difference, 1),
        _strongest_houses(difference, -1), tuple(rows), _COUNTING_SOURCES,
    )


def _reaches_landmark(longitude: float, cusp: float, landmark: float) -> bool:
    if landmark < cusp:
        return landmark <= longitude < cusp
    return longitude >= landmark or longitude < cusp


def huber_dynamic_quadrants(
    house_cusps: HouseCusps, planet_longitudes: Mapping[str, float],
) -> HuberDynamicQuadrants:
    """Overlay four low-point-bounded Koch quadrants in equalized house degrees."""
    cusps, points = _dynamics_geometry(house_cusps, planet_longitudes, "Huber Dynamic Quadrants")
    widths = _house_widths(cusps)
    exact_cusps, cusp_order = _exact_cusp_ring(house_cusps.cusps)
    balance_points = tuple(normalize_degrees(cusp + PHI_COMPLEMENT * width) for cusp, width in zip(cusps, widths))
    low_points = tuple(normalize_degrees(cusp + PHI * width) for cusp, width in zip(cusps, widths))
    closing_houses = (*_QUADRANT_OPENING_HOUSES[1:], _QUADRANT_OPENING_HOUSES[0])
    quadrants = tuple(
        HuberQuadrant(number, axis, opening, closing, low_points[opening - 1], low_points[closing - 1])
        for number, (axis, opening, closing) in enumerate(zip(_QUADRANT_AXES, _QUADRANT_OPENING_HOUSES, closing_houses), 1)
    )

    sequence = []
    for point, longitude in points.items():
        exact_longitude = Fraction(planet_longitudes[point]) % 360
        house = _natal_house(exact_longitude, cusp_order)
        cusp, width = cusps[house], widths[house]
        offset, exact_width = _exact_house_arc(exact_longitude, exact_cusps, house)
        fraction = offset / exact_width
        house_degree = min(float(30 * fraction), math.nextafter(30.0, 0.0))
        quarter, kind = divmod(house, 3)
        at_or_past_low = _reaches_landmark(longitude, cusp, low_points[house])
        at_or_past_balance = _reaches_landmark(longitude, cusp, balance_points[house])
        segment = 2 if at_or_past_low else int(at_or_past_balance)
        phase = ((5, 6, 7), (8, 9, 1), (2, 3, 4))[kind][segment]
        closed_circuit = False
        if kind == 1:
            from_low = 30 * math.remainder(longitude - low_points[house], 360.0) / width
            before = fraction - _ONE_HOUSE_DEGREE
            after = fraction + _ONE_HOUSE_DEGREE
            # x(x + 1) is increasing on this interval and equals 1 at the Low Point.
            closed_circuit = before * (before + 1) < 1 < after * (after + 1)
            if at_or_past_low:
                sequence_degree = max(0.0, from_low)
            else:
                sequence_degree = min(90 + from_low, math.nextafter(90.0, 0.0))
        else:
            sequence_degree = 30 * (PHI_COMPLEMENT + (1 if kind == 0 else 0)) + house_degree
        if kind == 2 or (kind == 1 and at_or_past_low):
            quarter = (quarter + 1) % 4
        sequence.append(HuberQuadrantPosition(
            point, longitude, house + 1, house_degree, quarter + 1, phase,
            _QUADRANT_PHASES[phase - 1], sequence_degree, closed_circuit,
        ))
    sequence.sort(key=lambda position: position.sequence_degree)
    return HuberDynamicQuadrants(quadrants, tuple(sequence), _QUADRANT_SOURCE)


def huber_partner_dynamic_quadrants(
    first_house_cusps: HouseCusps, first_planet_longitudes: Mapping[str, float],
    second_house_cusps: HouseCusps, second_planet_longitudes: Mapping[str, float],
) -> HuberPartnerDynamicQuadrants:
    """Put both Koch sequences on the published nine-phase comparison form.

    Phase occupancy is across all four rows. Each position keeps its row and
    coordinate, and a closed-circuit point is counted once in its actual phase.
    Its closed-circuit flag records its participation at both ends of the cycle.
    """
    first = huber_dynamic_quadrants(first_house_cusps, first_planet_longitudes)
    second = huber_dynamic_quadrants(second_house_cusps, second_planet_longitudes)
    phases = tuple(
        HuberPartnerQuadrantPhase(
            phase, name,
            tuple(position for position in first.sequence if position.phase == phase),
            tuple(position for position in second.sequence if position.phase == phase),
        )
        for phase, name in enumerate(_QUADRANT_PHASES, 1)
    )
    return HuberPartnerDynamicQuadrants(first, second, phases)

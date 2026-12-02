"""Published controls and boundary fixtures for the Huber dynamic methods."""

from dataclasses import astuple, replace
from datetime import datetime, timezone
from fractions import Fraction
from math import inf, nextafter, sqrt

import pytest

from moira import (
    Body, HouseSystem, huber_dynamic_counting, huber_dynamic_quadrants, huber_partner_dynamic_quadrants,
)
from moira.houses import HouseCusps


def _koch(first_six):
    cusps = first_six + tuple((cusp + 180) % 360 for cusp in first_six)
    return HouseCusps(system=HouseSystem.KOCH, cusps=cusps, asc=cusps[0], mc=cusps[9], armc=0)


def _longitude(sign, degrees, minutes, seconds):
    return 30 * sign + degrees + minutes / 60 + seconds / 3600


@pytest.fixture
def equal_koch():
    return _koch((0, 30, 60, 90, 120, 150))


def test_dynamic_counting_reproduces_subject_c_worksheet():
    # Jerram, figures 4.4 and 4.7 and the completed worksheet. Use the
    # degrees, minutes and seconds from the printed Subject C chart.
    cusp_data = ((3, 20, 49, 49), (4, 11, 54, 35), (5, 2, 19, 18),
                 (5, 22, 49, 20), (7, 21, 39, 19), (8, 26, 34, 57))
    point_data = {
        Body.SUN: (11, 21, 49, 2), Body.MOON: (6, 19, 24, 38), Body.MERCURY: (11, 16, 49, 21),
        Body.VENUS: (10, 24, 20, 54), Body.MARS: (2, 22, 22, 34), Body.JUPITER: (4, 18, 33, 22),
        Body.SATURN: (2, 20, 5, 23), Body.URANUS: (2, 5, 11, 38), Body.NEPTUNE: (6, 3, 11, 8),
        Body.PLUTO: (4, 6, 41, 56), Body.TRUE_NODE: (4, 5, 47, 32),
    }
    houses = _koch(tuple(_longitude(*cusp) for cusp in cusp_data))
    result = huber_dynamic_counting(houses, {name: _longitude(*data) for name, data in point_data.items()})
    assert astuple(result.signs) == (93, 18, 26, 49, 18, 0, 52, 23)
    assert astuple(result.houses) == (143, 49, 49, 45, 29, 37, 29, 48)
    assert astuple(result.difference) == (50, 31, 23, -4, 11, 37, -23, 25)
    assert (result.plus_houses, result.minus_houses) == ((10,), ())
    by_point = {row.point: row for row in result.contributions}
    neptune = by_point[Body.NEPTUNE]
    assert (neptune.scoring_house, neptune.house_zone, neptune.house_points) == (4, 1, 11)
    mars = by_point[Body.MARS]
    assert (mars.scoring_house, mars.house_zone, mars.shadow_house, mars.house_points) == (11, 6, 12, 11)


@pytest.mark.parametrize(("degree", "points", "adjacent"), [
    (0, 9, "Pisces"), (1, 9, "Pisces"), (1.01, 9, None), (2, 9, None),
    (2.01, 12, None), (7, 15, None), (18, 15, None), (18.01, 12, None),
    (27, 9, None), (29, 9, "Taurus"),
])
def test_counting_sign_thresholds_and_ascendant_bonus(equal_koch, degree, points, adjacent):
    result = huber_dynamic_counting(equal_koch, {Body.SUN: degree})
    row, = result.contributions
    assert (row.sign_points, row.ascendant_sign_bonus) == (points + 5, 5)
    assert (row.adjacent_sign, row.adjacent_sign_points) == (adjacent, 4 if adjacent else 0)
    assert result.signs.total == result.signs.cardinal + result.signs.fixed + result.signs.mutable
    assert result.signs.total == result.signs.fire + result.signs.earth + result.signs.air + result.signs.water


def test_counting_multiple_ascendant_sign_points_and_node_cusp(equal_koch):
    result = huber_dynamic_counting(equal_koch, {Body.MERCURY: 0, Body.TRUE_NODE: 29})
    mercury, node = result.contributions
    assert (mercury.ascendant_sign_bonus, node.ascendant_sign_bonus) == (3, 3)
    assert (mercury.sign_points, mercury.adjacent_sign_points) == (8, 2)
    assert (node.sign_points, node.adjacent_sign_points) == (4, 1)


@pytest.mark.parametrize(("longitude", "house", "zone", "points", "shadow"), [
    (0, 1, 1, 17, None), (7, 1, 2, 12, None), (13, 1, 3, 9, None),
    (21, 1, 4, 9, 2), (25, 1, 5, 12, 2), (28, 1, 6, 15, 2), (29, 2, 1, 15, None),
    (nextafter(359, -inf), 12, 6, 17, 1), (359, 1, 1, 17, None),
])
def test_counting_house_scoring_zones(equal_koch, longitude, house, zone, points, shadow):
    result = huber_dynamic_counting(equal_koch, {Body.SUN: longitude})
    row, = result.contributions
    assert (row.scoring_house, row.house_zone, row.house_points, row.shadow_house) == (house, zone, points, shadow)
    assert result.houses.total == points * (2 if shadow else 1)


@pytest.mark.parametrize(("cusps", "cutoff"), [
    ((350, 7, 60, 90, 118, 145), Fraction(193, 30)),
    ((350, 20, 60, 90, 118, 145), Fraction(19)),
    ((320, 350, 20, 50, 80, 110), Fraction(-11)),
])
def test_counting_cusp_extension_uses_the_exact_wrapped_cutoff(cusps, cutoff):
    frame = _koch(cusps)
    nearest = float(cutoff)
    for longitude in (nextafter(nearest, -inf), nearest, nextafter(nearest, inf)):
        counting = huber_dynamic_counting(frame, {Body.SUN: longitude})
        row, = counting.contributions
        assert row.natal_house == 1
        if Fraction(longitude) >= cutoff:
            assert (row.scoring_house, row.house_zone, row.shadow_house, counting.houses.total) == (2, 1, None, 15)
        else:
            assert (row.scoring_house, row.house_zone, row.shadow_house, counting.houses.total) == (1, 6, 2, 30)


@pytest.mark.parametrize(("longitude", "closed_circuit"), [
    (nextafter(308.0328157299975, -inf), False), (308.0328157299975, True),
    (nextafter(309.6328157299975, -inf), True), (309.6328157299975, False),
])
def test_quadrants_closed_circuit_uses_both_unrounded_cutoffs(longitude, closed_circuit):
    # The limits are 294 + 24*(sqrt(5)-1)/2 ± 24/30.
    frame = _koch((269, 294, 318, 345, 14, 47))
    position, = huber_dynamic_quadrants(frame, {Body.SUN: longitude}).sequence
    assert position.natal_house == 2
    assert position.closed_circuit is closed_circuit


def test_quadrants_closed_circuit_keeps_precision_of_negative_longitudes():
    frame = _koch((304, 329, 20, 47, 76, 109))
    # The lower limit is (329 + 51*(sqrt(5)-1)/2) - 360 - 51/30.
    inside = -1.1802665737553626
    for longitude, expected in ((nextafter(inside, -inf), False), (inside, True)):
        position, = huber_dynamic_quadrants(frame, {Body.SUN: longitude}).sequence
        assert position.natal_house == 2
        assert position.closed_circuit is expected


def test_dynamic_quadrants_use_all_nine_phases_and_open_at_low_points(equal_koch):
    phi = (sqrt(5) - 1) / 2
    low = 30 + 30 * phi
    points = dict(zip(Body.ALL_PLANETS, (low, 330, 342, 349, 0, 12, 19, 30, 42, nextafter(low, -inf))))
    result = huber_dynamic_quadrants(equal_koch, points)
    assert [(q.opening_fixed_house, q.closing_fixed_house) for q in result.quadrants] == [
        (11, 2), (2, 5), (5, 8), (8, 11),
    ]
    assert [row.phase for row in result.sequence] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 9]
    assert [row.quadrant for row in result.sequence] == [2, 1, 1, 1, 1, 1, 1, 1, 1, 1]
    first, *_, last = result.sequence
    assert (first.sequence_degree, last.sequence_degree) == (0, nextafter(90, 0))
    assert first.closed_circuit and last.closed_circuit
    assert sum(row.closed_circuit for row in result.sequence) == 2


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_dynamic_quadrants_replay_the_hubers_example_two(moira_engine):
    # Transformaciones pp. 63–65. Example 2 uses Bamberg civil time (CET).
    birth = datetime(1924, 5, 10, 2, 15, tzinfo=timezone.utc)
    cusps = moira_engine.houses(birth, 49.8988, 10.9028, HouseSystem.KOCH)
    result = moira_engine.huber_dynamic_quadrants(cusps, moira_engine.chart(birth).longitudes())
    assert tuple((row.point, row.quadrant, row.phase) for row in result.sequence) == (
        (Body.NEPTUNE, 3, 1), (Body.TRUE_NODE, 3, 2), (Body.JUPITER, 4, 2), (Body.URANUS, 1, 4),
        (Body.VENUS, 2, 5), (Body.PLUTO, 2, 6), (Body.SATURN, 3, 6), (Body.MERCURY, 1, 8),
        (Body.MOON, 2, 8), (Body.SUN, 1, 8), (Body.MARS, 4, 9),
    )


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_dynamic_quadrants_replay_the_hubers_example_three(moira_engine):
    # Transformaciones pp. 66–67. Example 3 uses Zurich civil time (CET).
    birth = datetime(1955, 8, 9, 16, 17, tzinfo=timezone.utc)
    cusps = moira_engine.houses(birth, 47.3769, 8.5417, HouseSystem.KOCH)
    result = moira_engine.huber_dynamic_quadrants(cusps, moira_engine.chart(birth).longitudes())
    by_point = {row.point: row for row in result.sequence}
    assert tuple(row.point for row in result.sequence) == (
        Body.PLUTO, Body.TRUE_NODE, Body.NEPTUNE, Body.MOON, Body.SATURN, Body.URANUS,
        Body.VENUS, Body.JUPITER, Body.SUN, Body.MARS, Body.MERCURY,
    )
    assert by_point[Body.PLUTO].closed_circuit
    assert by_point[Body.PLUTO].quadrant == 4
    assert [by_point[point].phase for point in (Body.TRUE_NODE, Body.NEPTUNE, Body.MOON)] == [4, 4, 4]
    assert [by_point[point].quadrant for point in (Body.TRUE_NODE, Body.NEPTUNE, Body.MOON)] == [1, 4, 2]
    assert [by_point[point].phase for point in (Body.SATURN, Body.URANUS)] == [7, 7]


@pytest.mark.parametrize("calculation", [huber_dynamic_counting, huber_dynamic_quadrants])
def test_dynamics_validate_frame_and_include_only_huber_points(equal_koch, calculation):
    with pytest.raises(ValueError, match="Koch house frame without fallback"):
        calculation(replace(equal_koch, system=HouseSystem.PLACIDUS), {Body.SUN: 0})
    with pytest.raises(ValueError, match="Midheaven"):
        calculation(replace(equal_koch, mc=275), {Body.SUN: 0})
    with pytest.raises(ValueError, match="natal planet or True North Node"):
        calculation(equal_koch, {Body.MEAN_NODE: 17, Body.CHIRON: 30})
    with pytest.raises(ValueError, match="Sun must be finite"):
        calculation(equal_koch, {Body.SUN: float("nan")})
    reference = calculation(equal_koch, {Body.TRUE_NODE: 42})
    assert reference == calculation(equal_koch, {Body.TRUE_NODE: 42, Body.MEAN_NODE: 44, Body.CHIRON: 17})


def test_partner_quadrants_reproduce_the_printed_comparison(equal_koch):
    # Transformaciones pp. 70–71. Use representative degrees inside the
    # nine cells read from the printed worksheets, which omit birthplaces.
    first = {
        Body.URANUS: 64, Body.MOON: 66, Body.MARS: 68, Body.NEPTUNE: 167,
        Body.JUPITER: 205, Body.MERCURY: 116, Body.TRUE_NODE: 29,
        Body.PLUTO: 121, Body.VENUS: 124, Body.SATURN: 127, Body.SUN: 130,
    }
    second = {
        Body.SUN: 164, Body.VENUS: 167, Body.URANUS: 84, Body.MERCURY: 177,
        Body.JUPITER: 272, Body.MOON: 94, Body.MARS: 17, Body.PLUTO: 287,
        Body.SATURN: 116, Body.TRUE_NODE: 213, Body.NEPTUNE: 123,
    }
    result = huber_partner_dynamic_quadrants(equal_koch, first, equal_koch, second)
    assert [phase.phase for phase in result.phases] == list(range(1, 10))
    assert [phase.occupancy for phase in result.phases] == [
        "empty", "first_only", "both", "second_only", "second_only", "second_only", "both", "both", "empty",
    ]
    assert [position.point for position in result.phases[1].first_positions] == [Body.URANUS, Body.MOON, Body.MARS]
    assert [position.point for position in result.phases[3].second_positions] == [Body.URANUS, Body.MERCURY]
    assert [position.point for position in result.phases[4].second_positions] == [Body.JUPITER, Body.MOON]
    assert result.first == huber_dynamic_quadrants(equal_koch, first)
    assert result.second == huber_dynamic_quadrants(equal_koch, second)


def test_partner_quadrants_preserve_closed_circuit_positions_and_side_order(equal_koch):
    low = 30 + 15 * (sqrt(5) - 1)
    first = {Body.SUN: low - 0.5}
    second = {Body.MOON: low + 0.5}
    result = huber_partner_dynamic_quadrants(equal_koch, first, equal_koch, second)
    reverse = huber_partner_dynamic_quadrants(equal_koch, second, equal_koch, first)
    first_position, = result.phases[-1].first_positions
    second_position, = result.phases[0].second_positions
    assert first_position.closed_circuit and second_position.closed_circuit
    assert (result.phases[-1].occupancy, result.phases[0].occupancy) == ("first_only", "second_only")
    for original, swapped in zip(result.phases, reverse.phases, strict=True):
        assert (original.first_positions, original.second_positions) == (swapped.second_positions, swapped.first_positions)

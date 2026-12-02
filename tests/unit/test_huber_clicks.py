"""Original examples and contact boundaries for Huber Click Horoscopes."""

from dataclasses import replace
from datetime import datetime, timezone
from math import inf, nextafter

import pytest

from moira import Body, HouseSystem, huber_click_horoscope
from moira.houses import HouseCusps


def _koch(first_six=(0, 30, 60, 90, 120, 150)):
    cusps = first_six + tuple((cusp + 180) % 360 for cusp in first_six)
    return HouseCusps(system=HouseSystem.KOCH, cusps=cusps, asc=cusps[0], mc=cusps[9], armc=0)


def _contacts(chart):
    return {(row.first_point, row.second_point, row.angle_deg) for row in chart.contacts}


def test_house_click_uses_each_subjects_fraction_through_their_own_koch_house():
    first = _koch((350, 32, 55, 85, 115, 145))
    second = _koch((40, 70, 100, 130, 160, 190))
    result = huber_click_horoscope(first, {Body.SUN: 11}, second, {Body.VENUS: 55})
    assert result.first_chart.positions[0].chart_degree == result.second_chart.positions[0].chart_degree == 15
    (click,) = result.contacts
    assert (click.first_point, click.second_point, click.angle_deg, click.orb_deg) == (Body.SUN, Body.VENUS, 0, 0)
    assert click.state == "full"


@pytest.mark.parametrize(("longitude", "angle", "state"), [
    (6, 0, "full"), (9, 0, "one_way"), (9.00001, 0, None),
    (174, 180, "full"), (171, 180, "one_way"), (170.99999, 180, None),
    (120, 0, None),
])
def test_click_primary_aspects_keep_independent_orbs_and_direction(longitude, angle, state):
    frame = _koch()
    first, second = {Body.SUN: 0}, {Body.MARS: longitude}
    forward = huber_click_horoscope(frame, first, frame, second)
    reverse = huber_click_horoscope(frame, second, frame, first)
    if state is None:
        assert forward.contacts == reverse.contacts == ()
        return
    (click,) = forward.contacts
    (swapped,) = reverse.contacts
    assert (click.angle_deg, click.state) == (angle, state)
    assert (click.first_limit_deg, click.second_limit_deg) == (9, 6)
    assert (swapped.first_limit_deg, swapped.second_limit_deg) == (6, 9)
    assert click.separation_deg == swapped.separation_deg
    assert click.one_way_from == ("first" if state == "one_way" else None)
    assert swapped.one_way_from == ("second" if state == "one_way" else None)


def test_clicks_wrap_at_the_ascendant_and_node_receives_the_planet_limit():
    frame = _koch()
    result = huber_click_horoscope(
        frame, {Body.SUN: 359, Body.TRUE_NODE: 7},
        frame, {Body.MARS: 90, Body.TRUE_NODE: 7},
    )
    (click,) = result.contacts
    assert (click.first_point, click.second_point, click.angle_deg, click.orb_deg) == (Body.SUN, Body.TRUE_NODE, 0, 8)
    assert (click.first_limit_deg, click.second_limit_deg) == (9, None)
    assert click.state == "full"


@pytest.mark.parametrize(("longitude", "angle", "expected"), [
    (nextafter(9.0, -inf), 0, True), (9.0, 0, True), (nextafter(9.0, inf), 0, False),
    (nextafter(189.0, -inf), 180, True), (189.0, 180, True), (nextafter(189.0, inf), 180, False),
])
def test_clicks_compare_unrounded_house_projections_at_the_closed_limit(longitude, angle, expected):
    # Multiplying the 5° natal gap by 30/25 gives 6° exactly.
    frame = _koch((0, 25, 70, 96, 125, 155))
    result = huber_click_horoscope(frame, {Body.MARS: 4}, frame, {Body.SATURN: longitude})
    if expected:
        click, = result.contacts
        assert (click.angle_deg, click.state, click.one_way_from) == (angle, "full", None)
        if longitude in (9.0, 189.0):
            assert click.orb_deg == 6.0
    else:
        assert result.contacts == ()


@pytest.mark.parametrize(("longitude", "state", "side"), [
    (10.0, "full", None), (nextafter(10.0, inf), "one_way", "first"),
])
def test_clicks_preserve_the_narrower_endpoint_limit(longitude, state, side):
    frame = _koch((0, 18, 70, 96, 125, 155))
    click, = huber_click_horoscope(frame, {Body.SUN: 7}, frame, {Body.NEPTUNE: longitude}).contacts
    assert (click.state, click.one_way_from) == (state, side)


@pytest.mark.parametrize("mode", ["house_house", "moon_node_moon_node"])
def test_click_limit_keeps_precision_of_negative_longitudes(mode):
    frame = _koch()
    first = {Body.MARS: 1.0, Body.TRUE_NODE: 120.0}
    for longitude, expected in ((-5.0, True), (nextafter(-5.0, -inf), False)):
        second = {Body.SATURN: longitude, Body.TRUE_NODE: 120.0}
        result = huber_click_horoscope(frame, first, frame, second, mode=mode)
        assert ((Body.MARS, Body.SATURN, 0) in _contacts(result)) is expected


@pytest.mark.parametrize(("mode", "kinds", "expected"), [
    ("house_house", ("house", "house"), (Body.SUN, Body.MARS, 0)),
    ("moon_node_moon_node", ("moon_node", "moon_node"), (Body.SUN, Body.VENUS, 0)),
    ("house_moon_node", ("house", "moon_node"), (Body.SUN, Body.MERCURY, 0)),
    ("moon_node_house", ("moon_node", "house"), (Body.SUN, Body.VENUS, 0)),
])
def test_partner_modes_select_the_layer_for_each_subject(mode, kinds, expected):
    first = _koch()
    second = _koch((40, 70, 100, 130, 160, 190))
    a = {Body.SUN: 20, Body.TRUE_NODE: 130}
    b = {Body.VENUS: 150, Body.MERCURY: 240, Body.MARS: 60, Body.TRUE_NODE: 260}
    result = huber_click_horoscope(first, a, second, b, mode=mode)
    assert (result.first_chart.kind, result.second_chart.kind) == kinds
    assert expected in _contacts(result)
    for chart in (result.first_chart, result.second_chart):
        if chart.kind == "moon_node":
            node = chart.positions[-1]
            assert (node.point, node.source_point) == ("North Node", "Ascendant")


def test_individual_click_keeps_two_copies_of_the_same_body_in_different_layers():
    chart = huber_click_horoscope(_koch(), {Body.SUN: 20, Body.TRUE_NODE: 40}, mode="individual")
    assert (chart.first_chart.kind, chart.second_chart.kind) == ("house", "moon_node")
    assert (Body.SUN, Body.SUN, 0) in _contacts(chart)
    assert chart.sources[0].endswith("#page=291")


def test_click_modes_validate_chart_requirements():
    frame = _koch()
    points = {Body.SUN: 0, Body.MEAN_NODE: 5}
    with pytest.raises(ValueError, match="Partner Click modes require a second natal chart"):
        huber_click_horoscope(frame, points)
    with pytest.raises(ValueError, match="Individual Click mode takes one natal chart"):
        huber_click_horoscope(frame, points, frame, points, mode="individual")
    with pytest.raises(ValueError, match="first Moon Node layer requires a natal True North Node"):
        huber_click_horoscope(frame, points, frame, points, mode="moon_node_house")
    with pytest.raises(ValueError, match="second Moon Node layer requires a natal True North Node"):
        huber_click_horoscope(frame, points, frame, points, mode="house_moon_node")
    malformed = replace(frame, mc=268)
    with pytest.raises(ValueError, match="tenth Koch cusp must be the natal Midheaven"):
        huber_click_horoscope(frame, points, malformed, points, mode="house_moon_node")


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_huber_seminar_partner_clicks_and_printed_individual_click(moira_engine):
    # Louise Huber, 2005 API seminar pp. 211–217, uses her and Bruno's charts.
    # Transformaciones pp. 285–287 prints Bruno's individual comparison.
    louise = datetime(1924, 5, 10, 2, 15, tzinfo=timezone.utc)
    bruno = datetime(1930, 11, 29, 11, 55, tzinfo=timezone.utc)
    left = moira_engine.houses(louise, 49.8988, 10.9028, HouseSystem.KOCH)
    right = moira_engine.houses(bruno, 47.3769, 8.5417, HouseSystem.KOCH)
    left_points = moira_engine.chart(louise).longitudes()
    right_points = moira_engine.chart(bruno).longitudes()
    expected = {
        "house_house": {(Body.MOON, Body.SATURN, 180), (Body.SATURN, Body.MOON, 180)},
        "moon_node_moon_node": {
            (Body.SUN, Body.SATURN, 0), (Body.MOON, Body.MOON, 0),
            (Body.SATURN, Body.MERCURY, 180), (Body.PLUTO, Body.NEPTUNE, 180),
        },
        "house_moon_node": {(Body.MARS, Body.SUN, 180)},
        "moon_node_house": {(Body.NEPTUNE, Body.MOON, 0), (Body.MARS, Body.MOON, 180), (Body.JUPITER, Body.VENUS, 0)},
    }
    for mode, printed in expected.items():
        result = moira_engine.huber_click_horoscope(left, left_points, right, right_points, mode=mode)
        assert printed <= _contacts(result)
    individual = moira_engine.huber_click_horoscope(right, right_points, mode="individual")
    assert {pair for pair in _contacts(individual) if pair[2] == 180} == {(Body.SATURN, Body.MERCURY, 180)}

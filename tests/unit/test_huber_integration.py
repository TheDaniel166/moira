"""Check the Integration Chart against the published Zürich plate and orb limits."""

from dataclasses import replace
from datetime import datetime, timezone
from math import inf, nextafter

import pytest

from moira import Body, HouseSystem, HuberIntegrationChart, huber_click_horoscope, huber_integration_chart
from moira.coordinates import angular_distance
from moira.houses import HouseCusps


@pytest.fixture
def koch_frame():
    return HouseCusps(system=HouseSystem.KOCH, cusps=tuple(range(0, 360, 30)), asc=0, mc=270, armc=270)


def _links(chart):
    return {(link.body1, link.body2, link.angle_deg): link for link in chart.aspects}


@pytest.mark.parametrize(("longitude", "state", "direction"), [
    (256.0, "full", None),
    (nextafter(256.0, -inf), "one_way", Body.MOON),
    (254.0, "one_way", Body.MOON),
    (nextafter(254.0, -inf), None, None),
])
def test_integration_uses_exact_planet_specific_limits(koch_frame, longitude, state, direction):
    chart = huber_integration_chart(koch_frame, {Body.MOON: 10, Body.SATURN: longitude, Body.TRUE_NODE: 0})
    square = _links(chart).get((Body.MOON, Body.SATURN, 90))
    if state is None:
        assert square is None
    else:
        assert (square.state, square.one_way_from) == (state, direction)
        assert (square.body1_limit_deg, square.body2_limit_deg) == (6, 4)
        assert square.orb_deg == 260 - longitude


def test_integration_keeps_clicks_and_limits_secondary_aspects_to_the_focus(koch_frame):
    points = {Body.SUN: 10, Body.MERCURY: 10, Body.MARS: 256, Body.SATURN: 256, Body.PLUTO: 350, Body.TRUE_NODE: 0}
    chart = huber_integration_chart(koch_frame, points)
    click = huber_click_horoscope(koch_frame, points, mode="individual")
    assert (chart.house_chart, chart.moon_node_chart) == (click.first_chart, click.second_chart)

    links = _links(chart)
    assert (Body.MERCURY, Body.PLUTO, 0) in links
    for first, second in ((Body.MERCURY, Body.SATURN), (Body.SUN, Body.MARS), (Body.MERCURY, Body.MARS)):
        assert (first, second, 90) not in links
    assert (Body.SUN, Body.SATURN, 90) in links
    assert not any(link.body1 == Body.TRUE_NODE and link.body2 == "North Node" for link in chart.aspects)

    assert {key for key in links if key[2] in (0, 180)} == {
        (contact.first_point, contact.second_point, contact.angle_deg) for contact in click.contacts
    }
    for contact in click.contacts:
        link = links[contact.first_point, contact.second_point, contact.angle_deg]
        assert (link.orb_deg, link.state) == (contact.orb_deg, contact.state)
        assert (link.body1_limit_deg, link.body2_limit_deg) == (contact.first_limit_deg, contact.second_limit_deg)
        expected_direction = {"first": contact.first_point, "second": contact.second_point, None: None}
        assert link.one_way_from == expected_direction[contact.one_way_from]


def test_integration_requires_a_koch_frame_and_numeric_true_node(koch_frame):
    with pytest.raises(ValueError, match="natal True North Node"):
        huber_integration_chart(koch_frame, {Body.MEAN_NODE: 0})
    for point in (Body.TRUE_NODE, Body.SUN):
        with pytest.raises(ValueError, match="finite number in degrees"):
            huber_integration_chart(koch_frame, {Body.TRUE_NODE: 0, point: True})
    with pytest.raises(ValueError, match="Koch house frame without fallback"):
        huber_integration_chart(replace(koch_frame, system=HouseSystem.PLACIDUS), {Body.TRUE_NODE: 0})


@pytest.mark.parametrize(("anchor", "cusp", "opening_degree"), [
    (120.0, 120.0, 0),
    (120.0, 30.0, 90),
    (0.0, 0.0, 0),
])
def test_integration_preserves_both_sides_of_the_reversed_nodal_cusp(koch_frame, anchor, cusp, opening_degree):
    opening_house = opening_degree // 30 + 1
    closing_house = opening_house - 1 or 12
    for longitude, expected_house in (
        (nextafter(cusp, -inf), opening_house),
        (cusp, opening_house),
        (nextafter(cusp, inf), closing_house),
    ):
        chart = huber_integration_chart(koch_frame, {Body.SUN: longitude, Body.TRUE_NODE: anchor})
        position = next(point for point in chart.moon_node_chart.positions if point.point == Body.SUN)
        assert position.house == expected_house
        assert (expected_house - 1) * 30 <= position.chart_degree < expected_house * 30
        if longitude == cusp:
            assert position.chart_degree == opening_degree


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_integration_replays_hubers_zurich_worked_example(moira_engine):
    # Transformaciones (API Ediciones España, 2004), p. 287. The plate gives
    # 12:55 CET. Glyph rays were measured independently on its vector drawing.
    birth = datetime(1930, 11, 29, 11, 55, tzinfo=timezone.utc)
    frame = moira_engine.houses(birth, 47.3769, 8.5417, HouseSystem.KOCH)
    points = moira_engine.chart(birth).longitudes()
    chart = moira_engine.huber_integration_chart(frame, points)
    assert isinstance(chart, HuberIntegrationChart)
    assert chart == huber_integration_chart(frame, points)

    house = {position.point: position.chart_degree for position in chart.house_chart.positions}
    node = {position.point: position.chart_degree for position in chart.moon_node_chart.positions}
    assert {point: house[point] for point in (Body.SUN, Body.MOON, Body.SATURN, Body.TRUE_NODE)} == pytest.approx(
        {Body.SUN: 259.3, Body.MOON: 13.9, Body.SATURN: 307.0, Body.TRUE_NODE: 38.2}, abs=0.75,
    )
    assert {point: node[point] for point in (Body.SUN, Body.MOON, Body.SATURN, Body.MERCURY, "North Node")} == pytest.approx(
        {Body.SUN: 136.0, Body.MOON: 32.4, Body.SATURN: 102.5, Body.MERCURY: 123.7, "North Node": 52.1}, abs=0.75,
    )

    links = _links(chart)
    assert {key: (link.state, link.one_way_from) for key, link in links.items() if key[2] != 0} == {
        (Body.SUN, Body.SUN, 120): ("full", None),
        (Body.SUN, "North Node", 150): ("full", None),
        (Body.MOON, Body.SATURN, 90): ("full", None),
        (Body.MOON, Body.SUN, 120): ("full", None),
        (Body.SATURN, Body.MERCURY, 180): ("full", None),
        (Body.SATURN, Body.MOON, 90): ("one_way", Body.MOON),
    }
    node_link = links[Body.SUN, "North Node", 150]
    assert (node_link.body1_limit_deg, node_link.body2_limit_deg) == (5, None)

    # The drawing includes a Node–Saturn sextile that exceeds Saturn's 3°.
    # The prose on p. 297 also names a Saturn–Sun opposition beyond the Sun's 9°.
    assert angular_distance(house[Body.TRUE_NODE], node[Body.SATURN]) - 60 == pytest.approx(4.20, abs=0.02)
    assert 180 - angular_distance(house[Body.SATURN], node[Body.SUN]) == pytest.approx(9.18, abs=0.02)
    # The Moon–Saturn link called a sextile on p. 298 is drawn as a square.
    assert links[Body.MOON, Body.SATURN, 90].separation_deg == pytest.approx(88.63, abs=0.02)

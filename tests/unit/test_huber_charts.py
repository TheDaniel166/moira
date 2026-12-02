"""Published examples and geometric invariants for the Huber derived charts."""

from dataclasses import replace
from datetime import datetime, timezone

import pytest

from moira import Body, HouseSystem, huber_house_chart, huber_moon_node_chart
from moira.houses import HouseCusps


@pytest.fixture
def koch_cusps() -> HouseCusps:
    return HouseCusps(
        system=HouseSystem.KOCH,
        cusps=(350, 32, 55, 85, 115, 145, 170, 212, 235, 265, 295, 325),
        asc=350.0,
        mc=265.0,
        armc=264.0,
    )


def _positions(chart):
    return {position.point: position for position in chart.positions}


def _links(chart):
    return {(frozenset((link.body1, link.body2)), link.angle_deg): link for link in chart.aspects}


def test_house_chart_hubers_printed_conversion_and_cusp_rules(koch_cusps):
    # Transformaciones (API Ediciones España, 2004), p. 147:
    # a displacement of 17°20′ in a house 42° wide becomes 12°22′51″.
    # Tolerance is half the source's printed arcsecond, in house degrees.
    chart = huber_house_chart(koch_cusps, {Body.MOON: 7 + 20 / 60, Body.SUN: 32, Body.MARS: 350})
    positions = _positions(chart)
    expected = 12 + 22 / 60 + 51 / 3600
    assert positions[Body.MOON].degree_in_house == pytest.approx(expected, abs=0.5 / 3600)
    assert (positions[Body.SUN].house, positions[Body.SUN].chart_degree) == (2, 30)
    assert (positions[Body.MARS].house, positions[Body.MARS].chart_degree) == (1, 0)
    assert chart.zodiac_boundaries_chart_deg[0] == pytest.approx(50 / 7)
    assert chart.ecliptic_house_cusps_deg == koch_cusps.cusps
    assert chart.zodiac_direction == "forward"


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_house_chart_hubers_herisau_worked_case(moira_engine):
    # Astrology and the Spiritual Path, pp. 17–20 (Figure 1 and discussion).
    # Same case in Transformaciones, pp. 158–160 and plate 160A. The book
    # gives 20:45 local civil time in Herisau on 16 July 1935 (CET, UTC+1).
    # Use the town centre for Moira DE441 planets and natal Koch cusps.
    # These are source-stated aspect identities, not exact book ephemerides.
    birth = datetime(1935, 7, 16, 19, 45, tzinfo=timezone.utc)
    natal = moira_engine.chart(birth)
    houses = moira_engine.houses(birth, 47.3866, 9.2796, HouseSystem.KOCH)
    chart = moira_engine.huber_house_chart(houses, natal.longitudes())
    links = _links(chart)
    assert (frozenset((Body.MOON, Body.MARS)), 120) in links
    assert (frozenset((Body.MOON, Body.SATURN)), 30) in links
    assert (frozenset((Body.MOON, Body.VENUS)), 150) in links
    assert (frozenset((Body.MOON, Body.NEPTUNE)), 150) in links
    assert (frozenset((Body.JUPITER, Body.SUN)), 90) in links
    assert (frozenset((Body.JUPITER, Body.SATURN)), 120) not in links
    assert all(Body.URANUS not in pair for pair, angle in links)
    assert Body.TRUE_NODE in _positions(chart)
    assert Body.MEAN_NODE not in _positions(chart)


def test_moon_node_chart_hubers_anna_worked_case():
    # Astrología del Nodo Lunar (API Ediciones España, 2002), pp. 310–311.
    # Rounded natal inputs read from the HB panel. Independent chart-degree
    # readings are from HNL rays, within 2° for the scan and whole-degree
    # transcription. The text identifies the Venus–Saturn square, with both
    # planets close to the fifth and eighth cusps respectively.
    chart = huber_moon_node_chart(249.0, 150.0, {
        Body.SUN: 73.0, Body.VENUS: 29.0, Body.SATURN: 299.0, Body.NEPTUNE: 219.0,
    })
    positions = _positions(chart)
    observed = {
        Body.SUN: 77.0, Body.VENUS: 122.0, Body.SATURN: 212.0,
        Body.NEPTUNE: 291.0, "North Node": 262.0,
    }
    for point, expected in observed.items():
        assert positions[point].chart_degree == pytest.approx(expected, abs=2.0)
    assert (frozenset((Body.VENUS, Body.SATURN)), 90) in _links(chart)
    assert positions["North Node"].source_point == "Ascendant"
    assert positions["North Node"].zodiac_longitude_deg == 249.0
    assert chart.ecliptic_house_cusps_deg[0] == 150.0
    assert chart.ecliptic_house_cusps_deg[6] == 330.0
    assert chart.zodiac_direction == "reversed"


def test_moon_node_chart_exact_cusps_and_aspect_endpoints():
    # Use binary-exact cusp inputs so Mars is precisely 30° from the Node.
    chart = huber_moon_node_chart(75.125, 9.125, {
        Body.MARS: 339.125, Body.MOON: 15.125, Body.NEPTUNE: 80.125,
        Body.TRUE_NODE: 80.125, Body.MEAN_NODE: 50, "Midheaven": 90,
    })
    positions = _positions(chart)
    assert set(positions) == {Body.MARS, Body.MOON, Body.NEPTUNE, "North Node"}
    assert (positions[Body.MARS].house, positions[Body.MARS].chart_degree) == (2, 30.0)
    assert chart.zodiac_boundaries_chart_deg[0] == pytest.approx(9.125)
    assert chart.zodiac_boundaries_chart_deg[1] == pytest.approx(339.125)
    links = _links(chart)
    reflected = links[frozenset((Body.MOON, Body.NEPTUNE)), 60]
    assert reflected.orb_deg == 5.0
    assert reflected.one_way_from == Body.MOON
    derived_node = links[frozenset((Body.MOON, "North Node")), 60]
    assert derived_node.state == "full"
    assert derived_node.body2_limit_deg is None


def test_house_chart_rejects_non_koch_and_bad_cusp_order(koch_cusps):
    planets = {Body.SUN: 10}
    with pytest.raises(ValueError, match="Koch house frame without fallback"):
        huber_house_chart(replace(koch_cusps, system=HouseSystem.PLACIDUS), planets)
    unordered_cusps = list(koch_cusps.cusps)
    for first in (1, 7):
        unordered_cusps[first:first + 2] = reversed(unordered_cusps[first:first + 2])
    with pytest.raises(ValueError, match="distinct and ordered"):
        huber_house_chart(replace(koch_cusps, cusps=tuple(unordered_cusps)), planets)
    with pytest.raises(ValueError, match="finite"):
        huber_house_chart(koch_cusps, {Body.SUN: float("nan")})

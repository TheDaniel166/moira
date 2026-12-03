"""Published Family Model roles, aspect paths and cutoff evidence."""

from dataclasses import replace
from datetime import datetime, timezone
from math import inf, nextafter

import pytest

from moira import Body, HouseSystem, HuberFamilyModel, huber_family_model
from moira.houses import HouseCusps


@pytest.fixture
def koch_frame():
    return HouseCusps(system=HouseSystem.KOCH, cusps=tuple(range(0, 360, 30)), asc=0, mc=270, armc=270)


def _relationships(model):
    return {(pair.first_role, pair.second_role): pair for pair in model.relationships}


def test_family_model_separates_an_unconnected_role_from_a_conjunction(koch_frame):
    # Los planetas, p. 413, diagrams a Sun/Moon conjunction with Saturn separate.
    points = dict.fromkeys(Body.ALL_PLANETS, 2.0)
    points.update({Body.SUN: 0, Body.MOON: 5, Body.SATURN: 161})
    model = huber_family_model(koch_frame, points)
    pairs = _relationships(model)
    assert pairs["father", "child"].connection == "direct"
    link, = pairs["father", "child"].links
    assert (link.body1, link.body2, link.angle_deg, link.state) == (Body.SUN, Body.MOON, 0, "full")
    for pair in (pairs["mother", "child"], pairs["father", "mother"]):
        assert pair.connection == "unconnected"
        assert not pair.links


@pytest.mark.parametrize(("saturn", "connection", "state"), [
    (104.0, "direct", "full"),
    (nextafter(104.0, inf), "direct", "one_way"),
    (106.0, "direct", "one_way"),
    (nextafter(106.0, inf), "unconnected", None),
])
def test_family_model_applies_exact_orbs_and_retains_the_admitting_body(koch_frame, saturn, connection, state):
    points = dict.fromkeys(Body.ALL_PLANETS, 10.0)
    points[Body.SATURN] = saturn
    pair = _relationships(huber_family_model(koch_frame, points))["mother", "child"]
    assert pair.connection == connection
    if state is None:
        assert not pair.links
    else:
        link, = pair.links
        assert (link.body1, link.body2, link.angle_deg, link.state) == (Body.SATURN, Body.MOON, 90, state)
        assert (link.body1_limit_deg, link.body2_limit_deg) == (4, 6)
        assert link.one_way_from == (Body.MOON if state == "one_way" else None)


def test_family_model_keeps_tied_house_tiers_and_respects_the_aries_cusp(koch_frame):
    points = dict.fromkeys(Body.ALL_PLANETS, 0.0)
    points[Body.SATURN] = 150.0
    model = huber_family_model(koch_frame, points)
    assert (model.father.house, model.mother.house) == (1, 6)
    assert (model.father.height_tier, model.mother.height_tier) == (3, 3)
    assert model.higher_parent is None

    points[Body.SUN] = nextafter(0.0, -inf)
    model = huber_family_model(koch_frame, points)
    assert (model.father.house, model.father.sign, model.higher_parent) == (12, "Pisces", "father")
    assert 0 < model.father.house_fraction < 1


def test_family_model_requires_a_complete_planet_network_and_valid_koch_frame(koch_frame):
    points = dict.fromkeys(Body.ALL_PLANETS, 0.0)
    del points[Body.VENUS]
    with pytest.raises(ValueError, match="all ten natal planets. Missing Venus"):
        huber_family_model(koch_frame, points)
    for value in (True, inf, "12"):
        with pytest.raises(ValueError, match="Venus longitude must be a finite number"):
            huber_family_model(koch_frame, {**points, Body.VENUS: value})
    with pytest.raises(ValueError, match="Koch house frame without fallback"):
        huber_family_model(replace(koch_frame, system=HouseSystem.PLACIDUS), {**points, Body.VENUS: 0})


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_family_model_replays_bruno_hubers_zurich_talk(moira_engine):
    # The Family Model talk, printed pp. 18, 20, 23 and 30. The plate's 11:55
    # agrees with 12:55 CET in Transformaciones. Its aspect lines link Moon to
    # each parent through Mercury, Mars and Uranus. The talk calls both indirect.
    birth = datetime(1930, 11, 29, 11, 55, tzinfo=timezone.utc)
    frame = moira_engine.houses(birth, 47.3769, 8.5417, HouseSystem.KOCH)
    points = moira_engine.chart(birth).longitudes()
    model = moira_engine.huber_family_model(frame, points)
    assert isinstance(model, HuberFamilyModel)
    assert model == huber_family_model(frame, points)
    assert [(p.body, p.house, p.sign, p.height_tier) for p in (model.father, model.mother, model.child)] == [
        (Body.SUN, 9, "Sagittarius", 6), (Body.SATURN, 11, "Capricorn", 5), (Body.MOON, 1, "Pisces", 3),
    ]
    assert model.higher_parent == "father"
    # Huber calls the Sun exactly on the Low Point. DE441 puts it just beyond.
    assert model.father.house_fraction == pytest.approx(0.640, abs=0.001)
    assert model.father.low_point_offset_deg > 0

    pairs = _relationships(model)
    for role, body in (("father", Body.SUN), ("mother", Body.SATURN)):
        pair = pairs[role, "child"]
        assert pair.connection == "indirect"
        assert [link.body1 for link in pair.links] == [body, Body.URANUS, Body.MARS, Body.MERCURY]
        assert [link.body2 for link in pair.links] == [Body.URANUS, Body.MARS, Body.MERCURY, Body.MOON]
    sun_uranus = pairs["father", "child"].links[0]
    assert (sun_uranus.angle_deg, sun_uranus.state, sun_uranus.one_way_from) == (120, "one_way", Body.SUN)
    assert pairs["father", "mother"].connection == "indirect"

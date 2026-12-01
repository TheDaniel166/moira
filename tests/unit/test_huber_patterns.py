"""Authority and boundary witnesses for the Huber chapter-six diagrams."""

from collections import Counter
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from moira import find_huber_patterns as package_find_huber_patterns
from moira.facade import find_huber_patterns as facade_find_huber_patterns
from moira.patterns import HUBER_FIGURE_NAMES, find_all_patterns, find_huber_patterns


BOX = {"Neptune": 0, "Uranus": 60, "Mars": 150, "Venus": 210, "Pluto": 300}
BOX_NAME = "Pandora's Box"
PLANETS = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter",
           "Saturn", "Uranus", "Neptune", "Pluto", "True Node")


@pytest.mark.parametrize(("name", "positions", "count_by_angle", "printed_page"), [
    (BOX_NAME, (0, 60, 150, 210, 300), {60: 3, 90: 2, 120: 1, 150: 4}, 349),
    ("Bathtub", (90, 150, 240, 300), {60: 2, 90: 1, 150: 3}, 352),
    ("Butterfly", (0, 120, 210, 330), {120: 2, 150: 2}, 354),
    ("Trawler", (60, 90, 210, 300), {30: 1, 90: 1, 120: 2, 150: 2}, 355),
    ("Trampoline", (120, 150, 240, 270), {30: 2, 90: 1, 120: 2, 150: 1}, 356),
    ("Runner", (30, 60, 150, 300), {90: 2, 120: 2}, 358),
    ("Tele-Microscope", (30, 120, 150, 240), {30: 1, 90: 2, 120: 2, 150: 1}, 359),
    ("Buffer", (180, 210, 270, 300), {60: 1, 90: 2, 120: 1}, 361),
    ("Shield", (0, 30, 90, 120), {30: 2, 60: 1, 90: 2, 120: 1}, 362),
    ("Diamond", tuple(range(0, 330, 30)), {30: 10, 60: 10, 90: 10, 120: 10, 150: 10, 180: 5}, 363),
])
def test_printed_diagram_links_survive_rotation_and_reflection(name, positions, count_by_angle, printed_page):
    # Ideal vertices counted directly from the tick marks in the authors'
    # 2003 Spanish edition. Angle inventories count drawn lines only.
    for direction, origin in ((1, 0), (1, 347.5), (-1, 17.25)):
        chart = {body: origin + direction * angle for body, angle in zip(PLANETS, positions)}
        figure, = find_huber_patterns(chart, include=[name])
        truth = figure.huber
        assert truth.status == "full"
        assert truth.source.endswith(f"#page={printed_page - 1}")
        assert Counter(edge.angle_deg for edge in truth.links) == count_by_angle
        assert {edge.state for edge in truth.links} == {"full"}
        assert {edge.orb_deg for edge in truth.links} == {0.0}
        assert len(set(truth.vertex_bodies)) == len(chart)
        first, *following = truth.vertex_bodies
        sign = 1 if truth.orientation == "forward" else -1
        assert tuple((sign * (chart[body] - chart[first])) % 360 for body in following) == truth.phases_deg[1:]


def test_pandora_exact_orb_boundary_and_named_opt_in():
    boundary = dict(BOX, Pluto=302)
    hit, = find_all_patterns(boundary, include=["Pandora’s Box"])
    assert hit.name == BOX_NAME
    assert hit.huber.status == "full"
    assert hit.detection_truth.applied_orbs == ()
    assert find_huber_patterns(dict(BOX, Pluto=302.0001), include=[BOX_NAME]) == []
    assert BOX_NAME not in {event.name for event in find_all_patterns(BOX)}
    assert find_all_patterns(dict(BOX, Pluto=302.0001), include=[BOX_NAME],
                             orb_factor=3, orbs={"Sextile": 3}) == []
    with pytest.raises(ValueError, match="endpoint orbs"):
        find_all_patterns(BOX, include=[BOX_NAME], pattern_orbs={BOX_NAME: 3})


def test_one_way_link_preserves_the_solid_endpoint_and_reciprocal_limit():
    hit, = find_huber_patterns(dict(BOX, Mars=152.5), include=[BOX_NAME])
    assert hit.huber.status == "one_way"
    links = [edge for edge in hit.huber.links if edge.state == "one_way"]
    assert len(links) == 2
    assert {edge.one_way_from for edge in links} == {"Mars"}
    assert {frozenset((edge.body1, edge.body2)) for edge in links} == {
        frozenset(("Mars", "Neptune")), frozenset(("Mars", "Pluto")),
    }
    for edge in links:
        assert edge.orb_deg == 2.5
        assert dict(zip((edge.body1, edge.body2), (edge.body1_limit_deg, edge.body2_limit_deg)))["Mars"] == 3
        assert set((edge.body1_limit_deg, edge.body2_limit_deg)) == {2, 3}


def test_the_north_node_receives_the_planet_limit_and_only_one_node_is_used():
    chart = {"Sun": 0, "Uranus": 60, "Mars": 150, "Venus": 210, "True Node": 303, "Mean Node": 300}
    hit, = find_huber_patterns(chart, include=[BOX_NAME])
    assert hit.huber.status == "full"
    assert "True Node" in hit.bodies and "Mean Node" not in hit.bodies
    edge, = [edge for edge in hit.huber.links if {edge.body1, edge.body2} == {"Sun", "True Node"}]
    limits = dict(zip((edge.body1, edge.body2), (edge.body1_limit_deg, edge.body2_limit_deg)))
    assert limits == {"Sun": 5, "True Node": None}
    assert edge.orb_deg == 3 and edge.state == "full"


def test_shield_admits_one_missing_semisextile_but_two_leave_the_buffer():
    chart = {"Sun": 0, "Uranus": 30, "Saturn": 90, "Neptune": 121.75}
    shield, = find_huber_patterns(chart, include=["Shield"])
    assert shield.huber.status == "incomplete"
    missing, = [link for link in shield.huber.links if link.state == "absent"]
    assert missing.angle_deg == 30
    assert {missing.body1, missing.body2} == {"Saturn", "Neptune"}
    assert len(shield.aspects) == 5
    assert [event.name for event in find_huber_patterns(dict(chart, Sun=-3.1), include=["Shield", "Buffer"])] == [
        "Buffer",
    ]


def test_diamond_requires_eight_vertices_and_reports_largest_group():
    chart = dict(zip(PLANETS[:8], range(0, 240, 30)))
    hit, = find_huber_patterns(chart, include=["Diamond"])
    assert len(hit.aspects) == 28
    chart.pop("Uranus")
    assert find_huber_patterns(dict(chart, Chiron=210), include=["Diamond"]) == []


def test_diamond_reports_every_column_of_the_printed_planet_orb_table():
    chart = dict(zip(PLANETS, range(0, 330, 30)))
    diamond, = find_huber_patterns(chart, include=["Diamond"])
    # Printed p. 58, from semisextile through opposition. The complete
    # Diamond exercises each column for one representative of every row.
    for body, limits in {
        "Sun": (3, 5, 6, 8, 5, 9),
        "Mercury": (2, 4, 5, 6, 4, 7),
        "Mars": (1.5, 3, 4, 5, 3, 6),
        "Pluto": (1, 2, 3, 4, 2, 5),
    }.items():
        recorded = {}
        for edge in diamond.huber.links:
            if body == edge.body1:
                recorded[edge.angle_deg] = edge.body1_limit_deg
            elif body == edge.body2:
                recorded[edge.angle_deg] = edge.body2_limit_deg
        assert recorded == dict(zip(range(30, 181, 30), limits))


def test_huber_selector_exposes_the_chapter_and_runner_aliases():
    assert len(HUBER_FIGURE_NAMES) == 10
    assert package_find_huber_patterns is facade_find_huber_patterns is find_huber_patterns
    runner = {"Sun": 30, "Moon": 60, "Mercury": 150, "Venus": 300}
    assert find_huber_patterns(runner, include=["Jumper"]) == find_huber_patterns(runner, include=["Dancing Figure"])


def test_december_2026_neptune_pluto_cutoff_with_de441(moira_engine):
    # Apparent geocentric longitudes. The chart one day before the cutoff
    # contains one-way links. On Dec 6 both 2° sextile allowances are exceeded.
    charts = [moira_engine.chart(datetime(2026, 12, day, hour, tzinfo=timezone.utc))
              for day, hour in ((3, 12), (6, 6))]
    positions = [{body: chart.planets[body].longitude for body in BOX} for chart in charts]
    hit, = find_all_patterns(positions[0], include=[BOX_NAME])
    assert hit.huber.status == "one_way"
    neptune, pluto = (positions[1][body] for body in ("Neptune", "Pluto"))
    assert abs(abs(pluto - neptune) - 300) == pytest.approx(2.0458817, abs=0.0001)
    assert find_all_patterns(positions[1], include=[BOX_NAME]) == []


def test_the_hubers_austria_diamond_with_de441(moira_engine):
    # Printed p. 364, 15 May 1955 at 11:31 local time in Vienna.
    # The text on p. 365 identifies Mercury as external to the Diamond.
    t = datetime(1955, 5, 15, 11, 31, tzinfo=ZoneInfo("Europe/Vienna"))
    chart = moira_engine.chart(t, include_nodes=True)
    hit, = find_huber_patterns(chart.longitudes(include_nodes=True), include=["Diamond"])
    assert len(hit.bodies) == 8
    assert len(hit.aspects) == 28
    assert "Mercury" not in hit.bodies
    assert "True Node" in hit.bodies
    assert hit.huber.status == "one_way"

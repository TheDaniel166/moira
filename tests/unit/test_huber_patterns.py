"""Authority and boundary witnesses for the Huber chapter-six diagrams."""

from collections import Counter
from datetime import datetime, timedelta, timezone
from itertools import combinations
from zoneinfo import ZoneInfo

import pytest

from moira import find_huber_patterns as package_find_huber_patterns
from moira.facade import find_huber_patterns as facade_find_huber_patterns
from moira.patterns import HUBER_FIGURE_NAMES, find_all_patterns, find_huber_patterns


BOX = {"Neptune": 0, "Uranus": 60, "Mars": 150, "Venus": 210, "Pluto": 300}
BOX_NAME = "Pandora's Box"
PLANETS = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter",
           "Saturn", "Uranus", "Neptune", "Pluto", "True Node")

# Each original vertex tuple was read clockwise from the printed index (pp.
# 445–448). These figures draw all pairs. The ten previously admitted figures
# are checked independently below, including their intentionally omitted edges.
_REST_OF_INDEX = (
    ("Achievement Triangle", 244, (0, 90, 270)),
    ("Ambivalence Triangle", 256, (30, 90, 270)),
    ("Irritation Triangle", 291, (60, 90, 270)),
    ("Large Talent Triangle", 249, (0, 120, 240)),
    ("Small Talent Triangle", 253, (120, 180, 240)),
    ("Search Figure", 300, (60, 90, 300)),
    ("Dominant Triangle", 329, (0, 120, 210)),
    ("Projection Figure", 305, (0, 150, 210)),
    ("Eye", 317, (30, 60, 90)),
    ("Large Learning Triangle", 328, (0, 60, 270)),
    ("Medium Learning Triangle", 327, (0, 90, 330)),
    ("Small Learning Triangle", 325, (0, 60, 90)),
    ("Achievement Square", 235, (0, 90, 180, 270)),
    ("Righteousness Rectangle", 267, (90, 150, 270, 330)),
    ("Irritation Rectangle", 293, (90, 120, 270, 300)),
    ("Double Ambivalence Figure", 258, (0, 90, 150, 270)),
    ("Cradle", 280, (90, 150, 210, 270)),
    ("Kite", 273, (0, 60, 180, 300)),
    ("Striving Figure", 340, (0, 150, 180, 210)),
    ("Trapeze", 333, (30, 120, 240, 330)),
    ("Megaphone", 373, (30, 60, 90, 270)),
    ("Animated Figure", 374, (0, 30, 90, 270)),
    ("Provocative Figure", 376, (0, 60, 90, 270)),
    ("Arena", 378, (0, 90, 120, 270)),
    ("Streamer", 379, (90, 240, 270, 330)),
    ("Decorative Figure", 381, (30, 90, 270, 300)),
    ("Bijou", 383, (30, 90, 240, 270)),
    ("Detective", 386, (90, 150, 180, 210)),
    ("Recorder", 388, (90, 120, 180, 240)),
    ("Model", 390, (30, 120, 180, 240)),
    ("Representative", 392, (0, 30, 120, 240)),
    ("Stage", 396, (90, 120, 240, 270)),
    ("Magic Cap", 398, (0, 30, 300, 330)),
    ("UFO", 401, (0, 60, 270, 330)),
    ("Surfer", 403, (60, 150, 180, 210)),
    ("Oscillo", 405, (30, 150, 180, 240)),
)


@pytest.mark.parametrize(("name", "page", "degrees"), _REST_OF_INDEX, ids=[row[0] for row in _REST_OF_INDEX])
def test_original_catalogue_requires_each_drawn_pair(name, page, degrees):
    ideal = dict(zip(PLANETS, degrees))
    expected = {
        (frozenset((a, b)), min(abs(ideal[a] - ideal[b]), 360 - abs(ideal[a] - ideal[b])))
        for a, b in combinations(ideal, 2)
    }
    for sign, origin in ((1, 0), (1, 341.625), (-1, 17.5)):
        chart = {body: origin + sign * degree for body, degree in ideal.items()}
        found, = find_huber_patterns(chart, include=[name])
        assert found.huber.completeness == "complete"
        assert found.huber.source.endswith(f"#page={page - 1}")
        assert set((frozenset((link.body1, link.body2)), link.angle_deg)
                   for link in found.huber.links) == expected
        assert all(link.state == "full" and link.orb_deg == 0 for link in found.huber.links)


@pytest.mark.parametrize(("name", "positions", "count_by_angle", "printed_page"), [
    (BOX_NAME, (0, 60, 150, 210, 300), {60: 3, 90: 2, 120: 1, 150: 4}, 349),
    ("Bathtub", (90, 150, 240, 300), {60: 2, 90: 1, 150: 3}, 352),
    ("Trawler", (60, 90, 210, 300), {30: 1, 90: 1, 120: 2, 150: 2}, 355),
    ("Trampoline", (120, 150, 240, 270), {30: 2, 90: 1, 120: 2, 150: 1}, 356),
    ("Tele-Microscope", (30, 120, 150, 240), {30: 1, 90: 2, 120: 2, 150: 1}, 359),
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


@pytest.mark.parametrize(("name", "closed", "opened", "count_by_angle", "printed_page"), [
    ("Butterfly", (0, 30, 150, 240), (0, 34, 150, 245.5), {120: 2, 150: 2}, 354),
    ("Runner", (0, 30, 120, 270), (0, 34, 120, 274.5), {90: 2, 120: 2}, 358),
    ("Buffer", (0, 30, 90, 120), (0, 33.5, 90, 123.5), {60: 1, 90: 2, 120: 1}, 361),
])
def test_huber_pulsars_require_both_open_sides(name, closed, opened, count_by_angle, printed_page):
    one_open_side = (*opened[:3], closed[3])
    for direction, origin in ((1, 0), (1, 347.5), (-1, 17.25)):
        for positions in (closed, one_open_side):
            chart = {body: origin + direction * angle for body, angle in zip(PLANETS, positions)}
            assert not find_huber_patterns(chart, include=[name])
        chart = {body: origin + direction * angle for body, angle in zip(PLANETS, opened)}
        figure, = find_huber_patterns(chart, include=[name])
        assert figure.huber.status == "full"
        assert figure.huber.source.endswith(f"#page={printed_page - 1}")
        assert Counter(edge.angle_deg for edge in figure.huber.links) == count_by_angle


def test_huber_pulsar_open_side_cannot_have_a_one_way_aspect():
    chart = {"Sun": 0, "Moon": 33.5, "Mercury": 90, "Neptune": 121.5}
    shield, = find_huber_patterns(chart, include=["Shield", "Buffer"])
    assert shield.name == "Shield"
    assert shield.huber.completeness == "incomplete"
    one_way, = [link for link in shield.huber.links if link.state == "one_way"]
    assert {one_way.body1, one_way.body2} == {"Mercury", "Neptune"}
    assert one_way.one_way_from == "Mercury"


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
    assert len(set(HUBER_FIGURE_NAMES)) == 46
    assert package_find_huber_patterns is facade_find_huber_patterns is find_huber_patterns
    runner = {"Sun": 0, "Moon": 34, "Mercury": 120, "Venus": 274.5}
    found, = find_huber_patterns(runner, include=["Jumper"])
    assert found.name == "Runner"
    assert [found] == find_huber_patterns(runner, include=["Dancing Figure"])


def test_huber_policy_leaves_the_ordinary_large_learning_triangle_available():
    chart = {"Neptune": 0, "Uranus": 60, "Pluto": 152.5}
    ordinary, = find_all_patterns(chart, include=["Large Learning Triangle"])
    assert ordinary.huber is None
    assert find_all_patterns(chart, include=["Large Learning Triangle"], huber_catalogue=True) == []
    ideal = dict(chart, Pluto=150)
    selected, = find_all_patterns(ideal, include=["Large Learning Triangle"], huber_catalogue=True)
    assert selected.huber.completeness == "complete"
    with pytest.raises(ValueError, match="fixed endpoint orbs"):
        find_all_patterns(ideal, huber_catalogue=True, orbs={"Quincunx": 3})


@pytest.mark.parametrize(("legacy", "huber", "degrees"), [
    ("Interval Prism A", "Decorative Figure", (0, 30, 120, 180)),
    ("Interval Prism B", "Streamer", (0, 30, 90, 210)),
    ("Yod", "Projection Figure", (0, 150, 210)),
])
def test_huber_geometry_names_are_resolved_only_with_the_huber_policy(legacy, huber, degrees):
    chart = dict(zip(PLANETS, degrees))
    usual, = find_all_patterns(chart, include=[legacy])
    source, = find_all_patterns(chart, include=[legacy], huber_catalogue=True)
    assert usual.name == legacy and usual.huber is None
    assert source.name == huber and source.huber.completeness == "complete"


@pytest.mark.parametrize(("mercury", "count", "completeness"), [
    (181, 1, "complete"),
    (180, 2, "incomplete"),
])
def test_michael_huber_allows_only_one_dashed_line_in_a_complete_quadrilateral(mercury, count, completeness):
    chart = {"Sun": 0, "Moon": 90, "Mercury": mercury, "Mars": 274.5}
    found, = find_huber_patterns(chart, include=["Achievement Square"])
    assert found.huber.status == "one_way"
    assert found.huber.completeness == completeness
    assert sum(edge.state == "one_way" for edge in found.huber.links) == count


def test_multiple_spiritual_points_fail_exemplary_figure_rule_even_with_full_links():
    chart = {"Sun": 0, "Moon": 90, "Neptune": 180, "True Node": 270}
    found, = find_huber_patterns(chart, include=["Achievement Square"])
    assert found.huber.status == "full"
    assert found.huber.completeness == "unclassified"
    assert found.huber.completeness_reasons == ("multiple_spiritual_points",)


def test_double_ambivalence_without_printed_diagonal_keeps_five_links():
    chart = {"Mars": 0, "Sun": 90, "Saturn": 153.5, "Moon": 270}
    found, = find_huber_patterns(chart, include=["Double Ambivalence Figure"])
    assert found.huber.completeness == "incomplete"
    assert "missing_diagonal" in found.huber.completeness_reasons
    missing, = [link for link in found.huber.links if link.state == "absent"]
    assert {missing.body1, missing.body2} == {"Mars", "Saturn"}
    assert missing.angle_deg == 150 and len(found.aspects) == 5


def test_huber_triangle_keeps_the_direction_but_marks_one_way_as_incomplete():
    chart = {"Neptune": 0, "Mars": 152.5, "Moon": 210}
    found, = find_huber_patterns(chart, include=["Projection Figure"])
    dashed, = [link for link in found.huber.links if link.state == "one_way"]
    assert dashed.one_way_from == "Mars"
    assert found.huber.status == "one_way"
    assert found.huber.completeness == "incomplete"


@pytest.mark.parametrize(("chart", "reason", "conjunctions", "lines"), [
    ({"Sun": 356, "Moon": 4, "Mercury": 93, "Mars": 150, "Venus": 207},
     "split_vertex", {frozenset(("Sun", "Moon"))}, 6),
    ({"Sun": 356.5, "Moon": 3.5, "Mercury": 90, "Mars": 150, "Venus": 206.5, "Jupiter": 213.5},
     "crossed_side", {frozenset(("Sun", "Moon")), frozenset(("Venus", "Jupiter"))}, 7),
])
def test_model_incomplete_diagrams_on_page_370(chart, reason, conjunctions, lines):
    for sign in (1, -1):
        positions = {body: sign * longitude for body, longitude in chart.items()}
        matches = find_huber_patterns(positions, include=["Model"])
        found, = [match for match in matches if set(match.bodies) == set(chart)]
        assert len(found.huber.phases_deg) == len(found.huber.vertex_members) == 4
        assert found.huber.completeness == "incomplete"
        assert reason in found.huber.completeness_reasons
        assert {frozenset((e.body1, e.body2)) for e in found.huber.vertex_conjunctions} == conjunctions
        assert len(found.aspects) == lines
        if reason == "crossed_side":
            absent, = [edge for edge in found.huber.links if edge.state == "absent"]
            assert {absent.body1, absent.body2} == {"Sun", "Jupiter"}
            assert absent.angle_deg == 150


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


def test_assagioli_complete_and_incomplete_figures_from_the_printed_chart(moira_engine):
    # The figure itself (p. 418) says 12:03 Venice. Use Venice local mean
    # time, UTC+00:49:20 for 12°20′ E, for this pre-standard-time chart.
    venice_lmt = timezone(timedelta(minutes=49, seconds=20))
    chart = moira_engine.chart(datetime(1888, 2, 27, 12, 3, tzinfo=venice_lmt), include_nodes=True)
    found = moira_engine.patterns(
        chart, huber_catalogue=True, include=["Arena", "Interval Prism A", "Irritation Rectangle"],
    )
    # pp. 378 and 381 list complete Arena and Decorative Figure. Louise
    # Huber specifies the missing semisextile at pp. 418–419.
    assert [(hit.name, hit.huber.completeness) for hit in found] == [
        ("Arena", "complete"), ("Decorative Figure", "complete"), ("Irritation Rectangle", "incomplete"),
    ]
    rectangle = found[-1].huber
    missing, = [edge for edge in rectangle.links if edge.state == "absent"]
    assert missing.angle_deg == 30
    assert {missing.body1, missing.body2} == {"Sun", "Venus"}

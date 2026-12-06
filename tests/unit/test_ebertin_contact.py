"""Geometry and public API regressions for Ebertin's contact cosmogram."""

from fractions import Fraction

import pytest

from moira import EbertinContactCosmogram, ebertin_contact_cosmogram, ebertin_cosmogram
from moira.facade import ebertin_contact_cosmogram as facade_contact_cosmogram


def test_contact_cosmogram_keeps_distinct_rings_and_uses_full_zodiac_midpoints():
    charts = {
        "A": {"Sun": 350, "Mars": 10, "Venus": 90, "Mercury": 0},
        "B": {"Sun": 90, "Mars": 270, "Venus": 180},
        "C": {"Sun": 45},
    }
    assert facade_contact_cosmogram is ebertin_contact_cosmogram
    result = ebertin_contact_cosmogram(charts)
    assert isinstance(result, EbertinContactCosmogram)
    assert result.dial_size_deg == 90 and result.dial_top_deg == 0
    assert tuple(ring.label for ring in result.rings) == tuple(charts)
    for ring in result.rings:
        natal = ebertin_cosmogram(charts[ring.label])
        assert ring.positions == natal.positions
        assert ring.midpoints == natal.midpoints

    direct = {(h.first_ring, h.first_factors, h.second_ring, h.second_factors): h for h in result.direct_contacts}
    assert direct["A", ("Venus",), "B", ("Sun",)].angle_deg == 0
    assert direct["A", ("Venus",), "B", ("Venus",)].angle_deg == 90
    assert direct["A", ("Venus",), "B", ("Mars",)].angle_deg == 180
    assert all("C" not in (h.first_ring, h.second_ring) for h in result.direct_contacts)

    pictures = {(h.first_ring, h.first_factors, h.second_ring, h.second_factors): h for h in result.midpoint_contacts}
    assert pictures["B", ("Venus",), "A", ("Sun", "Mars")].angle_deg == 180
    assert pictures["A", ("Mercury",), "B", ("Sun", "Mars")].angle_options_deg == (0, 180)
    assert pictures["C", ("Sun",), "B", ("Sun", "Venus")].angle_deg == 90
    pair, = [hit for hit in result.same_pair_contacts if hit.first_factors == ("Sun", "Mars")]
    assert (pair.first_ring, pair.second_ring, pair.second_factors) == ("A", "B", ("Sun", "Mars"))
    assert pair.orb_deg == 0
    assert pair.angle_options_deg == (0, 180)


def test_exact_cutoffs_precede_display_rounding_on_both_sides_of_the_dial():
    limit = Fraction(1, 3)
    above = limit + Fraction(1, 2**60)
    assert float(90 + above) == float(90 + limit)
    result = ebertin_contact_cosmogram({
        "A": {"Sun": 0, "Mercury": 44, "Venus": 46},
        "B": {"Moon": 90 + limit, "Mars": 90 + above, "Saturn": 360 - limit, "Jupiter": 360 - above},
        "C": {"Sun": 45 + limit, "Moon": 45 - limit, "Mars": 45 + above, "Jupiter": 45 - above},
    }, orb_deg=limit)
    assert result.orb_deg == limit
    assert [(hit.second_factors, hit.angle_deg, hit.orb_deg) for hit in result.direct_contacts
            if hit.first_ring == "A" and hit.first_factors == ("Sun",) and hit.second_ring == "B"] == [
        (("Moon",), 90, float(limit)), (("Saturn",), 0, float(limit)),
    ]
    assert [hit.first_factors for hit in result.midpoint_contacts
            if hit.first_ring == "C" and hit.second_ring == "A" and hit.second_factors == ("Mercury", "Venus")] == [
        ("Sun",), ("Moon",),
    ]


def test_overlay_contacts_use_the_one_degree_ceiling_and_retain_both_natal_rings():
    chart = ebertin_contact_cosmogram({
        "A": {"Sun": 0, "Mars": 358, "Venus": 2},
        "B": {"Moon": 1, "Sun": 2},
        "At event": {"Mars": 91, "Saturn": 181 + Fraction(1, 2**50)},
    }, orb_deg=2, overlay_ring="At event")
    assert chart.overlay_orb_deg == 1 and chart.overlay_ring == "At event"
    assert chart.rings[-1].midpoints == ()
    assert any(hit.orb_deg == 2 for hit in chart.direct_contacts)
    assert all("At event" not in (hit.first_ring, hit.second_ring) for hit in chart.direct_contacts)
    mars = {(hit.second_ring, frozenset(hit.second_factors), hit.orb_deg)
            for hit in chart.overlay_contacts if hit.first_factors == ("Mars",)}
    assert ("A", frozenset({"Sun"}), 1) in mars
    assert ("B", frozenset({"Moon"}), 0) in mars
    assert ("A", frozenset({"Venus", "Mars"}), 1) in mars
    assert not any(hit.second_ring == "A" and hit.second_factors == ("Sun",)
                   for hit in chart.overlay_contacts if hit.first_factors == ("Saturn",))
    assert [hit.orb_deg for hit in chart.overlay_contacts] == sorted(hit.orb_deg for hit in chart.overlay_contacts)


@pytest.mark.parametrize("kind, ceiling", [(None, 1), ("transit", 1), ("direction", Fraction(1, 2))])
@pytest.mark.parametrize("orb", [Fraction(1, 3), 2])
def test_overlay_applies_its_inclusive_exact_cutoff_to_factors_and_midpoints(kind, ceiling, orb):
    epsilon = Fraction(1, 2**80)
    effective = min(orb, ceiling)
    positions = {
        "Mercury": 360 - effective + epsilon,
        "Mars": 90 + effective,
        "Saturn": 270 + effective + epsilon,
    }
    assert float(positions["Saturn"]) == float(270 + effective)
    result = ebertin_contact_cosmogram({
        "A": {"Sun": 0, "Venus": 10, "Mars": 350},
        "B": {"Moon": 180, "Jupiter": 181, "Saturn": 179},
        "Overlay": positions,
    }, overlay_ring="Overlay", overlay_kind=kind, orb_deg=orb)
    assert result.overlay_kind == (kind or "transit")
    assert result.overlay_orb_deg == effective
    for label, factors in (("A", ("Sun",)), ("A", ("Venus", "Mars")),
                           ("B", ("Moon",)), ("B", ("Jupiter", "Saturn"))):
        hits = [hit for hit in result.overlay_contacts if hit.second_ring == label and hit.second_factors == factors]
        assert [(hit.first_ring, hit.first_factors) for hit in hits] == [
            ("Overlay", ("Mercury",)), ("Overlay", ("Mars",)),
        ]
        assert hits[1].orb_deg == float(effective)


def test_node_selection_is_local_to_each_ring_and_factor_names_can_repeat():
    charts = {"A": {"True Node": 10, "Mean Node": 11}, "B": {"True Node": 101}}
    with pytest.raises(ValueError, match="ring 'A'"):
        ebertin_contact_cosmogram(charts)
    result = ebertin_contact_cosmogram(charts, orb_deg=0, nodes={"A": "Mean Node"})
    assert [ring.node for ring in result.rings] == ["Mean Node", "True Node"]
    hit, = result.direct_contacts
    assert (hit.first_factors, hit.second_factors, hit.orb_deg) == (("Mean Node",), ("True Node",), 0)


def test_same_pair_matches_selected_node_conventions_without_renaming_the_operands():
    epsilon = Fraction(1, 2**80)
    charts = {
        "Printed": {"Sun": 10, "North Node": 30, "True Node": 100},
        "True": {"Sun": 100, "True Node": 120},
        "Mean": {"Sun": 190, "Mean Node": 210 + 2 * epsilon},
    }
    nodes = {"Printed": "North Node"}
    result = ebertin_contact_cosmogram(charts, nodes=nodes, orb_deg=epsilon)
    provenance = {ring.label: ring.node for ring in result.rings}
    assert provenance == {"Printed": "North Node", "True": "True Node", "Mean": "Mean Node"}
    assert [(hit.first_ring, hit.second_ring, hit.angle_deg, hit.orb_deg) for hit in result.same_pair_contacts] == [
        ("Printed", "True", 90, 0), ("Printed", "Mean", 180, float(epsilon)),
        ("True", "Mean", 90, float(epsilon)),
    ]
    for hit in result.same_pair_contacts:
        assert hit.first_factors == ("Sun", provenance[hit.first_ring])
        assert hit.second_factors == ("Sun", provenance[hit.second_ring])

    exact = ebertin_contact_cosmogram(charts, nodes=nodes, orb_deg=0)
    assert exact.same_pair_contacts == result.same_pair_contacts[:1]


@pytest.mark.parametrize("charts, options, match", [
    ({"A": {"Sun": 0}}, {}, "two to eight"),
    ({"": {"Sun": 0}, "B": {"Sun": 0}}, {}, "labels"),
    ({str(i): {"Sun": 0} for i in range(9)}, {}, "two to eight"),
    ({"A": {"Sun": 0}, "B": {"Sun": 0}}, {"overlay_ring": "B"}, "overlay_ring"),
    ({"A": {"Sun": 0}, "B": {"Sun": 0}}, {"overlay_kind": "direction"}, "overlay_kind requires overlay_ring"),
    ({"A": {"Sun": 0}, "B": {"Sun": 0}, "C": {"Sun": 0}},
     {"overlay_ring": "C", "overlay_kind": ["direction"]}, "overlay_kind"),
    ({"A": {"Sun": 0}, "B": {"Sun": 0}}, {"orb_deg": True}, "orb_deg"),
    ({"A": {"Sun": 0}, "B": {"Sun": 0}}, {"orb_deg": 45}, "orb_deg"),
    ({"A": {"Sun": False}, "B": {"Sun": 0}}, {}, "Sun longitude"),
    ({"A": {"Sun": 0}, "B": {}}, {}, "ring 'B'"),
])
def test_invalid_contact_cosmogram_input(charts, options, match):
    with pytest.raises(ValueError, match=match):
        ebertin_contact_cosmogram(charts, **options)

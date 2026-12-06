"""Structural element layout, interpretation keys and exact cutoff checks."""

from fractions import Fraction

import pytest

from moira import EbertinOrbPolicy, EbertinStructuralPicture, ebertin_structural_picture
from moira.facade import ebertin_structural_picture as facade_structure


def test_structure_keeps_every_position_and_mirrors_pair_aspects():
    assert facade_structure is ebertin_structural_picture
    picture = ebertin_structural_picture(
        {"Jupiter": 120, "Sun": 0, "Venus": 60, "Asc": 19},
        notes={("Jupiter", "Sun"): "Sun–Jupiter note"},
    )
    assert isinstance(picture, EbertinStructuralPicture)
    assert (picture.cosmogram.zodiac_top_deg, picture.cosmogram.dial_size_deg) == (90, 90)
    assert tuple(row.focus for row in picture.elements) == picture.cosmogram.positions
    sun, venus, jupiter, asc = picture.elements
    assert asc.aspects == () and asc.midpoint_contacts == ()
    assert picture.cosmogram.aspects == ()
    assert [(row.aspect.body2, row.aspect.angle_deg) for row in sun.aspects] == [("Venus", 60), ("Jupiter", 120)]
    direct = sun.aspects[1]
    reverse = jupiter.aspects[0]
    assert direct.aspect.body1 == "Sun" and reverse.aspect.body1 == "Jupiter"
    assert direct.reference_key == reverse.reference_key == ("Sun", "Jupiter")
    assert direct.note == reverse.note == "Sun–Jupiter note"
    branch, = venus.midpoint_contacts
    assert branch.contact.is_direct and branch.contact.orb_deg == 0


def test_structural_row_keeps_longitude_geometry_and_matches_node_note_alias():
    # The Combination of Stellar Influences, Fig. 2 and p. 24. The printed
    # Uranus position is 3°46′ Virgo and the named axis is at 3°51′ Virgo.
    picture = ebertin_structural_picture({
        "Moon": 95 + Fraction(51, 60), "Uranus": 153 + Fraction(46, 60),
        "True Node": 211 + Fraction(51, 60), "Mean Node": 200,
    }, node="True Node", notes={
        ("Uranus", "North Node", "Moon"): "Printed Figure 2",
        ("Moon", "Uranus", "Node"): "Different focus",
    })
    uranus = next(row for row in picture.elements if row.focus.name == "Uranus")
    branch, = uranus.midpoint_contacts
    assert branch.reference_key == ("Uranus", "Moon", "Node")
    assert branch.note == "Printed Figure 2"
    assert branch.contact.midpoint.body2 == picture.cosmogram.node == "True Node"
    assert branch.contact.midpoint.longitude_deg == pytest.approx(153 + 51 / 60)
    assert branch.contact.orb_deg == pytest.approx(5 / 60)
    assert branch.contact.is_direct


def test_structural_rows_respect_exact_orbs_and_sort_before_output_rounding():
    epsilon = Fraction(1, 2**60)
    picture = ebertin_structural_picture({
        "Sun": 10, "Moon": 353, "Mercury": 353 - epsilon, "Venus": 353 + epsilon,
        "Mars": 0, "Jupiter": 61, "Saturn": 121 + epsilon,
    })
    mars = next(row for row in picture.elements if row.focus.name == "Mars")
    assert any(a.aspect.body2 == "Jupiter" and a.aspect.angle_deg == 60 and a.aspect.orb_deg == 1 for a in mars.aspects)
    assert all(a.aspect.body2 != "Saturn" for a in mars.aspects)
    branches = [entry for entry in mars.midpoint_contacts if entry.contact.midpoint.body1 == "Sun"]
    assert [(b.contact.midpoint.body2, b.contact.orb_deg) for b in branches] == [("Mercury", 1.5), ("Moon", 1.5)]


def test_wide_aspect_policy_chooses_one_nearest_angle_with_hard_angle_on_tie():
    picture = ebertin_structural_picture({"Sun": 0, "Mercury": 52.5, "Venus": 128},
                                         orb_policy=EbertinOrbPolicy(aspect_orb_deg=8))
    sun = picture.elements[0]
    assert [(a.aspect.body2, a.aspect.angle_deg) for a in sun.aspects] == [("Venus", 135), ("Mercury", 45)]


@pytest.mark.parametrize("notes", [
    "not a mapping", {"Sun/Moon": "bad key"}, {("Sun", "Moon"): True},
    {("Sun", "Chiron"): "unknown"}, {("True Node", "Node"): "duplicate"},
    {("Sun", "Moon"): "one", ("Moon", "Sun"): "two"},
])
def test_invalid_notes_are_rejected(notes):
    with pytest.raises(ValueError, match="notes"):
        ebertin_structural_picture({"Sun": 0, "Moon": 30}, notes=notes)

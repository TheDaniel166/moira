"""Source replay and geometry checks for Reinhold Ebertin's K 2 cosmogram."""

from dataclasses import FrozenInstanceError, replace
from fractions import Fraction
from math import inf, nextafter

import pytest

from moira import EbertinCosmogram, EbertinOrbPolicy, ebertin_cosmogram
from moira.constants import Body
from moira.facade import ebertin_cosmogram as facade_cosmogram


@pytest.fixture
def fehling_longitudes():
    """Transcribe the zodiac positions in Kosmopathie (1981), p. 115, Fig. 3."""
    printed_degrees_and_minutes = {
        "Sun": (32, 30),           # Taurus 2°30′
        "Moon": (258, 47),         # Sagittarius 18°47′
        "Mercury": (50, 31),       # Taurus 20°31′
        "Venus": (78, 6),          # Gemini 18°06′
        "Mars": (298, 59),         # Capricorn 28°59′
        "Jupiter": (259, 28),      # Sagittarius 19°28′
        "Saturn": (208, 45),       # Libra 28°45′
        "Uranus": (349, 56),       # Pisces 19°56′
        "Neptune": (137, 36),      # Leo 17°36′
        "Pluto": (100, 25),        # Cancer 10°25′
        "North Node": (149, 2),   # Leo 29°02′
        "Asc": (263, 0),           # Sagittarius 23°
        "MC": (203, 0),            # Libra 23°
    }
    return {
        name: Fraction(degrees * 60 + minutes, 60)
        for name, (degrees, minutes) in printed_degrees_and_minutes.items()
    }


def test_fehling_cosmogram_replays_printed_geometry(fehling_longitudes):
    chart = ebertin_cosmogram(fehling_longitudes)
    assert isinstance(chart, EbertinCosmogram)
    assert facade_cosmogram is ebertin_cosmogram
    assert (chart.zodiac_top_deg, chart.dial_top_deg, chart.dial_size_deg) == (90, 0, 90)
    assert chart.node == "North Node"
    assert len(chart.positions) == 13
    assert len(chart.midpoints) == 78
    assert chart.declination_aspects == ()
    assert all(p.declination_deg is None for p in chart.positions)
    positions = {p.name: p for p in chart.positions}
    for name, longitude in fehling_longitudes.items():
        assert positions[name].longitude_deg == float(longitude)

    # The upper-right grouping, the Sun opposite it, and the Mars/Saturn pair.
    dial_degree_minutes = {
        "Venus": (78, 6),
        "Moon": (78, 47),
        "Jupiter": (79, 28),
        "Uranus": (79, 56),
        "Sun": (32, 30),
        "Mars": (28, 59),
        "Saturn": (28, 45),
        "MC": (23, 0),
    }
    for name, (degrees, minutes) in dial_degree_minutes.items():
        assert positions[name].dial_90_deg == float(Fraction(degrees * 60 + minutes, 60))
    with pytest.raises(FrozenInstanceError):
        chart.node = None


def test_fehling_aspects_use_explicit_orbs_without_changing_the_dial(fehling_longitudes):
    chart = ebertin_cosmogram(fehling_longitudes)
    assert chart.orb_policy == EbertinOrbPolicy()
    contacts = {(a.body1, a.body2): (a.angle_deg, a.orb_deg) for a in chart.aspects}
    assert contacts["Moon", "Venus"] == (180, 41 / 60)
    assert contacts["Moon", "Jupiter"] == (0, 41 / 60)
    assert contacts["Jupiter", "Uranus"] == (90, 28 / 60)
    assert contacts["Sun", "Venus"] == (45, 36 / 60)
    assert contacts["Mars", "Saturn"] == (90, 14 / 60)
    assert ("Venus", "Jupiter") not in contacts
    assert ("Venus", "Uranus") not in contacts

    # A wider explicit comparison includes the looser relationships named in
    # the text. The source does not specify an ordinary orb for this example.
    wider_policy = replace(chart.orb_policy, aspect_orb_deg=2.5)
    wider = ebertin_cosmogram(fehling_longitudes, orb_policy=wider_policy)
    assert wider.orb_policy is wider_policy
    assert wider.positions == chart.positions
    assert wider.midpoint_contacts == chart.midpoint_contacts
    contacts = {(a.body1, a.body2): (a.angle_deg, a.orb_deg) for a in wider.aspects}
    assert contacts["Venus", "Jupiter"] == (180, 82 / 60)
    assert contacts["Venus", "Uranus"] == (90, 110 / 60)
    assert contacts["Sun", "Moon"] == (135, 77 / 60)
    assert contacts["Sun", "Jupiter"] == (135, 118 / 60)
    assert contacts["Sun", "Uranus"] == (45, 146 / 60)


def test_fehling_midpoint_picture_retains_both_endpoints(fehling_longitudes):
    chart = ebertin_cosmogram(fehling_longitudes)
    contact = next(
        hit for hit in chart.midpoint_contacts
        if hit.focus == "Venus"
        and (hit.midpoint.body1, hit.midpoint.body2) == ("Moon", "Jupiter")
    )
    assert contact.midpoint.longitude_deg == 259.125
    assert contact.midpoint.opposite_longitude_deg == 79.125
    assert contact.midpoint.dial_90_deg == 79.125
    assert contact.angle_deg == 180
    assert contact.is_direct
    assert contact.orb_deg == 61.5 / 60


@pytest.mark.parametrize("angle", [0, 45, 90, 135, 180])
def test_longitude_aspect_cutoffs_use_exact_input_before_rounding(angle):
    limit = Fraction(1)
    beyond = Fraction(1, 10**24)
    target = angle - limit if angle == 180 else angle + limit
    outside = target - beyond if angle == 180 else target + beyond
    assert float(target) == float(outside)

    at = ebertin_cosmogram({"Sun": 0, "Moon": target})
    assert [(a.angle_deg, a.orb_deg) for a in at.aspects] == [(angle, 1.0)]
    assert ebertin_cosmogram({"Sun": 0, "Moon": outside}).aspects == ()


@pytest.mark.parametrize(("focus", "angle"), [(0, 0), (45, 45), (90, 90), (135, 135), (180, 180)])
def test_midpoints_use_full_zodiac_before_folding(focus, angle):
    longitudes = {"Sun": 350, "Moon": 10, "Mercury": focus}
    chart = ebertin_cosmogram(longitudes)
    pair = chart.midpoints[0]
    assert (pair.longitude_deg, pair.opposite_longitude_deg, pair.dial_90_deg) == (0.0, 180.0, 0.0)
    assert not pair.antipodal
    hits = [hit for hit in chart.midpoint_contacts if hit.midpoint == pair]
    assert len(hits) == 1
    assert hits[0].focus == "Mercury"
    assert hits[0].angle_deg == angle
    assert hits[0].is_direct == (angle in (0, 180))


def test_antipodal_midpoint_stays_unoriented_and_respects_its_own_orb():
    longitudes = {"Sun": 270, "Moon": 90, "Mercury": Fraction(183, 2)}
    chart = ebertin_cosmogram(longitudes)
    pair = chart.midpoints[0]
    assert pair.antipodal
    assert (pair.longitude_deg, pair.opposite_longitude_deg) == (0.0, 180.0)
    hits = [hit for hit in chart.midpoint_contacts if hit.midpoint == pair]
    assert [(h.focus, h.angle_deg, h.orb_deg) for h in hits] == [("Mercury", 90, 1.5)]
    longitudes["Mercury"] = nextafter(91.5, inf)
    assert all(hit.midpoint != pair for hit in ebertin_cosmogram(longitudes).midpoint_contacts)


def test_declination_contacts_keep_hemisphere_and_use_exact_closed_cutoffs():
    longitudes = {"Sun": 0, "Moon": 10, "Mercury": 30, "Venus": 45}
    declinations = {"Sun": 8, "Moon": 9, "Mercury": -9, "Venus": -11}
    chart = ebertin_cosmogram(longitudes, declinations=declinations)
    aspects = {(a.body1, a.body2): a.aspect for a in chart.declination_aspects}
    assert aspects["Sun", "Moon"] == "Parallel"
    assert aspects["Sun", "Mercury"] == "Contra-Parallel"
    assert [p.declination_deg for p in chart.positions] == [8, 9, -9, -11]
    hit = next(
        hit for hit in chart.declination_midpoint_contacts
        if (hit.focus, hit.body1, hit.body2) == ("Moon", "Mercury", "Venus")
    )
    assert (hit.midpoint_magnitude_deg, hit.orb_deg) == (10.0, 1.0)

    declinations["Mercury"] = -9 - Fraction(1, 10**24)
    narrower = ebertin_cosmogram(longitudes, declinations=declinations)
    assert narrower.positions == chart.positions  # Display rounds after admission.
    assert not any(
        (a.body1, a.body2) == ("Sun", "Mercury") for a in narrower.declination_aspects
    )
    assert hit not in narrower.declination_midpoint_contacts


def test_uses_only_selected_factors_and_retains_node_provenance():
    longitudes = {
        "Sun": -1,
        "Asc": 360,
        "MC": 180,
        Body.MEAN_NODE: 11,
        Body.TRUE_NODE: 12,
        "Chiron": 15,
        "Cupido": 2,
        "South Node": 192,
        "House 2": 15,
    }
    with pytest.raises(ValueError, match="choose the node explicitly"):
        ebertin_cosmogram(longitudes)
    with pytest.raises(ValueError, match="supplied True Node, Mean Node or North Node"):
        ebertin_cosmogram(longitudes, node="South Node")
    chart = ebertin_cosmogram(longitudes, node=Body.MEAN_NODE)
    assert chart.node == Body.MEAN_NODE
    assert [(p.name, p.longitude_deg) for p in chart.positions] == [
        ("Sun", 359.0), ("Asc", 0.0), ("MC", 180.0), (Body.MEAN_NODE, 11.0),
    ]
    assert ebertin_cosmogram({"Sun": 0}).node is None


@pytest.mark.parametrize("value", [True, float("nan"), inf, -inf])
def test_rejects_malformed_numbers(value):
    with pytest.raises(ValueError, match="Sun longitude"):
        ebertin_cosmogram({"Sun": value})
    with pytest.raises(ValueError, match="Sun declination"):
        ebertin_cosmogram({"Sun": 0}, declinations={"Sun": value})
    with pytest.raises(ValueError, match="aspect_orb_deg"):
        EbertinOrbPolicy(aspect_orb_deg=value)


def test_rejects_invalid_policy_coordinates_and_empty_cosmogram():
    with pytest.raises(ValueError, match="midpoint_orb_deg must be nonnegative"):
        EbertinOrbPolicy(midpoint_orb_deg=-1)
    with pytest.raises(ValueError, match="between -90 and"):
        ebertin_cosmogram({"Sun": 0}, declinations={"Sun": 91})
    with pytest.raises(ValueError, match="at least one cosmogram factor"):
        ebertin_cosmogram({"Chiron": 0})

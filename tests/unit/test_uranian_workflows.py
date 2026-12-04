"""Primary examples and numerical invariants for Hamburg house and timing work."""

from datetime import datetime, timezone
from fractions import Fraction
from math import inf, nextafter
from types import SimpleNamespace

import pytest

from moira import (
    Moira, UranianEarthYearChart, UranianFactor, UranianHouseAxis, UranianHouseAxisMatch, UranianHouseReflection,
    uranian_activation_search, uranian_discover_axes, uranian_earth_year_chart, uranian_house_profile,
    uranian_picture_profile, uranian_sensitive_point,
)
from moira import uranian_houses
from moira import uranian_timing as timing
from moira.julian import jd_from_datetime


def _jd(*parts):
    return jd_from_datetime(datetime(*parts, tzinfo=timezone.utc))


def test_wittes_printed_earth_year_berlin_meridian_replays_from_angular_inputs():
    # Das Jahreshoroskop der Erde 1922, p. 50. The printed angular Greenwich
    # value is 230°02′. The same page's 15h22m09s converts to 230°32′15″.
    longitude = 13 + 24 / 60
    armc, mc = timing._earth_year_meridian(230 + 2 / 60, 23.45, longitude)
    assert armc == pytest.approx(243 + 26 / 60, abs=1e-12, rel=0)
    assert mc == pytest.approx(245 + 21 / 60, abs=1 / 60, rel=0)
    assert (mc + 180) % 360 == pytest.approx(65 + 21 / 60, abs=1 / 60, rel=0)


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_earth_year_1922_keeps_the_fixed_earth_wheel_and_modern_berlin_meridian(moira_engine):
    chart = moira_engine.uranian_earth_year_chart(1922, 13.4)
    assert isinstance(chart, UranianEarthYearChart)
    assert chart.year == 1922
    assert chart.start_jd_ut1 == pytest.approx(_jd(1921, 12, 22, 9, 7, 23), abs=1 / 86400, rel=0)
    assert chart.end_jd_ut1 == pytest.approx(_jd(1922, 12, 22, 14, 56, 52), abs=1 / 86400, rel=0)
    assert chart.ingress_sun_longitude_deg == pytest.approx(270, abs=1e-6, rel=0)
    for boundary in (chart.start_jd_ut1, chart.end_jd_ut1):
        before, after = (
            timing.planet_at("Sun", boundary + offset / 86400, reader=moira_engine._reader).longitude
            for offset in (-2, 2)
        )
        assert before < 270 < after

    # Witte p. 50, all original ecliptic houses and printed geocentric positions.
    positions = {p.factor: p for p in chart.earth_wheel.placements}
    for name, longitude, house in (
        ("Sun", 270, 4), ("Mercury", 267 + 1 / 60, 3), ("Venus", 258 + 19 / 60, 3),
        ("Mars", 207 + 35 / 60, 1), ("Jupiter", 196 + 10 / 60, 1), ("Saturn", 186 + 59 / 60, 1),
        ("Uranus", 336 + 18 / 60, 6), ("Neptune", 135 + 40 / 60, 11),
        ("Mean Node", 194 + 11 / 60, 1), ("Mean South Node", 14 + 11 / 60, 7),
    ):
        assert positions[name].house == house
        assert positions[name].longitude_deg == pytest.approx(longitude, abs=1.6 / 60, rel=0)
    assert positions["Sun"].longitude_deg == chart.earth_wheel.cusps_deg[3] == 270
    assert positions["Aries Point"].house == 7
    assert chart.earth_wheel.cusps_deg[9] == 90
    assert positions["Moon"].house == 1
    assert ((187 + 12 / 60) - positions["Moon"].longitude_deg) * 60 == pytest.approx(7.30, abs=0.04)
    historic_moon = timing.planet_at("Moon", _jd(1921, 12, 22, 9, 20, 36), reader=moira_engine._reader).longitude
    assert historic_moon == pytest.approx(187 + 12 / 60, abs=1 / 60, rel=0)

    assert chart.greenwich_sidereal_deg == pytest.approx(227.22406, abs=0.0001, rel=0)
    assert chart.local_armc_deg == pytest.approx(240.62406, abs=0.0001, rel=0)
    assert chart.local_mc_deg == pytest.approx(242.68646, abs=0.0001, rel=0)
    assert chart.local_ic_deg == pytest.approx(62.68646, abs=0.0001, rel=0)
    greenwich = chart.at_longitude(0)
    assert greenwich.local_armc_deg == chart.greenwich_sidereal_deg
    assert greenwich.at_longitude(13.4) == chart
    assert greenwich.factors is chart.factors and greenwich.earth_wheel is chart.earth_wheel
    assert chart.at_longitude(180).local_mc_deg == chart.at_longitude(-180).local_mc_deg


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_earth_year_factor_selection_and_adjacent_years(moira_engine):
    previous = moira_engine.uranian_earth_year_chart(1922, factors=())
    chart = moira_engine.uranian_earth_year_chart(1923, -74, factors=("true node", "Cupido"))
    assert previous.end_jd_ut1 == chart.start_jd_ut1
    assert previous.factors == (UranianFactor("Sun", 270),)
    positions = {factor.name: factor.longitude_deg for factor in chart.factors}
    assert set(positions) == {"Sun", "True Node", "True South Node", "Cupido"}
    assert (positions["True South Node"] - positions["True Node"]) % 360 == pytest.approx(180, abs=1e-12, rel=0)
    assert chart.local_armc_deg == pytest.approx((chart.greenwich_sidereal_deg - 74) % 360, abs=1e-12, rel=0)


@pytest.mark.parametrize(("year", "longitude", "factors", "message"), [
    (True, 0, None, "given as an integer"),
    (1922.0, 0, None, "given as an integer"),
    (1922, True, None, "finite number"),
    (1922, inf, None, "finite number"),
    (1922, nextafter(180, inf), None, "longitude must be in"),
    (1922, 0, ("ASC",), "fixed Earth wheel"),
])
def test_earth_year_validates_inputs_before_opening_a_kernel(year, longitude, factors, message, monkeypatch):
    def unexpected_reader():
        pytest.fail("Earth Year acquired a reader for invalid input")

    monkeypatch.setattr(timing, "get_reader", unexpected_reader)
    with pytest.raises(ValueError, match=message):
        uranian_earth_year_chart(year, longitude, factors=factors)


@pytest.fixture
def kroencke_house_example():
    # WSL Anleitg Häuser-Ordnung pp. 2–3, using source longitudes to 1 arcminute.
    # Columns are MC, Earth (WI), Sun, Ascendant, Moon, Node. AP is in Virgo.
    rows = [
        ("MC", 65, 33, 10, 9, 1, 9, 1, 11),
        ("Aries Point", 0, 0, 7, 7, 11, 7, 11, 8),
        ("Sun", 131, 21, 12, 11, 4, 11, 4, 1),
        ("ASC", 161, 30, 1, 12, 5, 1, 5, 2),
        ("Moon", 308, 5, 6, 5, 9, 5, 10, 7),
        ("Mean Node", 124, 14, 11, 11, 3, 11, 3, 1),
        ("Mercury", 157, 17, 1, 12, 4, 12, 4, 2),
        ("Venus", 158, 34, 1, 12, 4, 12, 5, 2),
        ("Mars", 144, 34, 12, 11, 4, 12, 4, 1),
        ("Jupiter", 284, 39, 5, 4, 9, 5, 9, 6),
        ("Saturn", 218, 5, 3, 2, 6, 2, 7, 4),
        ("Uranus", 355, 1, 7, 6, 11, 7, 11, 8),
        ("Neptune", 141, 55, 12, 11, 4, 12, 4, 1),
        ("Pluto", 103, 49, 11, 10, 3, 11, 3, 12),
        ("Cupido", 139, 51, 12, 11, 4, 12, 4, 1),
        ("Hades", 4, 16, 7, 7, 11, 7, 11, 9),
        ("Zeus", 124, 47, 11, 11, 3, 11, 3, 1),
        ("Kronos", 36, 38, 9, 8, 12, 8, 12, 10),
        ("Apollon", 153, 43, 12, 12, 4, 12, 4, 1),
        ("Admetos", 6, 54, 8, 7, 11, 7, 11, 9),
        ("Vulkanus", 70, 32, 10, 9, 1, 9, 2, 11),
        ("Poseidon", 177, 19, 1, 12, 5, 1, 5, 2),
    ]
    positions = {name: degrees + Fraction(minutes, 60) for name, degrees, minutes, *_ in rows}
    profile = uranian_house_profile(positions, obliquity_deg=23.45, meridian_method="equal_ecliptic")
    return rows, positions, profile


def test_all_six_house_columns_of_kroencke_worked_example(kroencke_house_example):
    rows, positions, profile = kroencke_house_example
    columns = ("meridian", "earth", "sun", "ascendant", "moon", "node")
    calculated = {frame.name: tuple(p.house for p in frame.placements) for frame in profile.frames}
    for column, expected in zip(columns, zip(*(row[3:] for row in rows), strict=True), strict=True):
        assert calculated[column] == expected
    assert all(frame.aligned_cusps_deg[9] == 90 for frame in profile.frames)
    # WSL p. 4 includes Sun/Apollon = Mars/Cupido in the first-house search.
    pictures = profile.picture_profile(1, 142.5)
    assert any(
        {frozenset(f.name for f in term.factors) for term in (picture.left, picture.right)}
        == {frozenset(("Sun", "Apollon")), frozenset(("Mars", "Cupido"))}
        for picture in pictures.pictures
    )

    # All four terms from WSL p. 4, using the same 22 printed positions.
    half_sums = {
        ("Apollon", "Sun"): 7 + 32 / 60,
        ("Cupido", "Mars"): 7 + 12.5 / 60,
        ("Neptune", "Neptune"): 6 + 55 / 60,
        ("Apollon", "Poseidon"): 8 + 1 / 60,
    }
    complete, = profile.discover_pictures(1, pairs=half_sums, min_terms=4)
    assert complete.house == 1
    assert complete.meridian_method == "equal_ecliptic"
    assert complete.axis.axis_deg == pytest.approx(7 + 28 / 60, abs=1e-12, rel=0)
    assert complete.axis.span_deg == pytest.approx(1 + 6 / 60, abs=1e-12, rel=0)
    assert (complete.axis.factor_count, complete.axis.operand_count) == (6, 8)
    assert {
        tuple(factor.name for factor in term.factors): term.geometry.dial_longitude_deg
        for term in complete.axis.terms
    } == pytest.approx(half_sums, abs=1e-12, rel=0)
    assert {(placement.factor, placement.frame) for placement in complete.placements} == {
        ("Sun", "node"), ("Apollon", "node"), ("Mars", "node"), ("Cupido", "node"),
        ("Neptune", "node"), ("Poseidon", "meridian"), ("Poseidon", "ascendant"),
    }
    assert all(placement.house == 1 for placement in complete.placements)
    assert any(
        half_sums.keys() <= {tuple(f.name for f in term.factors) for term in picture.axis.terms}
        for picture in profile.discover_pictures(1, min_terms=4)
    )
    with pytest.raises(ValueError, match="Unknown Uranian operand"):
        profile.discover_pictures(1, pairs=(("Sun", "Jupiter"),))

    canonical = uranian_house_profile(positions, obliquity_deg=23.45)
    meridian = next(frame for frame in canonical.frames if frame.name == "meridian")
    assert {
        p.factor for p, expected in zip(meridian.placements, calculated["meridian"], strict=True) if p.house != expected
    } == {"Mean Node", "Hades", "Zeus", "Apollon"}


@pytest.mark.parametrize("meridian_method", ["equatorial", "equal_ecliptic"])
def test_lefeldt_reflection_plate_with_directed_pairs_and_original_wheel_placements(
    kroencke_house_example, meridian_method,
):
    _, positions, _ = kroencke_house_example
    profile = uranian_house_profile(positions, obliquity_deg=23.45, meridian_method=meridian_method)
    # Kröncke, Grundstrukturen, p. 75, after Lefeldt, Methodik I, pp. 132–133.
    expected = {
        "earth": ((1, 9), (2, 8), (3, 7), (4, 6), (5, 5), (11, 11), (12, 10)),
        "meridian": ((1, 12), (2, 11), (3, 10), (4, 9), (5, 8), (6, 7)),
        "sun": ((1, 6), (2, 5), (3, 4), (10, 9), (11, 8), (12, 7)),
        "ascendant": ((2, 2), (3, 1), (4, 12), (5, 11), (6, 10), (7, 9), (8, 8)),
        "moon": ((1, 12), (2, 11), (3, 10), (4, 9), (5, 8), (6, 7)),
        "node": ((2, 2), (3, 1), (4, 12), (5, 11), (6, 10), (7, 9), (8, 8)),
    }
    all_reflections = profile.house_reflections()
    assert len(all_reflections) == 39
    assert tuple(dict.fromkeys(row.frame for row in all_reflections)) == tuple(expected)
    for wheel in profile.frames:
        rows = profile.house_reflections(f" {wheel.name.upper()} ")
        assert rows == tuple(row for row in all_reflections if row.frame == wheel.name)
        assert tuple((row.active_house, row.receiving_house) for row in rows) == expected[wheel.name]
        for row in rows:
            assert isinstance(row, UranianHouseReflection)
            assert row.meridian_method == meridian_method
            assert row.source == "https://www.astrax.de/pdf/AstrologieGrundstrukturen.pdf#page=75"
            assert row.active_placements == tuple(p for p in wheel.placements if p.house == row.active_house)
            assert row.receiving_placements == tuple(p for p in wheel.placements if p.house == row.receiving_house)
    assert any(not row.active_placements or not row.receiving_placements for row in all_reflections)


@pytest.mark.parametrize("frame", [True, "", "planet:Jupiter"])
def test_lefeldt_reflections_require_a_hamburg_wheel_name(kroencke_house_example, frame):
    _, _, profile = kroencke_house_example
    with pytest.raises(ValueError, match="one of the six Hamburg house wheels"):
        profile.house_reflections(frame)


@pytest.mark.parametrize(("frame", "anchor", "pair", "jupiter_longitudes"), [
    ("earth", "Aries Point", (1, 9), (195, 75)),
    ("meridian", "MC", (1, 12), (215, 185)),
    ("sun", "Sun", (1, 6), (5, 155)),
    ("ascendant", "ASC", (3, 1), (55, 115)),
    ("moon", "Moon", (1, 12), (150, 120)),
    ("node", "True Node", (3, 1), (210, 270)),
])
def test_lefeldt_reflection_replays_kroenckes_jupiter_examples(frame, anchor, pair, jupiter_longitudes):
    # Kröncke's six WSL examples put Jupiter in each of the two numbered houses in turn.
    # These interior longitudes instantiate the diagrams using equal 30° wheels.
    positions = {"MC": 110, "ASC": 40, "Sun": 80, "Moon": 45, "True Node": 195}
    for index, jupiter in enumerate(jupiter_longitudes):
        profile = uranian_house_profile(
            {**positions, "Jupiter": jupiter}, obliquity_deg=23.45,
            node_name="True Node", meridian_method="equal_ecliptic",
        )
        row = next(r for r in profile.house_reflections(frame) if (r.active_house, r.receiving_house) == pair)
        reciprocal = next(house for house in pair if house != 1)
        here, there = (1, reciprocal) if index == 0 else (reciprocal, 1)
        placements = row.active_placements if here == row.active_house else row.receiving_placements
        assert any(p.factor == "Jupiter" and p.house == here for p in placements)
        jupiter_wheel = profile.planet_house_frame("Jupiter")
        assert next(p.house for p in jupiter_wheel.placements if p.factor == anchor) == there


@pytest.mark.parametrize("meridian_method", ["equatorial", "equal_ecliptic"])
def test_lefeldt_reflection_carter_positions_and_printed_example_differences(meridian_method):
    # Grundstrukturen p. 37 supplies coordinates; pp. 76–94 supply the worked labels.
    positions = {
        "MC": 115 + Fraction(31, 60), "ASC": 203 + Fraction(29, 60),
        "Sun": 188 + Fraction(191, 3600), "Moon": 253 + Fraction(40, 60),
        "Mean Node": 140 + Fraction(29, 60), "Saturn": 241 + Fraction(56, 60),
        "Mars": 325 + Fraction(53, 60), "Pluto": 103 + Fraction(32, 60),
        "Kronos": 153 + Fraction(58, 60),
    }
    profile = uranian_house_profile(positions, obliquity_deg=23.45, meridian_method=meridian_method)
    # Ordered as comparison factor in the base wheel, then base anchor in the comparison wheel.
    # P. 92's sentence for Node says 12; its calculation and pp. 93–94 give 3.
    cases = (
        ("earth", "Aries Point", "Sun", (1, 9), (1, 9)),
        ("meridian", "MC", "Saturn", (1, 12), (2, 11)),
        ("sun", "Sun", "Pluto", (1, 6), (1, 6)),
        ("ascendant", "ASC", "Saturn", (1, 3), (2, 2)),
        ("moon", "Moon", "Mars", (1, 12), (12, 1)),
        ("node", "Mean Node", "Kronos", (1, 3), (1, 3)),
    )
    for frame, anchor, comparison, printed, calculated in cases:
        pairs = {frozenset((row.active_house, row.receiving_house)) for row in profile.house_reflections(frame)}
        assert frozenset(printed) in pairs
        base_wheel = next(wheel for wheel in profile.frames if wheel.name == frame)
        comparison_wheel = profile.planet_house_frame(comparison)
        observed = (
            next(p.house for p in base_wheel.placements if p.factor == comparison),
            next(p.house for p in comparison_wheel.placements if p.factor == anchor),
        )
        assert observed == calculated
        assert frozenset(observed) in pairs


def test_kroenckes_eighth_house_axis_replays_all_six_ordered_house_labels(kroencke_house_example):
    _, _, profile = kroencke_house_example
    # WSL house manual p. 4, with minute-resolution input positions from pp. 2–3.
    # The program manual pp. 14 and 18 documents an available 1°11′ setting.
    expected = {
        ("Moon", "Mars"): (4, "moon", 22),
        ("Uranus", "Admetos"): (4, "planet:Uranus", 0),
        ("Moon", "Admetos"): (11, "moon", -58),
        ("Uranus", "Neptune"): (8, "planet:Uranus", 0.5),
        ("Neptune", "Poseidon"): (5, "planet:Neptune", 69.5),
        ("Mars", "Saturn"): (6, "planet:Mars", 22),
    }
    seed_pair = ("Uranus", "Admetos")
    axis, = profile.search_cross_house_axes(
        8, seed_pairs=(seed_pair,), pairs=expected, orb_deg=Fraction(71, 60),
    )
    assert isinstance(axis, UranianHouseAxis)
    assert axis.house == 8 and axis.meridian_method == "equal_ecliptic"
    assert axis.seed.geometry.dial_longitude_deg == pytest.approx(57.5 / 60)
    assert {(p.factor, p.frame, p.house) for p in axis.seed_placements} == {
        ("Uranus", "node", 8), ("Admetos", "meridian", 8),
    }
    observed = {}
    for match in axis.matches:
        assert isinstance(match, UranianHouseAxisMatch)
        first, second = (f.name for f in match.term.factors)
        placement = match.relative_placement
        assert placement.factor == second
        assert {p.factor for p in match.placements} == {first, second}
        assert all(len({p.frame for p in match.placements if p.factor == f}) == 6 for f in (first, second))
        observed[first, second] = (placement.house, placement.frame, match.term.geometry.dial_offset_deg * 60)
    assert observed.keys() == expected.keys()
    for pair, (house, frame, offset) in observed.items():
        assert (house, frame) == expected[pair][:2]
        assert offset == pytest.approx(expected[pair][2], abs=1e-12)
    assert axis.matches[1].term == axis.seed

    automatic = profile.search_cross_house_axes(8, orb_deg=Fraction(71, 60))
    assert len(automatic) == 10  # Four distinct eighth-house factors, including self-pairs.
    found = next(result for result in automatic if result.seed == axis.seed)
    assert set(axis.matches) <= set(found.matches)

    strict, = profile.search_cross_house_axes(8, seed_pairs=(seed_pair,), pairs=expected)
    assert {tuple(f.name for f in m.term.factors) for m in strict.matches} == (
        set(expected) - {("Neptune", "Poseidon")}
    )


def test_planet_house_frame_preserves_exact_cusps_and_special_anchors():
    cusp = Fraction(0.2) + 30
    positions = {
        "MC": 100, "Ascendant": 80, "Sun": 140, "Moon": 60, "True Node": 200, "Neptune": 0.2,
        "Before": 30.2, "At": cusp, "After": nextafter(30.2, inf),
    }
    profile = uranian_house_profile(positions, obliquity_deg=23.45, node_name="True Node")
    frame = profile.planet_house_frame(" nEpTuNe ")
    assert (frame.name, frame.anchor_house, frame.cusps_deg[3]) == ("planet:Neptune", 4, 0.2)
    placements = {p.factor: p for p in frame.placements}
    assert placements["Before"].longitude_deg == placements["At"].longitude_deg == frame.cusps_deg[4]
    assert [placements[name].house for name in ("Neptune", "Before", "At", "After")] == [4, 4, 5, 5]
    for name, existing in zip(("Aries Point", "MC", "Sun", "ASC", "Moon", " true node "), profile.frames, strict=True):
        assert profile.planet_house_frame(name) is existing
    with pytest.raises(ValueError, match="Unknown Uranian house anchor"):
        profile.planet_house_frame("Jupiter")


def test_cross_house_fixed_orb_and_ordered_pairs_preserve_exact_coordinates():
    unit = 2.0**-48
    positions = {
        "MC": 255, "ASC": 345, "Sun": 30, "Moon": 255, "Mean Node": 345,
        "A": -unit, "B": 1.0 - unit, "C": -1.0 - 2*unit, "D": -1.0,
    }
    profile = uranian_house_profile(positions, obliquity_deg=23.45)
    pairs = (("B", "B"), ("C", "C"), ("D", "D"))
    below, boundary = (
        profile.search_cross_house_axes(1, seed_pairs=(("A", "A"),), pairs=pairs, orb_deg=orb)[0]
        for orb in (nextafter(1.0, 0), 1.0)
    )
    assert [m.term.factors[0].name for m in below.matches] == ["D"]
    assert [m.term.factors[0].name for m in boundary.matches] == ["B", "D"]
    assert boundary.matches[0].term.geometry.dial_offset_deg == 1.0
    assert len(boundary.seed_placements) == len(set(boundary.seed_placements))

    axis, = profile.search_cross_house_axes(
        1, seed_pairs=(("A", "B"),), pairs=(("A", "B"), ("B", "A"), (" a ", " b ")), orb_deg=0,
    )
    assert len(axis.matches) == 2
    assert [(m.relative_placement.frame, m.relative_placement.house) for m in axis.matches] == [
        ("planet:A", 4), ("planet:B", 3),
    ]
    assert axis.matches[0].term.geometry == axis.matches[1].term.geometry


def test_cross_house_full_wheel_matches_both_ends_of_distinct_pairs():
    positions = {"MC": 95, "ASC": 185, "Sun": 10, "Moon": 110, "Mean Node": 185, "A": 200, "B": 20, "Jupiter": 30}
    profile = uranian_house_profile(positions, obliquity_deg=23.45)
    axis, = profile.search_cross_house_axes(
        1, seed_pairs=(("A", "A"),), pairs=(("Sun", "Jupiter"), ("B", "B")), dial_deg=360, orb_deg=0,
    )
    match, = axis.matches
    assert match.term.geometry.longitude_deg == 20
    assert match.term.geometry.matched_longitude_deg == 200
    assert (match.relative_placement.factor, match.relative_placement.house) == ("Jupiter", 4)


@pytest.mark.parametrize("seed_pair", [("A", "B"), ("B", "A")])
def test_cross_house_search_matches_both_ends_of_full_wheel_seed(seed_pair):
    positions = {
        "MC": 270, "ASC": 0, "Sun": 0, "Moon": 270, "Mean Node": 185, "A": 0, "B": 20,
        "C": 10, "D": 190, "E": 11, "F": 191, "G": nextafter(191, inf),
    }
    profile = uranian_house_profile(positions, obliquity_deg=23.45)
    pairs = [(name, name) for name in "CDEFG"] + [("A", "B")]
    for orb, expected in (
        (0, {"C": (10, 0), "D": (190, 0), "A": (10, 0)}),
        (nextafter(1.0, 0), {"C": (10, 0), "D": (190, 0), "A": (10, 0)}),
        (1, {"C": (10, 0), "D": (190, 0), "E": (10, 1), "F": (190, 1), "A": (10, 0)}),
    ):
        result, = profile.search_cross_house_axes(
            1, seed_pairs=[seed_pair], pairs=pairs, dial_deg=360, orb_deg=orb,
        )
        assert tuple(f.name for f in result.seed.factors) == seed_pair
        assert result.seed.geometry.longitude_deg == 10
        matched = {m.term.factors[0].name: m for m in result.matches}
        assert matched.keys() == expected.keys()
        for name, (seed_end, offset) in expected.items():
            match = matched[name]
            assert match.seed_longitude_deg == seed_end
            assert match.term.geometry.matched_longitude_deg == seed_end + offset
            assert match.term.geometry.dial_offset_deg == offset


def test_cross_house_recovers_selected_true_node_from_older_profile():
    positions = {"MC": 270, "ASC": 0, "Sun": 0, "Moon": 270, "True Node": 10, "Mean Node": 80, "Mars": 20}
    fresh = uranian_house_profile(positions, obliquity_deg=23.45, node_name="True Node")
    restored = object.__new__(type(fresh))
    # The slotted dataclass pickle from before _node_key and _longitude_ratios.
    restored.__setstate__([fresh.frames, fresh.meridian_method, fresh.sources])
    assert restored.planet_house_frame("True Node") == fresh.planet_house_frame("True Node")
    assert restored.planet_house_frame("Mean Node") == fresh.planet_house_frame("Mean Node")

    seed = (("True Node", "Mars"),)
    found, = restored.search_cross_house_axes(1, seed_pairs=seed, pairs=seed, orb_deg=0)
    match, = found.matches
    assert (match.relative_placement.frame, match.relative_placement.house) == ("node", 1)
    assert restored.search_cross_house_axes(1) == fresh.search_cross_house_axes(1)


def test_cross_house_ambiguous_older_node_evidence_preserves_known_wheels():
    positions = {"MC": 270, "ASC": 0, "Sun": 0, "Moon": 270, "True Node": 10, "Mean Node": 10, "Mars": 20}
    fresh = uranian_house_profile(positions, obliquity_deg=23.45, node_name="True Node")
    restored = type(fresh)(fresh.frames, fresh.meridian_method)
    assert fresh.planet_house_frame("True Node").name == "node"
    assert restored.planet_house_frame("Mars").name == "planet:Mars"
    with pytest.raises(ValueError, match="selected node.*ambiguous"):
        restored.planet_house_frame("True Node")
    with pytest.raises(ValueError, match="selected node.*ambiguous"):
        restored.search_cross_house_axes(1)
    fixed_pairs = (("Mars", "Mars"),)
    result, = restored.search_cross_house_axes(1, seed_pairs=fixed_pairs, pairs=fixed_pairs, orb_deg=0)
    assert result.matches[0].relative_placement.house == 4


def test_cross_house_empty_seed_search_skips_midpoint_generation(monkeypatch):
    positions = {"MC": 270, "ASC": 0, "Sun": 0, "Moon": 270, "Mean Node": 0, "A": 10, "B": 20}
    profile = uranian_house_profile(positions, obliquity_deg=23.45)

    def unexpected_midpoint(*args):
        pytest.fail("An empty seed search must not calculate midpoints")

    monkeypatch.setattr(uranian_houses, "_midpoint", unexpected_midpoint)
    assert profile.search_cross_house_axes(1, seed_pairs=iter(())) == ()
    assert profile.placements_in_house(6) == ()
    assert profile.search_cross_house_axes(6) == ()
    with pytest.raises(ValueError, match="Unknown Uranian operand 'Missing' in the chart"):
        profile.search_cross_house_axes(1, seed_pairs=(), pairs=(("Missing", "A"),))


@pytest.mark.parametrize("argument", ["pairs", "seed_pairs"])
def test_cross_house_search_validates_pair_structure_and_seed_membership(kroencke_house_example, argument):
    _, _, profile = kroencke_house_example
    with pytest.raises(ValueError, match="pairs.*two nonempty factor names"):
        profile.search_cross_house_axes(8, **{argument: ("UR",)})
    with pytest.raises(ValueError, match="Unknown Uranian operand 'Moon' in house 8"):
        profile.search_cross_house_axes(8, seed_pairs=(("Moon", "Mars"),))


def test_equatorial_cusps_replay_wittes_natal_meridian_table():
    # Witte 1923, Der progressive Meridian während eines Jahres, pp. 35–36.
    # Supply his printed MC and period obliquity. Printed cusps are to 1′.
    positions = {"MC": 277.25, "Sun": 306 + 58 / 60, "Moon": 234 + 22 / 60, "ASC": 19.4, "Mean Node": 331}
    profile = uranian_house_profile(positions, obliquity_deg=23.45)
    meridian = next(frame for frame in profile.frames if frame.name == "meridian")
    expected = (
        (8, 36), (40, 19), (69, 34), (97, 15), (125, 32), (156, 7),
        (188, 36), (220, 19), (249, 34), (277, 15), (305, 32), (336, 7),
    )
    assert meridian.cusps_deg == pytest.approx(tuple(d + m / 60 for d, m in expected), abs=1 / 60)
    assert next(p.house for p in meridian.placements if p.factor == "MC") == 10


def test_house_boundary_and_node_selection():
    positions = {"MC": 110, "Sun": 31, "Moon": 200, "ASC": 30, "True Node": 50,
                 "Before ASC": nextafter(30, 0), "At next cusp": 60}
    profile = uranian_house_profile(positions, obliquity_deg=23.45, node_name="True Node")
    asc = next(frame for frame in profile.frames if frame.name == "ascendant")
    places = {p.factor: p.house for p in asc.placements}
    assert (places["Before ASC"], places["ASC"], places["At next cusp"]) == (12, 1, 2)
    with pytest.raises(ValueError, match="missing required"):
        uranian_house_profile(positions, obliquity_deg=23.45)
    with pytest.raises(ValueError, match="obliquity"):
        uranian_house_profile(positions, obliquity_deg=True, node_name="True Node")
    with pytest.raises(ValueError, match="integer"):
        profile.placements_in_house(True)


def test_meridian_ic_and_aligned_aries_keep_half_open_boundaries():
    positions = {"MC": 19, "IC": 199, "Before IC": nextafter(199, 0), "Sun": 45,
                 "Moon": 90, "ASC": 22, "Mean Node": 45}
    for meridian_method in ("equatorial", "equal_ecliptic"):
        profile = uranian_house_profile(positions, obliquity_deg=23.45, meridian_method=meridian_method)
        meridian = next(frame for frame in profile.frames if frame.name == "meridian")
        assert meridian.cusps_deg[3] == 199
        houses = {p.factor: p.house for p in meridian.placements}
        assert (houses["Before IC"], houses["IC"], houses["MC"]) == (3, 4, 10)

    positions["MC"] = nextafter(90, inf)
    profile = uranian_house_profile(positions, obliquity_deg=23.45)
    meridian = next(frame for frame in profile.frames if frame.name == "meridian")
    aries = next(p for p in meridian.placements if p.factor == "Aries Point")
    assert aries.aligned_longitude_deg == nextafter(360, 0)
    assert all(0 <= cusp < 360 for frame in profile.frames for cusp in frame.aligned_cusps_deg)
    assert all(0 <= p.aligned_longitude_deg < 360 for frame in profile.frames for p in frame.placements)


@pytest.mark.parametrize(
    ("b_longitude", "expected"),
    [
        (-2.0, (True, True, True)),
        (2.0 - 2.0**-48, (False, True, True)),
        (-2.0 - 2.0**-47, (False, False, False)),
    ],
    ids=("inside", "exact", "outside"),
)
def test_house_discovery_compares_original_longitudes_at_exact_orb(b_longitude, expected):
    # A is closer to 0° than to the largest display float below 360°.
    positions = {
        "MC": 255, "ASC": 345, "Sun": 0, "Moon": 255, "Mean Node": 345,
        "A": -2.0**-48, "B": b_longitude,
    }
    profile = uranian_house_profile(positions, obliquity_deg=23.45)
    pairs = (("A", "A"), ("B", "B"))
    orbs = (nextafter(1.0, 0), 1.0, nextafter(1.0, inf))
    assert tuple(bool(profile.discover_pictures(1, pairs=pairs, orb_deg=orb)) for orb in orbs) == expected


@pytest.mark.parametrize("meridian_method", ["equatorial", "equal_ecliptic"])
def test_house_discovery_uses_exact_ascendant_cusp_for_provenance(meridian_method):
    cusp = Fraction(0.2) + 30
    positions = {
        "MC": 100, "ASC": 0.2, "Sun": 80, "Moon": 90, "Mean Node": 200,
        "Before": 30.2, "At": cusp, "After": nextafter(30.2, inf), "Reference": 31,
    }
    profile = uranian_house_profile(positions, obliquity_deg=23.45, meridian_method=meridian_method)
    ascendant = next(frame for frame in profile.frames if frame.name == "ascendant")
    placements = {p.factor: p for p in ascendant.placements}
    assert placements["Before"].longitude_deg == placements["At"].longitude_deg == ascendant.cusps_deg[1]
    assert [placements[name].house for name in ("Before", "At", "After")] == [1, 2, 2]
    picture, = profile.discover_pictures(2, pairs=(("Before", "Before"), ("Reference", "Reference")))
    assert {(p.factor, p.frame) for p in picture.placements} == {
        ("Before", "sun"), ("Reference", "sun"), ("Reference", "ascendant"),
    }


@pytest.mark.parametrize("meridian_method", ["equatorial", "equal_ecliptic"])
def test_meridian_ic_uses_exact_opposition_for_house_membership(meridian_method):
    ic = Fraction(0.2) + 180
    positions = {
        "MC": 0.2, "ASC": 40, "Sun": 80, "Moon": 90, "Mean Node": 200,
        "Before": float(ic), "At": ic, "After": nextafter(float(ic), inf),
    }
    profile = uranian_house_profile(positions, obliquity_deg=23.45, meridian_method=meridian_method)
    meridian = next(frame for frame in profile.frames if frame.name == "meridian")
    placements = {p.factor: p for p in meridian.placements}
    assert placements["Before"].longitude_deg == placements["At"].longitude_deg == meridian.cusps_deg[3]
    assert [placements[name].house for name in ("Before", "At", "After")] == [3, 4, 4]


@pytest.mark.parametrize(
    "pairs",
    [("AB", ("A", "A")), [b"AB"], [{"A": 0, "B": 1}], [("A",)], [("A", "B", "A")],
     [None], [False], [("A", False)], [("A", "")], "", True],
)
def test_house_discovery_rejects_malformed_pairs(pairs):
    positions = {"MC": 270, "ASC": 0, "Sun": 0, "Moon": 270, "Mean Node": 0, "A": 7, "B": 8}
    profile = uranian_house_profile(positions, obliquity_deg=23.45)
    with pytest.raises(ValueError, match="pairs.*two nonempty factor names"):
        profile.discover_pictures(1, pairs=pairs)


def test_house_discovery_accepts_pair_iterables_and_deduplicates_reversals():
    positions = {"MC": 270, "ASC": 0, "Sun": 0, "Moon": 270, "Mean Node": 0, "A": 7, "B": 8}
    profile = uranian_house_profile(positions, obliquity_deg=23.45)
    picture, = profile.discover_pictures(1, pairs=iter(([" a ", "b"], ("B", "A"), ("A", "A"))))
    assert [tuple(f.name for f in term.factors) for term in picture.axis.terms] == [("A", "A"), ("A", "B")]


def test_wittes_fifth_factor_and_third_midpoint_rules():
    # Exact numerical instantiation of the two constructions on Witte 1924 p. 16.
    positions = (("A", 20), ("B", 100), ("C", 45), ("D", 75), ("E", 53), ("F", 67))
    natal = [UranianFactor(name, longitude) for name, longitude in positions]
    moving = UranianFactor("A", 60, "progressed")
    profile = uranian_picture_profile(60, [*natal, moving], dial_deg=360, orb_deg=0)
    five = [group for group in profile.groups if group.factor_count == 5]
    six = [group for group in profile.groups if group.factor_count == 6]
    assert len(five) == 3
    assert all(len(g.activations) == 1 and g.activations[0].factors == (moving,) for g in five)
    assert len(six) == 1
    assert {frozenset(f.name for f in term.factors) for term in six[0].terms} == {
        frozenset("AB"), frozenset("CD"), frozenset("EF"),
    }
    assert not six[0].activations and six[0].max_pair_orb_deg == 0

    directed_f = UranianFactor("F", 67, "directed")
    groups = uranian_picture_profile(60, [*natal[:5], directed_f], dial_deg=360, orb_deg=0).groups
    active, = groups
    activation, = active.activations
    assert active.factor_count == 6 and activation.factors == (natal[4], directed_f)


def test_higher_order_group_requires_disjoint_pairwise_matches():
    natal = [UranianFactor(n, lon) for n, lon in zip("ABCD", (10, 108, 35, 85), strict=True)]
    inside = UranianFactor("Transit", 60, "transiting")
    outside = UranianFactor("Transit", nextafter(60, 61), "transiting")
    assert len(uranian_picture_profile(60, [*natal, inside], orb_deg=1).groups) == 1
    assert not uranian_picture_profile(60, [*natal, outside], orb_deg=1).groups
    assert not uranian_picture_profile(60, [*natal, UranianFactor("Stationary", 60)], orb_deg=1).groups


def test_wittes_1925_common_axis_is_discovered_from_the_printed_operands():
    # Witte, Direktionen und Planetenbilder p. 53. The diagram puts the
    # directed Sun and Saturn outside the natal Jupiter and Saturn. Use
    # the natal longitudes and 62°23′ arc printed in his 1923 paper, pp.
    # 35–36. At that input precision the inferred center is 10°22′45″,
    # which rounds to Witte's 10°23′ on both axis ends.
    sun = 306 + Fraction(58, 60)
    arc = 62 + Fraction(23, 60)
    saturn = UranianFactor("Saturn", 129 + Fraction(3, 60))
    factors = (
        UranianFactor("Sun", (sun + arc) % 360, "directed"),
        UranianFactor("Saturn", saturn.longitude_deg + arc, "directed"),
        UranianFactor("Jupiter", 71 + Fraction(41, 60)),
        saturn,
    )
    axes = uranian_discover_axes(factors, dial_deg=360, orb_deg=Fraction(1, 60))
    assert len(axes) == 2
    for axis, sign_start in zip(axes, (90, 270), strict=True):
        assert axis.axis_deg == pytest.approx(sign_start + 10 + 22.75 / 60, abs=1e-12, rel=0)
        assert axis.axis_deg == pytest.approx(sign_start + 10 + 23 / 60, abs=16 / 3600, rel=0)
        assert axis.span_deg == pytest.approx(1.5 / 60, abs=1e-12, rel=0)
        assert (axis.factor_count, axis.operand_count) == (4, 4)
        inner, outer = axis.terms
        assert inner.factors == (factors[2], saturn)
        assert outer.factors == (factors[1], factors[0])
        assert (inner.geometry.matched_longitude_deg, outer.geometry.matched_longitude_deg) == pytest.approx(
            (sign_start + 10 + 22 / 60, sign_start + 10 + 23.5 / 60), abs=1e-12, rel=0,
        )


def test_discovered_axis_wraps_and_includes_exact_orb_boundary():
    left, right = UranianFactor("Left", 359.75), UranianFactor("Right", 0.25)
    pairs = (left, left), (right, right)
    axis, = uranian_discover_axes([right, left], pairs=pairs, dial_deg=90, orb_deg=0.25)
    assert (axis.axis_deg, axis.span_deg) == (0, 0.5)
    assert tuple(term.geometry.dial_offset_deg for term in axis.terms) == (-0.25, 0.25)
    assert uranian_discover_axes([left, right], pairs=reversed(pairs), dial_deg=90, orb_deg=0.25) == (axis,)
    assert not uranian_discover_axes([left, right], pairs=pairs, dial_deg=90, orb_deg=nextafter(0.25, 0))


def test_discovery_returns_maximal_arcs_without_chaining_through_outliers():
    factors = tuple(UranianFactor(name, lon) for name, lon in zip("ABC", (20, 21, 22), strict=True))
    pairs = tuple((factor, factor) for factor in factors)
    groups = uranian_discover_axes(factors, pairs=pairs, orb_deg=0.5)
    assert [axis.axis_deg for axis in groups] == [20.5, 21.5]
    assert [[term.factors[0].name for term in axis.terms] for axis in groups] == [list("AB"), list("BC")]
    assert not uranian_discover_axes(factors, pairs=pairs, orb_deg=0.5, min_terms=3)
    assert not uranian_discover_axes(factors, pairs=[factors[:2], factors[1::-1]], orb_deg=0)
    engine = Moira.__new__(Moira)
    engine._reader_obj = None
    assert engine.uranian_discover_axes(factors, pairs=pairs, orb_deg=0.5) == groups


def test_discovered_axis_validates_orb_and_operand_identity():
    a, b = UranianFactor("A", 15), UranianFactor("B", 16)
    with pytest.raises(ValueError, match="quarter of the dial"):
        uranian_discover_axes([a, b], dial_deg=90, orb_deg=22.5)
    with pytest.raises(ValueError, match="min_terms"):
        uranian_discover_axes([a, b], min_terms=True)
    with pytest.raises(ValueError, match="Unknown Uranian operand"):
        uranian_discover_axes([a, b], pairs=[(a, UranianFactor("A", 15, "directed"))])
    with pytest.raises(ValueError, match="conflicts"):
        uranian_discover_axes([a, b], pairs=[(a, UranianFactor("B", 17))])


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_kroenckes_1881_four_layer_chart(moira_engine):
    # Kröncke, Prognose Ablauf, pp. 9–10. Rounded historical plot coordinates
    # and the modern UT1/DE441 route are compared to 10 arcminutes on 22.5°.
    birth = _jd(1859, 1, 27, 9, 13, 5)
    event = _jd(1881, 2, 27, 12)
    forecast = moira_engine.uranian_forecast_profile(
        birth, event, 52.5, 13.5, factors=("Sun", "Moon", "MC", "Mean Node", "Cupido"),
    )
    chart = forecast.picture_profile
    assert chart.dial_deg == 22.5
    assert chart.axis_factor == next(f for f in forecast.progressed if f.name == "MC")
    assert chart.axis_factor.longitude_deg % 22.5 == pytest.approx(13 + 51 / 60 + 7 / 3600, abs=10 / 60)
    for layer, points in (("natal", forecast.natal), ("progressed", forecast.progressed),
                          ("directed", forecast.directed), ("transiting", forecast.transiting)):
        assert len(points) == 5 and all(point.layer == layer for point in points)
    for radix, arc in zip(forecast.natal, forecast.directed, strict=True):
        assert (arc.longitude_deg - radix.longitude_deg) % 360 == pytest.approx(forecast.solar_arc_deg)
    assert forecast.directed[0].longitude_deg == pytest.approx(forecast.progressed[0].longitude_deg)
    assert forecast.directed[1].longitude_deg != pytest.approx(forecast.progressed[1].longitude_deg)
    assert forecast.transiting[0].longitude_deg % 22.5 == pytest.approx(1.57, abs=0.03)


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_wittes_1881_daily_meridian_and_solar_shortcut(moira_engine):
    # Witte 1921, Das Tageshoroskop mit dem persönlichen Meridian, pp. 108–109.
    # DE441/modern mean sidereal reduction vs. printed minutes and interpolation.
    birth = _jd(1859, 1, 27, 9, 13, 5)
    event = _jd(1881, 2, 27, 12)
    result = moira_engine.uranian_personal_daily_horoscope(birth, event, 52.5, 13.5, factors=("Sun",))
    early = moira_engine.uranian_personal_daily_horoscope(birth, event - 0.3, 52.5, 13.5, factors=("Sun",))
    assert result == early
    assert result.sidereal_ephemeris_year == 1919
    assert result.day_sidereal_arc_deg == pytest.approx(30 + 33 / 60, abs=1 / 60)
    assert result.personal_armc_deg == pytest.approx(330 + 13 / 60, abs=3 / 60)
    assert result.personal_mc_deg == pytest.approx(328 + 2 / 60, abs=3 / 60)
    assert result.solar_shortcut_mc_deg == pytest.approx(331 + 44 / 60, abs=10 / 60)


@pytest.mark.requires_ephemeris(content_identity="DE441")
@pytest.mark.parametrize(("birth", "dates"), [
    ((1990, 1, 27), [(2024, 2, 28), (2024, 2, 29), (2024, 3, 1), (2024, 3, 2)]),
    ((1992, 2, 29), [(2023, 2, 27), (2023, 2, 28), (2023, 3, 1), (2023, 3, 2)]),
])
def test_daily_meridian_advances_once_per_civil_day(moira_engine, birth, dates):
    charts = [
        moira_engine.uranian_personal_daily_horoscope(_jd(*birth), _jd(*date), 52.5, 13.5, factors=("Sun",))
        for date in dates
    ]
    assert {chart.sidereal_ephemeris_year for chart in charts} == {1920}
    steps = [(b.personal_armc_deg - a.personal_armc_deg) % 360 for a, b in zip(charts, charts[1:])]
    # The reference daily sidereal gain plus one civil day's symbolic advance
    # is about 0.98835°. Allow 0.0001° for the changed progression epoch.
    assert steps == pytest.approx([0.98835] * 3, abs=0.0001, rel=0)


def test_activation_recovers_multiple_passes_and_three_orb_windows(monkeypatch):
    natal = _jd(2000, 1, 1)
    fixed_reader = object()

    def longitude(name, jd, reader):
        assert name == "Mercury" and reader is fixed_reader
        x = jd - natal
        return SimpleNamespace(longitude=(x - 1) * (x - 2) * (x - 3) % 360)

    monkeypatch.setattr(timing, "planet_at", longitude)
    activation = uranian_activation_search(
        0, ("Mercury",), natal, natal + 4, natal_jd_ut1=natal,
        latitude_deg=0, longitude_deg=0, dial_deg=360, orb_deg=0.05, reader=fixed_reader,
    )
    assert activation.complete
    assert [p.jd_ut1 for p in activation.passes] == pytest.approx([natal + 1, natal + 2, natal + 3], abs=4e-6, rel=0)
    assert [p.motion for p in activation.passes] == ["direct", "retrograde", "direct"]
    assert len(activation.windows) == 3
    for window, contact in zip(activation.windows, activation.passes, strict=True):
        assert window.start_jd_ut1 < contact.jd_ut1 < window.end_jd_ut1
        assert (window.entry_status, window.exit_status) == ("found", "found")


def test_full_wheel_midpoint_wrap_contact_and_budget(monkeypatch):
    natal = _jd(2000, 1, 1)
    monkeypatch.setattr(timing, "_observed", lambda jd, *_: {"Sun": (358 + 4 * (jd - natal)) % 360, "Moon": 0})
    a, b, c = (UranianFactor(n, lon) for n, lon in zip("ABC", (170, 30, 20), strict=True))
    target = uranian_sensitive_point(a, b, c)
    options = dict(natal_jd_ut1=natal, latitude_deg=0, longitude_deg=0, dial_deg=360, orb_deg=0,
                   reader=object())
    search = uranian_activation_search(target, ("Sun", "Moon"), natal, natal + 1, **options)
    assert search.complete
    contact, = search.passes
    assert contact.jd_ut1 == pytest.approx(natal + 0.5, abs=4e-6, rel=0)
    window, = search.windows
    assert window.start_jd_ut1 == window.end_jd_ut1 == contact.jd_ut1
    limited = uranian_activation_search(target, ("Sun", "Moon"), natal, natal + 1, max_evaluations=1, **options)
    assert not limited.complete and limited.reasons == ("search_budget_exhausted",)

    axis_profile = uranian_picture_profile(
        180, [UranianFactor("A", 190), UranianFactor("B", 170)], dial_deg=360, orb_deg=0,
    )
    midpoint, = axis_profile.terms
    fixed_midpoint = uranian_activation_search(midpoint, ("Sun",), natal, natal + 1, **options)
    assert fixed_midpoint.complete
    opposite, = fixed_midpoint.passes
    assert opposite.jd_ut1 == pytest.approx(natal + 0.5, abs=4e-6, rel=0)


def test_progressed_and_directed_searches_track_different_motions(monkeypatch):
    natal = _jd(2000, 1, 1)

    def longitude(name, jd, reader):
        elapsed = jd - natal
        position = 360 * elapsed if name == "Sun" else 50 + 720 * elapsed
        return SimpleNamespace(longitude=position % 360)

    monkeypatch.setattr(timing, "greenwich_mean_sidereal_time", lambda jd: (jd - natal) % 360)
    monkeypatch.setattr(timing, "planet_at", longitude)
    monkeypatch.setattr(timing, "all_planets_at", lambda jd, bodies, reader: {
        name: longitude(name, jd, reader) for name in bodies
    })
    options = dict(
        natal_jd_ut1=natal, latitude_deg=0, longitude_deg=0, dial_deg=360, orb_deg=0, reader=object(),
    )
    for layer, offset in (("progressed", 1), ("directed", 2)):
        result = uranian_activation_search(52, ("Mercury",), natal, natal + 3, layer=layer, **options)
        assert result.complete
        contact, = result.passes
        assert contact.jd_ut1 == pytest.approx(natal + offset, abs=4e-6, rel=0)


@pytest.mark.parametrize(("movers", "expected"), [(("ASC",), 8), (("ASC", "Sun"), 4)])
def test_unfolded_fast_sweep_recovers_all_dial_passes(monkeypatch, movers, expected):
    day = _jd(2000, 1, 1)

    def observe(jd, *_):
        x = min(1, max(0, ((jd - day) * 86400 - 60) / 700))
        positions = {"ASC": (270.5 + 180 * x * x * (3 - 2 * x)) % 360, "Sun": 0}
        return {name: positions[name] for name in movers}

    monkeypatch.setattr(timing, "_observed", observe)
    result = uranian_activation_search(
        11.25, movers, day, day + 1600 / 86400, natal_jd_ut1=day,
        latitude_deg=0, longitude_deg=0, dial_deg=22.5, orb_deg=0.2, reader=object(),
    )
    assert result.complete
    assert len(result.passes) == len(result.windows) == expected
    for contact, window in zip(result.passes, result.windows, strict=True):
        assert contact.motion == "direct"
        assert contact.residual_deg <= 2e-5
        assert window.start_jd_ut1 < contact.jd_ut1 < window.end_jd_ut1


def test_polar_circle_sweep_does_not_claim_complete_empty_coverage():
    # The canonical Ascendant traverses eight dial targets in this interval.
    # At the abruptest part, available UT1 floats can be too coarse to meet
    # the angular error bound for some crossings.
    result = uranian_activation_search(
        11.25, ("ASC",), 2451544.9949421296, 2451545.0075578704, natal_jd_ut1=2450500,
        latitude_deg=66.56222317063404, longitude_deg=-10.457072358366702,
        dial_deg=22.5, orb_deg=0.2, reader=object(),
    )
    assert len(result.passes) <= 8
    if result.complete:
        assert len(result.passes) == 8
    else:
        assert set(result.reasons) & {"unresolved_exact_root", "unresolved_orb_boundary", "subdivision_depth_exhausted"}


@pytest.mark.parametrize(("minimum", "window_count"), [(1.125, 1), (nextafter(1.125, inf), 0)])
def test_stationary_orb_tangent_has_an_inclusive_boundary(monkeypatch, minimum, window_count):
    day = _jd(2000, 1, 1)
    monkeypatch.setattr(timing, "planet_at", lambda name, jd, reader: SimpleNamespace(
        longitude=minimum + (jd - day - 0.5) ** 2,
    ))
    result = uranian_activation_search(
        1, ("Mercury",), day, day + 1, natal_jd_ut1=day, latitude_deg=0,
        longitude_deg=0, dial_deg=360, orb_deg=0.125, reader=object(),
    )
    assert result.complete
    assert len(result.windows) == window_count
    if window_count:
        window, = result.windows
        assert window.start_jd_ut1 == window.end_jd_ut1 == day + 0.5


@pytest.mark.parametrize("orb", [1e-6, 1e-12])
def test_narrow_window_is_witnessed_or_marked_unresolved(monkeypatch, orb):
    day = _jd(2000, 1, 1)

    def longitude(jd):
        return 60 + 15 * (jd - day - 0.543211)

    monkeypatch.setattr(timing, "planet_at", lambda name, jd, reader: SimpleNamespace(longitude=longitude(jd)))
    result = uranian_activation_search(
        60, ("Mercury",), day, day + 1, natal_jd_ut1=day, latitude_deg=0, longitude_deg=0,
        dial_deg=360, orb_deg=orb, reader=object(),
    )
    if orb == 1e-12:
        assert not result.complete and "unresolved_exact_root" in result.reasons
        assert not result.passes and not result.windows
    else:
        assert result.complete
        contact, = result.passes
        window, = result.windows
        assert window.start_jd_ut1 < contact.jd_ut1 < window.end_jd_ut1
        assert contact.residual_deg <= orb
        assert all(abs(longitude(jd) - 60) <= orb for jd in (window.start_jd_ut1, window.end_jd_ut1))


def test_narrow_retrograde_window_resolves_both_dial_edges(monkeypatch):
    day = _jd(2000, 1, 1)
    crossing = 2451544.6019611056
    orb = 1e-5
    monkeypatch.setattr(timing, "planet_at", lambda name, jd, reader: SimpleNamespace(
        longitude=225 - 15 * (jd - crossing),
    ))
    result = uranian_activation_search(
        0, ("Mercury",), day + 0.08, day + 0.12, natal_jd_ut1=day,
        latitude_deg=0, longitude_deg=0, dial_deg=45, orb_deg=orb, reader=object(),
    )
    assert result.complete
    contact, = result.passes
    window, = result.windows
    assert contact.motion == "retrograde"
    # The linear motion crosses each signed edge at center ± orb / rate.
    limit = orb / 15
    assert crossing - limit <= window.start_jd_ut1 < crossing < window.end_jd_ut1 <= crossing + limit
    assert window.end_jd_ut1 - window.start_jd_ut1 > limit


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_mercury_station_just_outside_orb_returns_no_window(moira_engine):
    # Direct DE441 evaluation at the 2024-08-05 station bounds the closest
    # separation at 0.100010° in this three-day window.
    target = 154.20461141027835
    closest = timing.planet_at("Mercury", 2460527.7056220435, reader=moira_engine._reader).longitude
    assert target - closest == pytest.approx(0.10001, abs=1e-7)
    result = moira_engine.uranian_activation_search(
        target, ("Mercury",), _jd(2024, 8, 4), _jd(2024, 8, 7), natal_jd_ut1=_jd(2000, 1, 1),
        latitude_deg=0, longitude_deg=0, dial_deg=360, orb_deg=0.1,
    )
    assert result.complete
    assert not result.passes and not result.windows


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_mercury_activation_tracks_direct_retrograde_and_direct_passes(moira_engine):
    birth = _jd(2000, 1, 1)
    result = moira_engine.uranian_activation_search(
        152, ("Mercury",), _jd(2024, 7, 23), _jd(2024, 9, 16), natal_jd_ut1=birth,
        latitude_deg=0, longitude_deg=0, dial_deg=360, orb_deg=0.25,
    )
    assert result.complete
    assert [contact.motion for contact in result.passes] == ["direct", "retrograde", "direct"]
    assert len(result.windows) == 3
    for contact, window in zip(result.passes, result.windows, strict=True):
        longitude = timing.planet_at("Mercury", contact.jd_ut1, reader=moira_engine._reader).longitude
        assert longitude == pytest.approx(152, abs=2e-5, rel=0)
        assert window.start_jd_ut1 < contact.jd_ut1 < window.end_jd_ut1

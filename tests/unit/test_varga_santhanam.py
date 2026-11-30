"""Santhanam volume I sign placement, boundaries, and Vimshopaka scoring."""

from fractions import Fraction
from math import inf, nextafter

import pytest

import moira
from moira import facade, varga as v, vedic
from moira._shadbala_components import strength_varga_sign

_PROFILE = v.VargaPlacementProfile.BPHS_SANTHANAM
_DIVISIONS = (1, 2, 3, 4, 7, 9, 10, 12, 16, 20, 24, 27, 30, 40, 45, 60)

# Chapter 6 tables use one-based signs. These are their first rows, with
# chapter 6.33's natal-sign starting rule for D60.
_RASHI = tuple(range(1, 13))
_START_SIGNS = {
    1: _RASHI,
    2: (5, 4) * 6,
    3: _RASHI,
    4: _RASHI,
    7: (1, 8, 3, 10, 5, 12, 7, 2, 9, 4, 11, 6),
    9: (1, 10, 7, 4, 1, 10, 7, 4, 1, 10, 7, 4),
    10: (1, 10, 3, 12, 5, 2, 7, 4, 9, 6, 11, 8),
    12: _RASHI,
    16: (1, 5, 9) * 4,
    20: (1, 9, 5) * 4,
    24: (5, 4) * 6,
    27: (1, 4, 7, 10) * 3,
    40: (1, 7) * 6,
    45: (1, 5, 9) * 4,
    60: _RASHI,
}


@pytest.mark.parametrize(
    ("division", "lon", "sign"),
    [
        (1, 31, "Taurus"),  # p. 68, rashi
        (2, 14, "Leo"),  # pp. 68–69, solar Hora
        (2, 44, "Cancer"),  # pp. 68–69, lunar Hora
        (3, 45, "Virgo"),  # p. 70, Taurus row / second
        (4, 8, "Cancer"),  # p. 71, Aries example / second
        (7, 35, "Sagittarius"),  # p. 71, Taurus example / second
        (9, 61, "Libra"),  # p. 72, Gemini example / first
        (10, 31, "Capricorn"),  # p. 73, Taurus column / first
        (12, 31, "Taurus"),  # p. 74, Taurus column / first
        (16, 61, "Sagittarius"),  # p. 75, dual column / first
        (20, 31, "Sagittarius"),  # pp. 76–77, fixed column / first
        (24, 1, "Leo"),  # p. 78, odd column / first
        (24, 31, "Cancer"),  # p. 78, even column / first
        (27, 72, "Leo"),  # p. 79, Gemini part 11 erratum
        (27, 85, "Leo"),  # p. 79, Gemini part 23 erratum
        (30, 2, "Aries"),  # p. 80, first odd-sign band
        (30, 35, "Virgo"),  # p. 80, exact second even-sign boundary
        (40, 30.25, "Libra"),  # p. 81, Taurus column / first
        (45, 30 + 1 / 3, "Leo"),  # pp. 81–82, Taurus column / first
        (60, 283 + 25 / 60, "Pisces"),  # p. 83, Venus in Capricorn 13°25′
    ],
)
def test_printed_placements(division: int, lon: float, sign: str) -> None:
    placement = v.varga_sign(lon, division, profile=_PROFILE)
    assert placement.sign == sign
    assert placement.position_scope == "sign_only"
    assert placement.source_reference.startswith("BPHS-Santhanam-Vol1:")
    assert placement.sign_basis == (
        "hora_lord_domicile" if division == 2 else "source_sign"
    )


@pytest.mark.parametrize("division", _START_SIGNS)
def test_equal_parts_at_every_cut_and_neighbor(division: int) -> None:
    step = {3: 4, 4: 3}.get(division, 1)
    width = Fraction(30, division)
    for boundary in range(12 * division + 1):
        cut = float(boundary * width)
        for probe in (nextafter(cut, -inf), cut, nextafter(cut, inf)):
            if not 0 <= probe < 360:
                continue
            natal, local = divmod(Fraction(probe), 30)
            part = local // width
            first = _START_SIGNS[division][natal]
            if division == 2:
                expected = ((5, 4), (4, 5))[natal % 2][part] - 1
            else:
                expected = (first - 1 + step * part) % 12
            assert (
                v.varga_sign(probe, division, profile=_PROFILE).sign_index == expected
            )


@pytest.mark.parametrize(
    ("offset", "starts", "expected"),
    [
        (
            0,
            (0, 5, 10, 18, 25),
            (
                ("Aries", "Mars"),
                ("Aquarius", "Saturn"),
                ("Sagittarius", "Jupiter"),
                ("Gemini", "Mercury"),
                ("Libra", "Venus"),
            ),
        ),
        (
            30,
            (0, 5, 12, 20, 25),
            (
                ("Taurus", "Venus"),
                ("Virgo", "Mercury"),
                ("Pisces", "Jupiter"),
                ("Capricorn", "Saturn"),
                ("Scorpio", "Mars"),
            ),
        ),
    ],
)
def test_d30_unequal_band_boundaries(offset, starts, expected) -> None:
    """Santhanam p. 80, table and planetary order on both sides of each cut."""
    for part, start in enumerate(starts):
        boundary = offset + start
        placement = v.varga_sign(boundary, 30, profile=_PROFILE)
        assert (placement.sign, placement.trimshamsa_lord) == expected[part]
        assert placement.sign_index == strength_varga_sign(boundary, 30)
        if part:
            before = nextafter(boundary, -inf)
            placement = v.varga_sign(before, 30, profile=_PROFILE)
            assert (placement.sign, placement.trimshamsa_lord) == expected[part - 1]
            assert placement.sign_index == strength_varga_sign(before, 30)


def test_classical_order_scope_and_facade() -> None:
    bundle = v.classical_shodashavarga(391, profile=_PROFILE)
    assert v.CLASSICAL_SHODASHAVARGA_DIVISIONS == _DIVISIONS
    assert bundle.longitude == 31
    assert bundle.source_reference == "BPHS-Santhanam-Vol1:6.2-4:printed68"
    assert bundle.placements == tuple(
        v.varga_sign(31, division, profile=_PROFILE) for division in _DIVISIONS
    )
    for surface in (moira, facade, vedic):
        for name in (
            "VargaPlacementProfile",
            "VargaSignPlacement",
            "ClassicalShodashavarga",
            "CLASSICAL_SHODASHAVARGA_DIVISIONS",
            "varga_sign",
            "classical_shodashavarga",
        ):
            assert getattr(surface, name) is getattr(v, name)
    assert (
        moira.Moira.classical_shodashavarga(object(), 391, profile=_PROFILE) == bundle
    )
    assert (
        moira.Moira.varga_sign(object(), 31, 1, profile=_PROFILE)
        == bundle.placements[0]
    )


def test_explicit_profile_and_legacy_contracts() -> None:
    for division in (0, 6, 8, 9.0, True):
        with pytest.raises(ValueError, match="classical Shodashavarga"):
            v.varga_sign(31, division, profile=_PROFILE)
    for longitude in ("31", True, inf, float("nan")):
        with pytest.raises((TypeError, ValueError)):
            v.varga_sign(longitude, 1, profile=_PROFILE)
    with pytest.raises(TypeError, match="VargaPlacementProfile"):
        v.classical_shodashavarga(31, profile="bphs_santhanam")
    assert v.chaturthamsha(8).sign == "Taurus"
    assert v.akshavedamsha(30 + 1 / 3).sign == "Capricorn"
    assert v.trimshamsa(2).sign == "Gemini"
    assert v.varga_sign(nextafter(0, -inf), 1, profile=_PROFILE).sign == "Pisces"


# Chapter 7, pp. 98–99. Venus has a printed longitude. The other planets use
# sign interiors because the printed chart only gives their D1 signs and
# the relationship calculation uses only those signs.
_VIMSHOPAKA_CHART = {
    "Sun": 315.0, "Moon": 135.0, "Mars": 195.0, "Mercury": 285.0,
    "Jupiter": 255.0, "Venus": 270 + 4 + 32 / 60 + 30 / 3600, "Saturn": 195.0,
}

# The six printed rows and the additional rows reconstructed using chapter 6.
_VENUS_PLACEMENTS = {
    1: ("Capricorn", "Saturn", "adhi_mitra", 18),
    2: ("Cancer", "Moon", "adhi_shatru", 5),
    3: ("Capricorn", "Saturn", "adhi_mitra", 18),
    4: ("Capricorn", "Saturn", "adhi_mitra", 18),
    7: ("Leo", "Sun", "sama", 10),
    9: ("Aquarius", "Saturn", "adhi_mitra", 18),
    10: ("Libra", "Venus", "own_sign", 20),
    12: ("Aquarius", "Saturn", "adhi_mitra", 18),
    16: ("Gemini", "Mercury", "sama", 10),
    20: ("Cancer", "Moon", "adhi_shatru", 5),
    24: ("Libra", "Venus", "own_sign", 20),
    27: ("Scorpio", "Mars", "mitra", 15),
    30: ("Taurus", "Venus", "own_sign", 20),
    40: ("Aries", "Mars", "mitra", 15),
    45: ("Libra", "Venus", "own_sign", 20),
    60: ("Libra", "Venus", "own_sign", 20),
}


@pytest.mark.parametrize(
    ("group", "weights", "points", "total"),
    [
        ("shadvarga", ((1, 6), (2, 2), (3, 4), (9, 5), (12, 2), (30, 1)),
         (5.4, 0.5, 3.6, 4.5, 1.8, 1), 16.8),
        ("saptavarga", ((1, 5), (2, 2), (3, 3), (7, 2.5), (9, 4.5), (12, 2), (30, 1)),
         (4.5, 0.5, 2.7, 1.25, 4.05, 1.8, 1), 15.8),
        ("dashavarga", ((1, 3), (2, 1.5), (3, 1.5), (7, 1.5), (9, 1.5), (10, 1.5),
                        (12, 1.5), (16, 1.5), (30, 1.5), (60, 5)),
         (2.7, 0.375, 1.35, 0.75, 1.35, 1.5, 1.35, 0.75, 1.5, 5), 16.625),
        ("shodashavarga", ((1, 3.5), (2, 1), (3, 1), (4, 0.5), (7, 0.5), (9, 3),
                            (10, 0.5), (12, 0.5), (16, 2), (20, 0.5), (24, 0.5),
                            (27, 0.5), (30, 1), (40, 0.5), (45, 0.5), (60, 4)),
         (3.15, 0.25, 0.9, 0.45, 0.25, 2.7, 0.5, 0.45, 1, 0.125, 0.5, 0.375,
          1, 0.375, 0.5, 4), 16.525),
    ],
)
def test_vimshopaka_venus_source_example(group, weights, points, total) -> None:
    result = vedic.vimshopaka_bala("Venus", _VIMSHOPAKA_CHART, group, placement_profile=_PROFILE)
    assert result.total == pytest.approx(total, abs=1e-12)
    assert result.placement_profile is _PROFILE
    assert result.scoring_source_references == (
        "BPHS-Santhanam-Vol1:7.17-27:printed95-98",
        "BPHS-Santhanam-Vol1:3.55-58:printed40-42",
    )
    grade = result.commentary_grade
    assert isinstance(grade, vedic.VimshopakaGradeAssessment)
    assert grade.matching_grades == ("poorna",)
    assert grade.percent_of_maximum == pytest.approx(total * 5, abs=1e-12)
    assert grade.source_reference == "BPHS-Santhanam-Vol1:7.30-32:printed101:commentary"
    natures = {
        "Sun": ("enemy", "friend"), "Moon": ("enemy", "enemy"),
        "Mars": ("neutral", "friend"), "Mercury": ("friend", "enemy"),
        "Saturn": ("friend", "friend"),
    }
    assert tuple((entry.division, entry.weight) for entry in result.entries) == weights
    assert tuple(entry.points for entry in result.entries) == pytest.approx(points, abs=1e-12)
    for entry in result.entries:
        assert (v.SIGNS[entry.varga_sign_index], entry.lord, entry.dignity, entry.vishva) == (
            _VENUS_PLACEMENTS[entry.division]
        )
        placement = v.varga_sign(_VIMSHOPAKA_CHART["Venus"], entry.division, profile=_PROFILE)
        assert entry.placement_source_reference == placement.source_reference
        relationship = entry.d1_lord_relationship
        if entry.lord == "Venus":
            assert relationship is None
        else:
            assert relationship.from_planet == "Venus"
            assert relationship.to_planet == entry.lord
            assert (relationship.natural, relationship.temporary) == natures[entry.lord]
            assert relationship.compound == entry.dignity
    if weights[-1][0] == 60:
        assert result.d60_method is v.D60Method.SANTHANAM_SIGN
        assert result.d60_source_references
    else:
        assert result.d60_method is None
        assert result.d60_source_references == ()


def test_vimshopaka_chart_uses_the_classical_bundle_for_each_planet() -> None:
    results = v.vimshopaka_all(_VIMSHOPAKA_CHART, placement_profile=_PROFILE)
    assert set(results) == _VIMSHOPAKA_CHART.keys()
    for planet, result in results.items():
        bundle = v.classical_shodashavarga(_VIMSHOPAKA_CHART[planet], profile=_PROFILE)
        assert tuple(entry.varga_sign_index for entry in result.entries) == tuple(
            placement.sign_index for placement in bundle.placements
        )
    legacy = v.vimshopaka_bala("Venus", _VIMSHOPAKA_CHART, "shadvarga")
    assert legacy.total == pytest.approx(16.9)
    assert legacy.placement_profile is None
    assert legacy.scoring_source_references == ()
    assert legacy.commentary_grade is None
    assert all(entry.placement_source_reference is None for entry in legacy.entries)
    assert all(entry.d1_lord_relationship is None for entry in legacy.entries)


def test_vimshopaka_synthetic_venus_score_is_exact_at_shared_grade_endpoint() -> None:
    # Taurus 5.7°. The D1 Scorpio/Capricorn lords are temporarily hostile,
    # while Saturn (Gemini, relative second) is a compound great friend.
    positions = {
        "Sun": 105, "Moon": 225, "Mars": 225, "Mercury": 285,
        "Jupiter": 285, "Venus": 35.7, "Saturn": 75,
    }
    result = v.vimshopaka_bala("Venus", positions, placement_profile=_PROFILE)
    assert tuple(entry.points for entry in result.entries) == pytest.approx((
        3.5, 0.25, 1, 0.5, 0.175, 2.7, 0.45, 0.125,
        0.7, 0.175, 0.175, 0.175, 0.5, 0.5, 0.175, 1.4,
    ))
    assert result.total == 12.5
    assert result.commentary_grade.matching_grades == ("atimadhya", "madhya")
    assert result.commentary_grade.percent_of_maximum == 62.5


@pytest.mark.parametrize("method", list(v.D60Method))
def test_vimshopaka_rejects_a_separate_d60_method(method) -> None:
    with pytest.raises(ValueError, match="mutually exclusive"):
        v.vimshopaka_all(_VIMSHOPAKA_CHART, placement_profile=_PROFILE, d60_method=method)


def test_vimshopaka_profile_requires_seven_finite_positions() -> None:
    for positions in ({}, {"Venus": 275}, {**_VIMSHOPAKA_CHART, "Rahu": 0}):
        with pytest.raises(ValueError, match="seven classical planets"):
            v.vimshopaka_all(positions, placement_profile=_PROFILE)
    with pytest.raises(ValueError, match="finite"):
        v.vimshopaka_bala("Venus", {**_VIMSHOPAKA_CHART, "Saturn": inf}, placement_profile=_PROFILE)
    with pytest.raises(TypeError, match="VargaPlacementProfile"):
        v.vimshopaka_bala("Venus", _VIMSHOPAKA_CHART, placement_profile="bphs_santhanam")


@pytest.mark.parametrize("profile", [None, _PROFILE])
def test_vimshopaka_batch_reuses_one_directional_d1_matrix(monkeypatch, profile):
    from moira import vedic_dignities

    positions = {**_VIMSHOPAKA_CHART, "Jupiter": -2**-50 if profile else -5.0, "Mars": 555.0}
    expected = {
        body: v.vimshopaka_bala(body, positions, placement_profile=profile)
        for body in positions
    }
    original = vedic_dignities.planetary_relationships
    chart_calls = []

    def trace(longitudes):
        chart_calls.append(longitudes)
        return original(longitudes)

    monkeypatch.setattr(vedic_dignities, "planetary_relationships", trace)
    assert v.vimshopaka_all(positions, placement_profile=profile) == expected
    assert len(chart_calls) == 1

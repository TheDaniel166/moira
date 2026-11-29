"""Santhanam volume I, chapter 6, sign placement and boundary witnesses."""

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

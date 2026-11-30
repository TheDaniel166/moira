"""Full Reader VI table collation and the no. 48 worked example."""

from fractions import Fraction
from hashlib import sha256
from itertools import pairwise

import pytest

from moira import kp_horary_cusp

# Verified against the 1970 first edition, including the two print
# corrections documented in the Wave 4 primary-source checkpoint.
# Each page hashes LF-terminated rows of number, whole-arcsecond bounds
# from Aries, sign, sign lord, star lord, and sub lord, in that order.
_READER_VI = [
    (89, 1, 9, "71485a6598596a7ff02e9452f4cf055a0eb38137ff7ea4f65acc6f6c2247d155"),
    (90, 10, 41, "305a6fb850ef872d47e4114a6d42ef0a7b49c65888f52815fcf7dbd1bc690776"),
    (91, 42, 74, "4ff5d56ad80c89fb08c57f9f7550e7014635f12b2c7beceaa54371277df10806"),
    (92, 75, 105, "841f0d3e1aa6e281ccdf654acb14262d10d43a7b99b31392216b22392918ad0c"),
    (93, 106, 137, "85cf42f0f3d92da7baa0a361617e75c357b39a5448fde3d8d3fac509609a8729"),
    (94, 138, 169, "55b7faa51d68d4e67241f00b898053ce586ba29ff8615a3761e466a246e730cc"),
    (95, 170, 203, "a219e3fcccbc307df0b7b87eb8cd4c5aec66abf66c96e697b9e6dc52e52fa0ea"),
    (96, 204, 234, "b2b7db4ffd03b23f2fe773f5c2e86f790198277162df1d0ff08a22fad1ffd094"),
    (97, 235, 249, "e5dc9eb95d7ccac53ba14349ed1134d16ce76f9f69dcfeefa4dd0e132a03cc70"),
]


@pytest.mark.parametrize("page,first,last,digest", _READER_VI, ids=[f"p{p}" for p, *_ in _READER_VI])
def test_kp_horary_matches_reader_vi_table(page, first, last, digest):
    lines = []
    for number in range(first, last + 1):
        row = kp_horary_cusp(number)
        assert row.start_ticks % 3 == row.end_ticks % 3 == 0
        lines.append(
            f"{row.number},{row.start_ticks // 3},{row.end_ticks // 3},"
            f"{row.sign},{row.sign_lord},{row.star_lord},{row.sub_lord}\n"
        )
    assert sha256("".join(lines).encode("ascii")).hexdigest() == digest, f"Reader VI p. {page}"


def test_kp_horary_worked_example():
    row = kp_horary_cusp(48)
    printed_sidereal = Fraction(60 + 8) + Fraction(40, 60)
    printed_ayanamsa = Fraction(23) + Fraction(20, 60)
    assert row.profile_id == "krishnamurti_reader_vi_1970_249"
    assert (row.sign, row.sign_lord, row.star_lord, row.sub_lord) == ("Gemini", "Mercury", "Rahu", "Jupiter")
    assert Fraction(row.start_ticks, 10800) == printed_sidereal
    assert row.sidereal_cusp_degrees == float(printed_sidereal)
    assert Fraction(row.end_ticks, 10800) == Fraction(70) + Fraction(26 * 60 + 40, 3600)
    assert Fraction(row.start_ticks, 10800) + printed_ayanamsa == 92  # Tropical Cancer 2°.


def test_kp_horary_sign_splits_and_full_zodiac():
    rows = [kp_horary_cusp(n) for n in range(1, 250)]
    assert rows[0].start_ticks == 0
    assert rows[-1].end_ticks == 360 * 10800
    assert all(row.start_ticks < row.end_ticks for row in rows)
    assert all(left.end_ticks == right.start_ticks for left, right in pairwise(rows))
    splits = [
        right.sidereal_cusp_degrees for left, right in pairwise(rows)
        if left.sign != right.sign and (left.star_lord, left.sub_lord) == (right.star_lord, right.sub_lord)
    ]
    assert splits == [30, 90, 150, 210, 270, 330]
    assert all(kp_horary_cusp(n).star_lord == "Venus" for n in range(10, 19))
    assert kp_horary_cusp(196).start_ticks == 3 * (281 * 3600 + 6 * 60 + 40)


@pytest.mark.parametrize("number", [0, 250, True, 48.0, "48", None])
def test_kp_horary_requires_a_strict_number(number):
    with pytest.raises(ValueError, match="number must be an integer"):
        kp_horary_cusp(number)

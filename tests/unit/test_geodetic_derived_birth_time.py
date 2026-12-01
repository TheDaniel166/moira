"""Exact linear motions and branch changes for Geodetic birth-time bounds."""

from contextlib import contextmanager
from fractions import Fraction
from itertools import repeat
from math import inf, nextafter
from random import Random
from types import SimpleNamespace

import pytest

from moira import _geodetic_derived_birth_time as derived
from moira._angular_search import AngularSearchEvidence, AngularSearchGap
from moira._event_search.frames import Differential
from moira._event_search.intervals import EnclosureUnavailable, Interval
from moira.geodetic_curves import (
    GeodeticBirthTimeLoci,
    GeodeticLongitudeCell,
    geodetic_aspect_birth_time_loci,
    geodetic_aspect_birth_time_membership,
    geodetic_midpoint_birth_time_loci,
    geodetic_midpoint_birth_time_membership,
)

_START = 2451545.0
_EVIDENCE = AngularSearchEvidence(("synthetic",), 0, 0)


@pytest.fixture
def linear_pair(monkeypatch):
    def calculate(left, right, *, days=0.5, limit=None):
        motions = {"Moon": left, "Sun": right}

        def longitude(body, jd):
            zero, rate = motions[body]
            return zero + (jd - _START) * rate

        @contextmanager
        def source(reader, stage):
            yield SimpleNamespace(meter=SimpleNamespace(tick=lambda kind: None))

        def enclosures(astronomy, subjects, a, b):
            angles = []
            for body, reference in subjects:
                if body == "Sun" and limit is not None and b > limit:
                    reason = "source_requires_subdivision" if a < limit else "synthetic_source_gap"
                    raise EnclosureUnavailable(reason)
                center = longitude(body, (a + b) / 2)
                shift = 360 * round((reference - center) / 360)
                lo, hi = sorted((longitude(body, a) + shift, longitude(body, b) + shift))
                angles.append(Differential(Interval(lo, hi), Interval.point(motions[body][1]),
                                           Interval.point(center + shift), (b - a) / 2))
            return tuple(angles), Differential(Interval(a, b), Interval.point(1))

        monkeypatch.setattr(derived, "source_search", source)
        monkeypatch.setattr(derived, "source_evidence", lambda astronomy: _EVIDENCE)

        def sample(astronomy, pair, jd):
            left, right = (Fraction(longitude(body, jd)) % 360 for body in pair)
            phase = (right - left + 180) % 360 - 180
            return (left, right), left + phase / 2, abs(phase) == 180

        monkeypatch.setattr(derived, "_midpoint_sample_at", sample)
        monkeypatch.setattr(derived, "_longitude_enclosures", enclosures)
        return geodetic_midpoint_birth_time_loci(("Sun", "Moon"), _START, _START + days, obliquity=23.44)

    return calculate


def test_signed_aspects_shift_the_same_source_arcs_and_keep_gaps(monkeypatch):
    end = _START + 1.0
    source_cell = GeodeticLongitudeCell(
        _START, _START + 0.5, (299.5, 300.5), (299.75, 300.25),
        ((_START + 0.25, 300.0),), (1.0, 2.0),
    )
    source = GeodeticBirthTimeLoci(
        "Moon", 23.44, 0.001, (_START, end), (source_cell,),
        (AngularSearchGap(_START + 0.5, end, "fixture_gap"),), _EVIDENCE,
    )
    monkeypatch.setattr(derived, "geodetic_birth_time_loci", lambda *args, **kwargs: source)
    result = geodetic_aspect_birth_time_loci("Moon", _START, end, obliquity=23.44, aspects=(60,))
    assert result.source is source and not result.complete
    east, west = result.branches[::-1]
    assert (east.signed_aspect_deg, west.signed_aspect_deg) == (60, -60)
    assert east.cells[0].outer_arc_deg == (359.5, 360.5)
    assert east.cells[0].rate_bounds_deg_per_day == (1.0, 2.0)
    assert west.cells[0].attained_arc_deg == (239.75, 240.25)
    assert geodetic_aspect_birth_time_membership(result, 0.0, 0.0, "MC", signed_aspect_deg=60).reason == "forward_point"
    assert geodetic_aspect_birth_time_membership(result, 0.0, -0.1, "MC", signed_aspect_deg=60).reason == "attained_longitude_arc"
    assert geodetic_aspect_birth_time_membership(result, 0.0, -120.0, "MC", signed_aspect_deg=-60).status == "possible"
    assert geodetic_aspect_birth_time_membership(result, 0.0, 50.0, "MC", signed_aspect_deg=60).status == "indeterminate"
    with pytest.raises(ValueError, match="select a branch"):
        geodetic_aspect_birth_time_membership(result, 0.0, 0.0, "MC", signed_aspect_deg=90)


def test_aspect_witness_keeps_the_greenwich_side(monkeypatch):
    longitude = nextafter(300.0, -inf)
    source_cell = GeodeticLongitudeCell(_START, _START + 0.25, (longitude, longitude), (longitude, longitude),
                                       ((_START, longitude),), (0.0, 0.0))
    source = GeodeticBirthTimeLoci("Sun", 23.44, 0.001, (_START, _START + 0.25), (source_cell,), (), _EVIDENCE)
    monkeypatch.setattr(derived, "geodetic_birth_time_loci", lambda *args, **kwargs: source)
    result = geodetic_aspect_birth_time_loci("Sun", _START, _START + 0.25, obliquity=23.44, aspects=(60,))
    east = result.branches[1].cells[0]
    assert east.outer_arc_deg == (nextafter(360.0, -inf), nextafter(360.0, -inf))
    assert east.point_witnesses[0][1] == longitude - 300.0
    assert geodetic_aspect_birth_time_membership(result, 0.0, 0.0, "MC", signed_aspect_deg=60).status == "outside"
    assert geodetic_aspect_birth_time_membership(
        result, 0.0, longitude - 300.0, "MC", signed_aspect_deg=60,
    ).reason == "forward_point"


def test_aspect_affine_outer_bounds_round_outward_and_inner_bounds_round_inward(monkeypatch):
    longitude = nextafter(60.0, inf)
    cell = GeodeticLongitudeCell(_START, _START + 0.25, (longitude, longitude), (longitude, longitude),
                                ((_START, longitude),), (0.0, 0.0))
    source = GeodeticBirthTimeLoci("Sun", 23.44, 0.001, (_START, _START + 0.25), (cell,), (), _EVIDENCE)
    monkeypatch.setattr(derived, "geodetic_birth_time_loci", lambda *args, **kwargs: source)
    result = geodetic_aspect_birth_time_loci("Sun", _START, _START + 0.25, obliquity=23.44, aspects=(120,))
    east = result.branches[1].cells[0]
    assert east.outer_arc_deg == (180.0, nextafter(180.0, inf))
    assert east.attained_arc_deg is None
    assert east.point_witnesses[0][1] == Fraction(longitude) - 240
    wrong = geodetic_aspect_birth_time_membership(result, 0.0, 180.0, "MC", signed_aspect_deg=120)
    assert (wrong.status, wrong.reason) == ("indeterminate", "longitude_enclosure_margin")
    exact = geodetic_aspect_birth_time_membership(result, 0.0, longitude - 60, "IC", signed_aspect_deg=120)
    assert (exact.status, exact.reason) == ("possible", "forward_point")


def test_midpoint_opposite_ray_keeps_exact_half_turn_in_point_membership(linear_pair):
    longitude = nextafter(60.0, inf)
    result = linear_pair((longitude, 0.0), (300.0, 0.0))
    rounded = geodetic_midpoint_birth_time_membership(result, 0.0, 180.0, "MC", endpoint="far")
    assert (rounded.status, rounded.reason) == ("indeterminate", "longitude_enclosure_margin")
    exact = geodetic_midpoint_birth_time_membership(result, 0.0, (longitude - 60) / 2, "IC", endpoint="far")
    assert (exact.status, exact.reason) == ("possible", "forward_point")


@pytest.mark.parametrize("offset", [-1e-17, 0.0, 1e-17])
def test_apparent_midpoint_uses_projected_side_at_sub_ulp_opposition(monkeypatch, offset):
    def direction(astronomy, body, jd):
        xyz = (1.0, offset, 0.0) if body == "Moon" else (-5.0, 0.0, 0.0)
        return xyz, 23.44

    monkeypatch.setattr(derived, "_body_direction_at", direction)
    _, midpoint, opposition = derived._midpoint_sample_at(object(), ("Moon", "Sun"), _START)
    assert opposition is (offset == 0.0)
    if offset:
        signed = (midpoint + 180) % 360 - 180
        assert (signed > 0) == (offset > 0.0)
        assert abs(signed) > 90
    else:
        assert midpoint == 90


def test_midpoint_stays_covered_when_near_and_far_exchange_at_exact_opposition(linear_pair):
    result = linear_pair((10.0, 4.0), (188.0, 12.0))
    assert result.complete and result.pair == ("Moon", "Sun")
    assert {cell.first_ray_role for cell in result.cells} >= {"near", "far", "indeterminate"}
    queries = [(100.0, "near"), (102.0, "far"), (101.0, "unoriented"), (-79.0, "unoriented")]
    for longitude, role in queries:
        assert geodetic_midpoint_birth_time_membership(result, 0.0, longitude, "MC", endpoint=role).status == "possible"
    strict = geodetic_midpoint_birth_time_membership(result, 0.0, 101.0, "MC", endpoint="near")
    assert (strict.status, strict.reason) == ("indeterminate", "midpoint_role_unresolved")
    assert geodetic_midpoint_birth_time_membership(result, 0.0, 101.0, "MC").status == "possible"
    assert geodetic_midpoint_birth_time_membership(result, 0.0, 100.0, "MC", endpoint="far").status == "outside"


def test_midpoint_keeps_a_common_time_when_the_body_motions_cancel(linear_pair):
    result = linear_pair((10.0, 30.0), (100.0, -30.0))
    assert result.complete
    assert all(cell.rays[0].outer_arc_deg[1] - cell.rays[0].outer_arc_deg[0] < 1e-9 for cell in result.cells)
    assert geodetic_midpoint_birth_time_membership(result, 0.0, 55.0, "MC", endpoint="near").status == "possible"
    assert geodetic_midpoint_birth_time_membership(result, 0.0, 54.99, "MC").status == "outside"


def test_midpoint_keeps_an_exact_opposition_witness_inside_the_cell_floor(linear_pair):
    elapsed = 1 / 4096
    result = linear_pair((10.0, 4.0), (190.0 - 8 * elapsed, 12.0), days=2 * elapsed)
    cell, = result.cells
    assert cell.first_ray_role == "indeterminate"
    assert cell.first_ray_witness_roles[1] == "unoriented"
    target = 100.0 + 4 * elapsed
    hit = geodetic_midpoint_birth_time_membership(result, 0.0, target, "MC", endpoint="unoriented")
    assert (hit.status, hit.reason) == ("possible", "forward_point")


def test_midpoint_aries_wrap_and_partial_joint_source_coverage(linear_pair):
    result = linear_pair((358.0, 12.0), (0.0, 4.0), days=1.0, limit=_START + 0.5)
    assert not result.complete and result.gaps[0].lower_jd_ut1 == _START + 0.5
    assert geodetic_midpoint_birth_time_membership(result, 0.0, 0.0, "MC", endpoint="near").status == "possible"
    assert geodetic_midpoint_birth_time_membership(result, 0.0, 0.0, "IC", endpoint="far").status == "possible"
    assert geodetic_midpoint_birth_time_membership(result, 0.0, 40.0, "MC").status == "indeterminate"
    pole = geodetic_midpoint_birth_time_membership(result, 90.0, 0.0, "ASC")
    assert pole.status == "indeterminate" and pole.longitude_deg is None


@pytest.mark.parametrize("pair", [("Sun", "Sun"), ("Sun", "Node"), "Sun", ("Sun",)])
def test_midpoint_birth_time_requires_two_distinct_admitted_bodies(pair):
    with pytest.raises(ValueError):
        geodetic_midpoint_birth_time_loci(pair, _START, _START + 0.25, obliquity=23.44)


@pytest.mark.parametrize(
    ("start", "options", "message"),
    [
        (10**401, {}, "finite JD UT1"),
        (_START, {"obliquity": 10**401}, "obliquity"),
        (_START, {"range_margin_deg": 10**401}, "range_margin_deg"),
    ],
)
def test_midpoint_rejects_oversized_numeric_arguments(start, options, message):
    with pytest.raises(ValueError, match=message):
        geodetic_midpoint_birth_time_loci(("Sun", "Moon"), start, _START + 0.25,
                                         **({"obliquity": 23.44} | options))


def test_aspect_selection_bounds_iteration_and_rejects_unhashable_entries():
    def oversized():
        yield from repeat(60, 4)
        pytest.fail("read beyond the maximum aspect count and sentinel")

    for aspects in (oversized(), ([60],), None):
        with pytest.raises(ValueError, match="aspects must select distinct"):
            geodetic_aspect_birth_time_loci("Sun", _START, _START + 0.25, obliquity=23.44, aspects=aspects)


@pytest.mark.parametrize(("latitude", "longitude", "message"), [(10**401, 0.0, "latitude_deg"), (0.0, 10**401, "longitude_deg")])
def test_membership_rejects_oversized_geographic_coordinates(linear_pair, latitude, longitude, message):
    result = linear_pair((10.0, 0.0), (100.0, 0.0))
    with pytest.raises(ValueError, match=message):
        geodetic_midpoint_birth_time_membership(result, latitude, longitude, "MC")


def test_seeded_midpoint_bounds_enclose_both_analytic_rays_with_correct_witness_roles(linear_pair):
    rng = Random(101704)
    seeds = [(359.0, 179.0), (0.0, 180.0), (89.0, 91.0), (350.0, 10.0)]
    seeds.extend((rng.randrange(360), rng.randrange(360)) for _ in range(36))
    for initial_left, initial_right in seeds:
        left_rate, right_rate = (rng.randrange(-20, 21) for _ in range(2))
        result = linear_pair((initial_left, left_rate), (initial_right, right_rate))
        assert result.complete
        for cell in result.cells:
            for ray_index, ray in enumerate(cell.rays):
                low, high = map(Fraction, ray.outer_arc_deg)
                for (jd, longitude), first_role in zip(ray.point_witnesses, cell.first_ray_witness_roles, strict=True):
                    elapsed = Fraction(jd) - int(_START)
                    left = Fraction(initial_left) + left_rate * elapsed
                    right = Fraction(initial_right) + right_rate * elapsed
                    phase = (right - left) % 360
                    near = left + (phase if phase < 180 else phase - 360) / 2
                    lifted = longitude + 360 * round(((low + high) / 2 - longitude) / 360)
                    assert low <= lifted <= high
                    ray_role = "unoriented" if phase == 180 else ("near" if (longitude - near) % 360 == 0 else "far")
                    if ray_index == 0 or ray_role == "unoriented":
                        assert first_role == ray_role
                    else:
                        assert {first_role, ray_role} == {"near", "far"}
                    assert (longitude - near) % 180 == 0

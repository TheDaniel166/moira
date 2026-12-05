"""Plot and contact contracts for Ebertin's life diagrams."""

from fractions import Fraction
from math import inf, nextafter, sqrt

import pytest

import moira
from moira import ebertin_life as life
from moira.facade import ebertin_life_diagram


def test_one_degree_directions_preserve_angles_cross_seams_and_need_no_ephemeris(monkeypatch):
    assert ebertin_life_diagram is moira.ebertin_life_diagram

    def unexpected_reader():
        pytest.fail("a symbolic arc with a supplied radix requested an ephemeris")

    monkeypatch.setattr(life, "get_reader", unexpected_reader)
    radix = moira.ebertin_cosmogram({"Asc": 44, "Mars": 45, "Jupiter": 91})
    parameters = {
        "mode": "solar_arc", "solar_arc_key": "one_degree", "cosmogram": radix,
        "bodies": ("Asc",), "age_end_years": 3, "include_midpoints": True,
    }
    sparse = ebertin_life_diagram(100, plot_step_years=3, **parameters)
    dense = ebertin_life_diagram(100, plot_step_years=0.125, **parameters)
    assert sparse.solar_arc_key == "one_degree"
    assert sparse.crossings == dense.crossings

    track, = sparse.tracks
    left, right = track.segments
    assert left[-1].age_years == pytest.approx(1, abs=1e-7)
    assert left[-1].coordinate_deg == pytest.approx(45, abs=1e-7)
    assert left[-1].age_years == right[0].age_years
    assert left[-1].coordinate_deg == right[0].coordinate_deg
    assert (left[-1].plot_deg, right[0].plot_deg) == (45, 0)
    assert right[0].ephemeris_jd_ut1 is None
    assert right[0].life_jd_ut1 == pytest.approx(100 + sparse.tropical_year_days, rel=0, abs=4e-5)

    hits = {frozenset(hit.line.factors): hit for hit in sparse.crossings}
    assert hits[frozenset({"Mars"})].point.age_years == pytest.approx(1, abs=1e-7)
    assert hits[frozenset({"Jupiter"})].point.age_years == pytest.approx(2, abs=1e-7)
    assert hits[frozenset({"Jupiter"})].directed_angle_deg == 315
    midpoint = hits[frozenset({"Asc", "Mars"})]
    assert midpoint.line.kind == "midpoint"
    assert midpoint.point.age_years == pytest.approx(0.5, abs=1e-7)


@pytest.mark.parametrize(("seed", "target", "contact"), [
    (44, 45, 1.0),
    (Fraction(449, 10), Fraction(226, 5), 0.3),
])
@pytest.mark.parametrize("natal", [100.0, 2451545.0])
def test_symbolic_directions_compare_the_exact_root_with_both_closed_age_cutoffs(seed, target, contact, natal):
    radix = moira.ebertin_cosmogram({"Asc": seed, "Mars": target})

    def solve(first, last):
        diagram = ebertin_life_diagram(
            natal, mode="solar_arc", solar_arc_key="one_degree", cosmogram=radix,
            bodies=("Asc",), age_start_years=first, age_end_years=last,
        )
        return [hit for hit in diagram.crossings if hit.line.name == "Mars"]

    at_end, = solve(0, contact)
    at_start, = solve(contact, 2)
    assert at_start == at_end
    assert at_end.point.age_years == contact
    assert at_end.point.ephemeris_jd_ut1 is None
    assert at_end.point.coordinate_deg == float(target)
    assert at_end.residual_deg == 0
    assert solve(0, nextafter(contact, -inf)) == []
    assert solve(nextafter(contact, inf), 2) == []


def test_declination_uses_signed_contacts_and_one_equator_vertex(monkeypatch):
    monkeypatch.setattr(life, "_declination", lambda body, jd, reader: 2 * (jd - 10) - 4)
    radix = moira.ebertin_cosmogram(
        {"Mars": 30, "Venus": 90, "Asc": 180, "MC": 270},
        declinations={"Mars": 2, "Venus": -2, "Asc": 0},
    )
    diagram = ebertin_life_diagram(
        10, mode="progressed_declination", cosmogram=radix, bodies=("Sun",),
        age_end_years=4, plot_step_years=4, reader=object(),
    )
    assert diagram.dial_size_deg is None
    assert {line.name for line in diagram.radix_lines} == {"Mars", "Venus", "Asc"}
    track, = diagram.tracks
    segment, = track.segments
    assert [(p.age_years, p.coordinate_deg, p.plot_deg) for p in segment] == [
        (0, -4, 4), (1, -2, 2), (2, 0, 0), (3, 2, 2), (4, 4, 4),
    ]
    assert [(hit.point.age_years, hit.line.name, hit.aspect) for hit in diagram.crossings] == [
        (1, "Mars", "contraparallel"), (1, "Venus", "parallel"), (2, "Asc", "parallel"),
        (3, "Mars", "parallel"), (3, "Venus", "contraparallel"),
    ]
    assert all(hit.motion == "northward" and hit.directed_angle_deg is None for hit in diagram.crossings)


def test_near_equator_levels_stay_signed_at_a_tangent(monkeypatch):
    monkeypatch.setattr(life, "_declination", lambda body, jd, reader: -1e-15 - (jd - 101) ** 2)
    radix = moira.ebertin_cosmogram(
        {"Mars": 30, "Venus": 90, "Asc": 180},
        declinations={"Mars": 1e-15, "Venus": -1e-15, "Asc": 0},
    )
    result = ebertin_life_diagram(
        100, mode="progressed_declination", cosmogram=radix, bodies=("Sun",),
        age_end_years=2, reader=object(),
    )
    assert [(hit.line.name, hit.aspect, hit.motion) for hit in result.crossings] == [
        ("Mars", "contraparallel", "stationary"), ("Venus", "parallel", "stationary"),
    ]
    segment, = result.tracks[0].segments
    assert all(p.coordinate_deg < 0 < p.plot_deg for p in segment)
    assert all(hit.point.coordinate_deg == -1e-15 and hit.residual_deg == 0 for hit in result.crossings)


def test_two_sub_ulp_equator_contacts_use_signed_witnesses(monkeypatch):
    monkeypatch.setattr(life, "_declination", lambda body, jd, reader: jd - 101)
    radix = moira.ebertin_cosmogram({"Asc": 180, "Mars": 30}, declinations={"Asc": 0, "Mars": 1e-15})
    result = ebertin_life_diagram(
        100, mode="progressed_declination", cosmogram=radix, bodies=("Sun",), age_end_years=2, reader=object(),
    )
    south, equator, north = result.crossings
    assert (south.aspect, equator.aspect, north.aspect) == ("contraparallel", "parallel", "parallel")
    assert south.point.coordinate_deg < equator.point.coordinate_deg == 0 < north.point.coordinate_deg
    assert south.point.age_years < equator.point.age_years < north.point.age_years


@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("excess", [0, 1e-8, -1e-8])
def test_off_grid_declination_extrema_distinguish_touches_passes_and_near_misses(monkeypatch, sign, excess):
    center = 0.13739
    monkeypatch.setattr(
        life, "_declination", lambda body, jd, reader: sign * (5 + excess - (jd - 100 - center) ** 2),
    )
    radix = moira.ebertin_cosmogram({"Asc": 180}, declinations={"Asc": sign * 5})
    result = ebertin_life_diagram(
        100, mode="progressed_declination", cosmogram=radix, bodies=("Sun",),
        age_end_years=1, plot_step_years=1, reader=object(),
    )
    segment, = result.tracks[0].segments
    peak = max(segment, key=lambda point: point.plot_deg)
    assert peak.age_years == pytest.approx(center, rel=0, abs=1e-7)
    assert peak.plot_deg == 5 + excess
    assert all(hit.aspect == "parallel" and hit.point in segment for hit in result.crossings)
    if excess < 0:
        assert result.crossings == ()
    elif excess == 0:
        hit, = result.crossings
        assert (hit.point, hit.motion, hit.residual_deg) == (peak, "stationary", 0)
    else:
        before, after = result.crossings
        assert before.point.age_years == pytest.approx(center - sqrt(excess), rel=0, abs=1e-8)
        assert after.point.age_years == pytest.approx(center + sqrt(excess), rel=0, abs=1e-8)
        assert before.point.age_years < peak.age_years < after.point.age_years


@pytest.mark.parametrize("options", [
    {"mode": "bogus"}, {"age_end_years": True}, {"age_start_years": -1}, {"plot_step_years": 1e-6},
    {"bodies": "Moon"}, {"bodies": ("Moon", "Moon")}, {"solar_arc_key": "one_degree"}, {"include_midpoints": 1},
])
def test_invalid_diagram_arguments_fail_before_ephemeris_access(options, monkeypatch):
    monkeypatch.setattr(life, "get_reader", lambda: pytest.fail("invalid arguments opened the ephemeris"))
    with pytest.raises(ValueError):
        ebertin_life_diagram(100, **options)

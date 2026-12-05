"""Plot and contact contracts for Ebertin's life diagrams."""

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
        (0, -4, 4), (2, 0, 0), (4, 4, 4),
    ]
    assert [(hit.point.age_years, hit.line.name, hit.aspect) for hit in diagram.crossings] == [
        (1, "Mars", "contraparallel"), (1, "Venus", "parallel"), (2, "Asc", "parallel"),
        (3, "Mars", "parallel"), (3, "Venus", "contraparallel"),
    ]
    assert all(hit.motion == "northward" and hit.directed_angle_deg is None for hit in diagram.crossings)


@pytest.mark.parametrize("options", [
    {"mode": "bogus"}, {"age_end_years": True}, {"age_start_years": -1}, {"plot_step_years": 1e-6},
    {"bodies": "Moon"}, {"bodies": ("Moon", "Moon")}, {"solar_arc_key": "one_degree"}, {"include_midpoints": 1},
])
def test_invalid_diagram_arguments_fail_before_ephemeris_access(options, monkeypatch):
    monkeypatch.setattr(life, "get_reader", lambda: pytest.fail("invalid arguments opened the ephemeris"))
    with pytest.raises(ValueError):
        ebertin_life_diagram(100, **options)

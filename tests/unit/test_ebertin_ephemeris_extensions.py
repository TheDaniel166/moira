"""Regression tests for Ebertin's calendar-time ephemeris extensions."""

from math import remainder

import pytest

from moira import ebertin_cosmogram, ebertin_declination_ephemeris, ebertin_graphic_ephemeris
from moira import ebertin_declination as declination
from moira import ebertin_ephemeris as longitude
from moira.facade import ebertin_declination_ephemeris as facade_declination_ephemeris


def test_moving_half_sum_preserves_the_folded_axis_through_opposition(monkeypatch):
    initial = {"Sun": 350, "Mars": 174, "Saturn": 4}
    speed = {"Sun": 4, "Mars": 2, "Saturn": 0.5}

    def position(body, jd, reader):
        return (initial[body] + speed[body] * jd) % 360

    monkeypatch.setattr(longitude, "_resolve_longitude", position)
    monkeypatch.setattr(longitude, "find_stations", lambda *args, **kwargs: ())
    radix = ebertin_cosmogram({"Asc": 270})
    options = dict(
        cosmogram=radix, bodies=("Saturn",), moving_midpoints=(("Mars", "Sun"), ("Mars", "Saturn")),
        include_lunations=False, reader=object(),
    )
    graph = ebertin_graphic_ephemeris(0, 6, plot_step_days=0.25, **options)
    sparse = ebertin_graphic_ephemeris(0, 6, plot_step_days=6, **options)
    assert graph.crossings == sparse.crossings
    track = next(track for track in graph.midpoint_tracks if track.factors == ("Sun", "Mars"))
    first, second = track.segments
    assert first[-1].jd_ut1 == pytest.approx(8 / 3, abs=1e-6)
    assert first[-1].jd_ut1 == second[0].jd_ut1
    assert (first[-1].dial_45_deg, second[0].dial_45_deg) == (45, 0)
    before = next(point for point in first if point.jd_ut1 == 1.75)
    antipodal = next(point for point in first if point.jd_ut1 == 2)
    after = next(point for point in first if point.jd_ut1 == 2.25)
    assert abs(remainder(after.longitude_deg - before.longitude_deg, 360)) > 178
    assert antipodal.longitude_deg == 88
    assert after.dial_45_deg - before.dial_45_deg == pytest.approx(1.5)

    joined = [hit for hit in graph.crossings if hit.body_factors == ("Sun", "Mars")]
    fixed, = [hit for hit in joined if hit.target_kind == "natal"]
    assert fixed.target_factors == ("Asc",)
    assert fixed.jd_ut1 == pytest.approx(8 / 3, abs=1e-6)
    assert fixed.applying_from_jd_ut1 == pytest.approx(7 / 3, abs=1e-6)
    assert fixed.directed_angle_deg == 180
    midpoint_contact, = [hit for hit in joined if hit.target_kind == "moving_midpoint"]
    assert midpoint_contact.target_factors == ("Mars", "Saturn")
    assert midpoint_contact.jd_ut1 == pytest.approx(4, abs=1e-6)

    planet_contact, = [
        hit for hit in graph.crossings if hit.body == "Saturn" and hit.target == "Sun/Mars"
    ]
    assert planet_contact.body_factors == ("Saturn",)
    assert planet_contact.target_factors == ("Sun", "Mars")
    assert planet_contact.jd_ut1 == pytest.approx(4.8, abs=1e-6)
    for hit in (fixed, midpoint_contact, planet_contact):
        assert abs(remainder(hit.longitude_deg - hit.target_longitude_deg - hit.directed_angle_deg, 360)) <= 1e-7


@pytest.mark.parametrize("pairs", [
    (("Sun", "Sun"),), (("Sun", "Asc"),), (("Sun",),), (("Sun", "Mars"), ("Mars", "Sun")), "Sun/Mars", None,
])
def test_invalid_moving_half_sums_fail_before_opening_ephemeris(pairs, monkeypatch):
    monkeypatch.setattr(longitude, "get_reader", lambda: pytest.fail("invalid pair opened the ephemeris"))
    with pytest.raises(ValueError, match="midpoint"):
        ebertin_graphic_ephemeris(0, 1, moving_midpoints=pairs)


def test_calendar_declination_keeps_signed_hits_and_one_shared_equator_contact(monkeypatch):
    assert facade_declination_ephemeris is ebertin_declination_ephemeris

    def position(body, jd, reader):
        return (jd - 2) * (1 if body == "Sun" else 2)

    monkeypatch.setattr(declination, "_declination", position)
    radix = ebertin_cosmogram({"Asc": 0, "MC": 90}, declinations={"Asc": -1})
    options = dict(cosmogram=radix, bodies=("Sun", "Venus"), reader=object())
    graph = ebertin_declination_ephemeris(0, 4, plot_step_days=4, **options)
    dense = ebertin_declination_ephemeris(0, 4, plot_step_days=0.25, **options)
    assert graph.crossings == dense.crossings
    line, = graph.natal_lines
    assert (line.name, line.declination_deg, line.plot_deg) == ("Asc", -1, 1)
    crossing, = [hit for hit in graph.crossings if hit.target_kind == "moving"]
    assert (crossing.jd_ut1, crossing.aspect, crossing.plot_deg) == (2, "parallel", 0)
    assert [(hit.body, hit.jd_ut1, hit.aspect) for hit in graph.crossings if hit.target_kind == "natal"] == [
        ("Sun", 1, "parallel"), ("Venus", 1.5, "parallel"),
        ("Venus", 2.5, "contraparallel"), ("Sun", 3, "contraparallel"),
    ]
    assert all(track.equator_jd_ut1 == (2,) for track in graph.tracks)
    for track in graph.tracks:
        assert all((hit.jd_ut1, hit.plot_deg) in {(p.jd_ut1, p.plot_deg) for p in track.points}
                   for hit in graph.crossings if hit.body == track.body or hit.target == track.body)

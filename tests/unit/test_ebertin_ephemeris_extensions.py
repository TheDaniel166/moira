"""Regression tests for Ebertin's calendar-time ephemeris extensions."""

from fractions import Fraction
from math import nextafter, remainder, ulp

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
        assert hit.directed_angle_branches_deg == (hit.directed_angle_deg,)


@pytest.mark.parametrize("direction, edges", [(1, (45, 0)), (-1, (0, 45))])
def test_half_sum_opposition_at_plot_seam_is_independent_of_interval(direction, edges, monkeypatch):
    def position(body, jd, reader):
        if body == "Sun":
            return (180 + direction * 4 * (jd - 1)) % 360
        return (direction * 2 * (jd - 1)) % 360

    monkeypatch.setattr(longitude, "_resolve_longitude", position)
    for end in (2, 1.9):
        graph = ebertin_graphic_ephemeris(
            0, end, cosmogram=ebertin_cosmogram({"Asc": 90}), bodies=(),
            moving_midpoints=(("Sun", "Mars"),), include_lunations=False, reader=object(),
        )
        hit, = graph.crossings
        assert hit.jd_ut1 == pytest.approx(1, abs=1e-14)
        assert hit.longitude_deg == hit.target_longitude_deg == 90
        assert hit.directed_angle_deg == 0
        assert hit.directed_angle_branches_deg == (0, 180)
        track, = graph.midpoint_tracks
        before, after = track.segments
        assert before[-1].jd_ut1 == after[0].jd_ut1 == hit.jd_ut1
        assert (before[-1].dial_45_deg, after[0].dial_45_deg) == edges


def test_both_opposition_branches_are_retained_against_moving_targets(monkeypatch):
    initial = {"Sun": 180, "Mars": 0, "Mercury": 83, "Jupiter": 97, "Saturn": 90}
    speed = {"Sun": 4, "Mars": 2, "Mercury": 4, "Jupiter": 6, "Saturn": 10}

    def position(body, jd, reader):
        return (initial[body] + speed[body] * (jd - 1)) % 360

    monkeypatch.setattr(longitude, "_resolve_longitude", position)
    monkeypatch.setattr(longitude, "find_stations", lambda *args, **kwargs: ())
    graph = ebertin_graphic_ephemeris(
        0, 1.9, bodies=("Saturn",), moving_midpoints=(("Sun", "Mars"), ("Mercury", "Jupiter")),
        include_lunations=False, reader=object(),
    )
    joined = [hit for hit in graph.crossings if ("Sun", "Mars") in (hit.body_factors, hit.target_factors)]
    assert {(hit.body, hit.target) for hit in joined} == {("Sun/Mars", "Mercury/Jupiter"), ("Saturn", "Sun/Mars")}
    for hit in joined:
        assert hit.jd_ut1 == pytest.approx(1, abs=1e-14)
        assert hit.directed_angle_deg == 0
        assert hit.directed_angle_branches_deg == (0, 180)


def test_rounded_half_sum_does_not_create_an_exact_seam_or_endpoint(monkeypatch):
    sun, mars = 3 * ulp(180.0) / 4, nextafter(180.0, 0.0)
    assert sun + mars == 180
    assert Fraction(sun) + Fraction(mars) < 180

    def position(body, jd, reader):
        return (sun - jd) % 360 if body == "Sun" else mars

    monkeypatch.setattr(longitude, "_resolve_longitude", position)
    graph = ebertin_graphic_ephemeris(
        0, 1, cosmogram=ebertin_cosmogram({"Asc": 90}), bodies=(),
        moving_midpoints=(("Sun", "Mars"),), include_lunations=False, reader=object(),
    )
    assert graph.crossings == ()
    track, = graph.midpoint_tracks
    segment, = track.segments
    assert 0 < segment[0].dial_45_deg < 45


@pytest.mark.parametrize("offset, motions", [(1e-8, ()), (0, ("stationary",)), (-1e-8, ("direct", "retrograde"))])
def test_moving_half_sum_distinguishes_off_grid_grazes_and_near_misses(offset, motions, monkeypatch):
    turn = 0.13739

    def position(body, jd, reader):
        return 50 - (jd - turn) ** 2 if body == "Sun" else 60.0

    monkeypatch.setattr(longitude, "_resolve_longitude", position)
    for end in (0.3, 0.5):
        graph = ebertin_graphic_ephemeris(
            0, end, cosmogram=ebertin_cosmogram({"Asc": 55 + offset}), bodies=(),
            moving_midpoints=(("Sun", "Mars"),), include_lunations=False, reader=object(),
        )
        assert tuple(hit.motion for hit in graph.crossings) == motions
        assert all(abs(hit.jd_ut1 - turn) < 0.001 for hit in graph.crossings)
        track, = graph.midpoint_tracks
        assert track.stations_jd_ut1 == pytest.approx((turn,), abs=1e-6)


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


@pytest.mark.parametrize("offset", [0, 1 / 8, 7 / 8, 5 / 4])
@pytest.mark.parametrize("shift", [0, 5 / 8])
def test_declination_equator_classification_uses_root_bracket(offset, shift, monkeypatch):
    origin = 2451545.0
    tick = ulp(origin)

    def position(body, jd, reader):
        t = jd - origin - shift * tick
        return t if body == "Sun" else offset * tick - 2 * t

    monkeypatch.setattr(declination, "_declination", position)
    graph = ebertin_declination_ephemeris(
        origin - 1, origin + 1, bodies=("Sun", "Venus"), reader=object(),
    )
    if offset == 0:
        shared, = graph.crossings
        assert shared.aspect == "parallel"
        assert shared.declination_deg == shared.target_declination_deg == shared.plot_deg == 0
    else:
        parallel, contra = sorted(graph.crossings, key=lambda hit: -hit.target_declination_deg)
        assert parallel.aspect == "parallel"
        assert parallel.declination_deg == parallel.target_declination_deg == parallel.plot_deg
        assert parallel.plot_deg / tick == pytest.approx(offset / 3)
        assert contra.aspect == "contraparallel"
        assert contra.declination_deg == -contra.target_declination_deg == contra.plot_deg
        assert contra.plot_deg / tick == pytest.approx(offset)
        if shift == 0 and offset == 1 / 8:
            assert parallel.jd_ut1 == contra.jd_ut1 == origin
    for hit in graph.crossings:
        for track, signed in zip(graph.tracks, (hit.declination_deg, hit.target_declination_deg), strict=True):
            assert any((p.jd_ut1, p.declination_deg, p.plot_deg) == (hit.jd_ut1, signed, hit.plot_deg) for p in track.points)

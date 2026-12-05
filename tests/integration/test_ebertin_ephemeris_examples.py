"""Fehling's and Argentina's printed diagram claims checked against DE441."""

from fractions import Fraction
from math import remainder

import pytest

from moira import ebertin_cosmogram, ebertin_graphic_ephemeris
from moira.julian import julian_day
from moira.planets import planet_at

_TWO_SECONDS = 2 / 86400


def _hits(graph, body, target, kind):
    return [hit for hit in graph.crossings if (hit.body, hit.target, hit.target_kind) == (body, target, kind)]


def _assert_crossing(reader, hit, jd, angle):
    assert hit.jd_ut1 == pytest.approx(jd, abs=_TWO_SECONDS)
    assert hit.angle_deg == angle
    assert hit.residual_deg < 1e-7

    def residual(t):
        lon = planet_at(hit.body, t, reader=reader).longitude
        target = (planet_at(hit.target, t, reader=reader).longitude
                  if hit.target_kind == "moving" else hit.target_longitude_deg)
        return remainder(lon - target - hit.directed_angle_deg, 360)

    assert abs(residual(hit.jd_ut1)) < 1e-6
    assert residual(hit.jd_ut1 - 1 / 1440) * residual(hit.jd_ut1 + 1 / 1440) < 0


def test_fehling_neptune_crossings_use_the_printed_radix_lines(planetary_reader):
    # Kosmopathie, pp. 115–116, Figs. 3–4. Use the printed zodiac coordinates,
    # independently of any reconstruction of Fehling's birth time.
    chart = ebertin_cosmogram({
        "Mars": 270 + 28 + Fraction(59, 60), "Saturn": 180 + 28 + Fraction(45, 60),
        "Moon": 240 + 18 + Fraction(47, 60), "Venus": 60 + 18 + Fraction(6, 60),
    })
    graph = ebertin_graphic_ephemeris(
        julian_day(1976, 1, 1), julian_day(1977, 1, 1), cosmogram=chart,
        bodies=("Neptune",), plot_step_days=12, include_lunations=False, reader=planetary_reader,
    )
    saturn = _hits(graph, "Neptune", "Saturn", "natal")
    assert [hit.motion for hit in saturn] == ["direct", "retrograde", "direct"]
    assert [hit.applying_start_kind for hit in saturn] == ["one_degree", "station", "one_degree"]
    for hit, jd in zip(saturn, (2442825.259596418, 2442882.217150426, 2443119.895311950), strict=True):
        _assert_crossing(planetary_reader, hit, jd, 45)
    mars, = _hits(graph, "Neptune", "Mars", "natal")
    _assert_crossing(planetary_reader, mars, 2443126.096971936, 45)
    assert saturn[0].directed_angle_deg == 45 and mars.directed_angle_deg == 315

    # The spring station is just short of the printed Mars line. The plate's
    # pen width does not resolve that miss and the December pass is exact.
    spring_station = graph.tracks[0].stations_jd_ut1[0]
    before_mars = mars.target_longitude_deg - 45 - planet_at(
        "Neptune", spring_station, reader=planetary_reader,
    ).longitude
    assert before_mars * 60 == pytest.approx(0.699, abs=0.01)
    boundary = planet_at("Neptune", mars.applying_from_jd_ut1, reader=planetary_reader).longitude
    assert mars.longitude_deg - boundary == pytest.approx(1, abs=1e-6)


def test_fehling_1980_saturn_neptune_squares_appear_as_two_crossings(planetary_reader):
    graph = ebertin_graphic_ephemeris(
        julian_day(1980, 1, 1), julian_day(1981, 1, 1),
        bodies=("Saturn", "Neptune"), include_lunations=False, reader=planetary_reader,
    )
    hits = _hits(graph, "Saturn", "Neptune", "moving")
    assert [hit.motion for hit in hits] == ["retrograde", "direct"]
    for hit, jd in zip(hits, (2444325.064445488, 2444413.264142703), strict=True):
        _assert_crossing(planetary_reader, hit, jd, 90)


def test_fehling_full_year_moon_track_with_all_midpoint_lines(planetary_reader):
    # Full Fig. 3 radix. Render the optional Moon track for Fig. 4's entire 1980 panel.
    printed = {
        "Sun": (32, 30), "Moon": (258, 47), "Mercury": (50, 31), "Venus": (78, 6),
        "Mars": (298, 59), "Jupiter": (259, 28), "Saturn": (208, 45), "Uranus": (349, 56),
        "Neptune": (137, 36), "Pluto": (100, 25), "North Node": (149, 2), "Asc": (263, 0), "MC": (203, 0),
    }
    chart = ebertin_cosmogram({name: degree + Fraction(minute, 60) for name, (degree, minute) in printed.items()})
    start, end = julian_day(1980, 1, 1), julian_day(1981, 1, 1)
    graph = ebertin_graphic_ephemeris(
        start, end, cosmogram=chart, bodies=("Moon",), include_midpoints=True,
        include_lunations=False, reader=planetary_reader,
    )
    track, = graph.tracks
    assert len(graph.natal_lines) == 91
    assert track.segments[0][0].jd_ut1 == start
    assert track.segments[-1][-1].jd_ut1 == end
    for left, right in zip(track.segments, track.segments[1:]):
        assert (left[-1].dial_45_deg, right[0].dial_45_deg) == (45, 0)
        assert left[-1].jd_ut1 == right[0].jd_ut1
    for line in graph.natal_lines:
        hits = _hits(graph, "Moon", line.name, line.kind)
        assert len(hits) in (107, 108)
        assert hits[0].jd_ut1 < start + 4
        assert hits[-1].jd_ut1 > end - 4
        assert all(hit.residual_deg <= 1e-7 and hit.motion == "direct" for hit in hits)
        assert all(a.jd_ut1 < b.applying_from_jd_ut1 <= b.jd_ut1 for a, b in zip(hits, hits[1:]))


def test_argentina_1982_moving_crossings_and_conventional_natal_overlay(planetary_reader):
    # Die Arbeitsmethode names an early-April moving crossing, the Moon
    # overlay and mid-June Jupiter contact. It does not specify the radix
    # epoch. Replay a separate, labeled noon-LMT Tucuman convention.
    natal = julian_day(1816, 7, 9, 16 + 20 / 60 + 52 / 3600)
    chart = ebertin_cosmogram({
        body: planet_at(body, natal, reader=planetary_reader).longitude for body in ("Moon", "Jupiter")
    })
    graph = ebertin_graphic_ephemeris(
        julian_day(1982, 1, 1), julian_day(1983, 1, 1), cosmogram=chart,
        bodies=("Saturn", "Uranus", "Jupiter"), reader=planetary_reader,
    )
    pair = _hits(graph, "Saturn", "Uranus", "moving")
    for hit, jd in zip(pair, (2445062.749849812, 2445161.708732643), strict=True):
        _assert_crossing(planetary_reader, hit, jd, 45)
    moon_line = next(line for line in graph.natal_lines if line.name == "Moon")
    assert pair[0].dial_45_deg - moon_line.dial_45_deg == pytest.approx(0.20038, abs=1e-4)
    saturn_moon = _hits(graph, "Saturn", "Moon", "natal")[0]
    uranus_moon = _hits(graph, "Uranus", "Moon", "natal")[1]
    _assert_crossing(planetary_reader, saturn_moon, 2445065.360111269, 90)
    _assert_crossing(planetary_reader, uranus_moon, 2445071.232473000, 45)
    jupiter = _hits(graph, "Jupiter", "Jupiter", "natal")
    for hit, jd in zip(jupiter, (2445143.932296079, 2445152.593257407), strict=True):
        _assert_crossing(planetary_reader, hit, jd, 0)
    assert [hit.motion for hit in jupiter] == ["retrograde", "direct"]
    assert {marker.phase for marker in graph.lunations} == {"New Moon", "Full Moon"}

"""Published 1960 and 1976 examples checked against independent DE441 geometry."""

from math import asin, cos, degrees, radians, remainder, sin

import pytest

from moira import ebertin_cosmogram, ebertin_declination_ephemeris, ebertin_graphic_ephemeris
from moira._ephemeris_time import _ut1_to_ephemeris_tt
from moira.julian import calendar_from_jd, julian_day
from moira.obliquity import true_obliquity
from moira.planets import planet_at

_TWO_SECONDS = 2 / 86400


def _bracket_root(residual, left, right):
    before = residual(left)
    assert before * residual(right) < 0
    while left < (middle := left + (right - left) / 2) < right:
        value = residual(middle)
        if value == 0:
            return middle
        if (value < 0) == (before < 0):
            left = middle
        else:
            right = middle
    return min((left, right), key=lambda jd: abs(residual(jd)))


def test_february_1960_supplement_cases_and_moving_half_sums(planetary_reader):
    # Combination of Stellar Influences, supplement pp. 234–235, E/11 and
    # E/12 captions. The source names the Saturn–radix Sun contacts and gives
    # dates of birth in the captions. Use noon UT1 for a declared replay.
    start, end = julian_day(1960, 2, 1), julian_day(1960, 3, 2)
    pairs = (("Sun", "Moon"), ("Jupiter", "Saturn"))

    def longitude(body, jd):
        return planet_at(body, jd, reader=planetary_reader).longitude

    def half_sum_phase(jd):
        return remainder(sum(longitude(body, jd) for body in pairs[0])
                         - sum(longitude(body, jd) for body in pairs[1]), 360)

    midpoint_root = _bracket_root(half_sum_phase, julian_day(1960, 2, 18), julian_day(1960, 2, 19))
    for year, day, printed_day, expected, clocks in (
        (1932, 8, 17, 2436984.8082377855, ((4, 19, 12), (6, 40, 0))),
        (1922, 9, 29, 2436989.2894692654, ((20, 56, 16), (22, 59, 29))),
    ):
        inferred = julian_day(year, 10, day)
        reference = longitude("Sun", inferred + 0.5)
        graph = ebertin_graphic_ephemeris(
            start, end, bodies=("Saturn",), moving_midpoints=pairs, include_lunations=False,
            cosmogram=ebertin_cosmogram({"Sun": reference}), reader=planetary_reader,
        )
        saturn, = [hit for hit in graph.crossings if hit.body == "Saturn" and hit.target_kind == "natal"]
        assert saturn.target == "Sun"
        assert saturn.directed_angle_deg == 90
        assert saturn.jd_ut1 == pytest.approx(expected, rel=0, abs=_TWO_SECONDS)
        # Sweep the full printed birth date as a sensitivity check on the
        # unspecified clock. Keep the source's event day separate from noon.
        bounds = []
        for clock in (inferred, inferred + 1):
            natal_sun = longitude("Sun", clock)
            bounds.append(_bracket_root(
                lambda jd: remainder(longitude("Saturn", jd) - natal_sun - 90, 360), start, end,
            ))
        assert bounds[0] < julian_day(1960, 2, printed_day) < bounds[1]
        printed_start = julian_day(1960, 2, printed_day)
        for event_jd, (h, m, s) in zip((printed_start, printed_start + 1), clocks, strict=True):
            saturn_lon = longitude("Saturn", event_jd)
            inferred_clock = _bracket_root(
                lambda jd: remainder(longitude("Sun", jd) + 90 - saturn_lon, 360), inferred, inferred + 1,
            )
            assert inferred_clock == pytest.approx(inferred + (3600 * h + 60 * m + s) / 86400,
                                                   rel=0, abs=_TWO_SECONDS)

        # An independent DE441 check of a pair of example tracks in the
        # reconstructed panel. The pair is selected for this replay.
        joined, = [hit for hit in graph.crossings
                   if hit.body_factors == pairs[0] and hit.target_factors == pairs[1] and hit.angle_deg == 0]
        assert joined.jd_ut1 == pytest.approx(midpoint_root, rel=0, abs=_TWO_SECONDS)
        assert abs(half_sum_phase(joined.jd_ut1)) < 1e-7
        assert tuple(track.factors for track in graph.midpoint_tracks) == pairs
        for track in graph.midpoint_tracks:
            for segment in track.segments:
                for p in segment:
                    phase = remainder(2 * p.longitude_deg - sum(longitude(body, p.jd_ut1) for body in track.factors), 360)
                    assert abs(phase) < 1e-10


def test_de441_mercury_venus_grazing_miss_does_not_abort_the_chart(planetary_reader):
    turn = 2442799.262962745
    radix = ebertin_cosmogram({"Asc": 104.34943391425326})
    for radius in (0.125, 2.0):
        graph = ebertin_graphic_ephemeris(
            turn - radius, turn + radius, bodies=(), moving_midpoints=(("Mercury", "Venus"),),
            cosmogram=radix, include_lunations=False, reader=planetary_reader,
        )
        assert graph.crossings == ()
        track, = graph.midpoint_tracks
        station, = track.stations_jd_ut1
        assert station == pytest.approx(turn, abs=_TWO_SECONDS, rel=0)
        first, second = (planet_at(name, station, reader=planetary_reader).longitude for name in track.factors)
        miss = abs(remainder(first + second - 2 * radix.positions[0].longitude_deg, 360)) / 2
        assert miss == pytest.approx(1e-8, abs=1e-10)


def test_july_1976_declination_plate_crossings(planetary_reader):
    # Astrological Healing, pp. 347–348, Fig. 146. Ebertin names all three
    # crossings against Neptune. The independent solve identifies their signs.
    graph = ebertin_declination_ephemeris(
        julian_day(1976, 7, 15), julian_day(1976, 7, 26),
        bodies=("Sun", "Venus", "Mercury", "Neptune"), plot_step_days=11,
        reader=planetary_reader,
    )
    tracks = {track.body: track.points for track in graph.tracks}

    def signed(body, jd):
        p = planet_at(body, jd, reader=planetary_reader)
        epsilon = true_obliquity(_ut1_to_ephemeris_tt(jd, planetary_reader))
        lon, lat, obl = map(radians, (p.longitude, p.latitude, epsilon))
        return degrees(asin(sin(lat) * cos(obl) + cos(lat) * sin(obl) * sin(lon)))

    neptune = [hit for hit in graph.crossings if hit.target == "Neptune"]
    assert [(hit.body, calendar_from_jd(hit.jd_ut1)[2]) for hit in neptune] == [
        ("Venus", 17), ("Sun", 20), ("Mercury", 21),
    ]
    event_start, event_end = julian_day(1976, 7, 21), julian_day(1976, 7, 25)
    assert [hit.body for hit in neptune if event_start <= hit.jd_ut1 < event_end] == ["Mercury"]
    for hit, jd in zip(neptune, (2442977.057211129, 2442979.795914285, 2442981.005541565), strict=True):
        assert hit.target_kind == "moving"
        assert hit.aspect == "contraparallel"
        assert hit.jd_ut1 == pytest.approx(jd, rel=0, abs=_TWO_SECONDS)
        assert hit.declination_deg > 0 > hit.target_declination_deg
        root = _bracket_root(lambda t: signed(hit.body, t) + signed("Neptune", t), jd - 0.25, jd + 0.25)
        assert abs(hit.jd_ut1 - root) <= _TWO_SECONDS
        assert abs(signed(hit.body, hit.jd_ut1) + signed("Neptune", hit.jd_ut1)) <= 1e-7
        for name in (hit.body, hit.target):
            point, = [p for p in tracks[name] if p.jd_ut1 == hit.jd_ut1]
            assert point.plot_deg == hit.plot_deg

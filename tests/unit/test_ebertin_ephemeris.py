"""Synthetic and public-entry checks for Ebertin's graphic ephemeris."""

from types import SimpleNamespace

import pytest

import moira.ebertin_ephemeris as ephemeris
from moira import EbertinGraphicEphemeris, ebertin_cosmogram, ebertin_graphic_ephemeris
from moira.facade import ebertin_graphic_ephemeris as facade_ephemeris


def _mock_motion(monkeypatch, functions, stations=()):
    monkeypatch.setattr(ephemeris, "_resolve_longitude", lambda body, jd, _reader: functions[body](jd))
    monkeypatch.setattr(ephemeris, "find_stations", lambda *_args, **_kwargs: [
        SimpleNamespace(jd_ut=time) for time in stations
    ])


def test_direct_and_retrograde_seams_share_a_timestamp_and_keep_both_edges(monkeypatch):
    _mock_motion(monkeypatch, {"Sun": lambda jd: 44 + 2 * jd, "Mercury": lambda jd: 46 - 2 * jd})
    chart = ebertin_cosmogram({"Sun": 350, "Moon": 100, "Mars": 45})
    graph = ebertin_graphic_ephemeris(
        0, 1, cosmogram=chart, bodies=("Sun", "Mercury"),
        include_midpoints=True, include_lunations=False, reader=object(),
    )
    assert isinstance(graph, EbertinGraphicEphemeris)
    assert facade_ephemeris is ebertin_graphic_ephemeris
    sun, mercury = graph.tracks
    for track, sides in ((sun, (45, 0)), (mercury, (0, 45))):
        left, right = track.segments
        assert left[-1].jd_ut1 == right[0].jd_ut1 == 0.5
        assert (left[-1].dial_45_deg, right[0].dial_45_deg) == sides
        assert left[-1].longitude_deg == right[0].longitude_deg == 45
    moving = next(hit for hit in graph.crossings if hit.target_kind == "moving")
    assert (moving.body, moving.target, moving.angle_deg, moving.jd_ut1) == ("Sun", "Mercury", 0, 0.5)
    assert moving.applying_from_jd_ut1 is None
    natal = next(hit for hit in graph.crossings if hit.body == "Sun" and hit.target == "Mars")
    midpoint = next(hit for hit in graph.crossings if hit.body == "Sun" and hit.target == "Sun/Moon")
    assert (natal.target_kind, midpoint.target_kind) == ("natal", "midpoint")
    assert natal.jd_ut1 == midpoint.jd_ut1 == 0.5
    assert natal.applying_from_jd_ut1 == 0
    assert natal.applying_start_kind == "one_degree"


def test_station_keeps_two_exact_passes_independent_of_plot_cadence(monkeypatch):
    _mock_motion(monkeypatch, {"Mercury": lambda jd: 45.25 - 4 * (jd - 0.5) ** 2}, stations=(0.5,))
    chart = ebertin_cosmogram({"Mars": 45})
    keyword = dict(cosmogram=chart, bodies=("Mercury",), include_lunations=False, reader=object())
    sparse = ebertin_graphic_ephemeris(0, 1, plot_step_days=2, **keyword)
    dense = ebertin_graphic_ephemeris(0, 1, plot_step_days=0.1, **keyword)
    assert sparse.crossings == dense.crossings
    assert [hit.jd_ut1 for hit in sparse.crossings] == pytest.approx([0.25, 0.75], abs=1e-7)
    assert [hit.motion for hit in sparse.crossings] == ["direct", "retrograde"]
    assert [hit.applying_start_kind for hit in sparse.crossings] == ["study_start", "station"]
    assert [hit.applying_from_jd_ut1 for hit in sparse.crossings] == [0, 0.5]
    assert len(sparse.tracks[0].segments) == 3
    assert sparse.tracks[0].stations_jd_ut1 == (0.5,)


def test_stationary_seam_touch_stays_on_one_edge(monkeypatch):
    _mock_motion(monkeypatch, {"Mercury": lambda jd: 45 - (jd - 0.5) ** 2}, stations=(0.5,))
    graph = ebertin_graphic_ephemeris(
        0, 1, cosmogram=ebertin_cosmogram({"Mars": 45}), bodies=("Mercury",),
        include_lunations=False, reader=object(),
    )
    segment, = graph.tracks[0].segments
    assert [(p.jd_ut1, p.dial_45_deg) for p in segment] == [(0, 44.75), (0.5, 45), (1, 44.75)]
    hit, = graph.crossings
    assert (hit.jd_ut1, hit.angle_deg, hit.motion) == (0.5, 0, "stationary")


@pytest.mark.parametrize(("start", "expected"), [(44, (44, 45)), (45, (0, 1)), (46, (1, 2))])
def test_range_endpoints_do_not_create_single_point_seam_segments(monkeypatch, start, expected):
    _mock_motion(monkeypatch, {"Sun": lambda jd: start + jd})
    graph = ebertin_graphic_ephemeris(0, 1, bodies=("Sun",), include_lunations=False, reader=object())
    segment, = graph.tracks[0].segments
    assert tuple(p.dial_45_deg for p in segment) == expected


@pytest.mark.parametrize("kwargs", [
    {"plot_step_days": 0}, {"plot_step_days": True}, {"plot_step_days": 1e-10},
    {"bodies": ("Sun", "Sun")}, {"bodies": ("Cupido",)}, {"include_lunations": 1},
])
def test_invalid_inputs_fail_before_ephemeris_access(kwargs):
    with pytest.raises(ValueError):
        ebertin_graphic_ephemeris(0, 1, **kwargs)

"""Ebertin's life diagrams checked against Fehling and Moira's progression engine."""

from fractions import Fraction
from math import remainder

import pytest

from moira import EbertinLifeDiagram, ebertin_cosmogram, ebertin_life_diagram
from moira.julian import calendar_from_jd, julian_day, utc_datetime_from_ut1
from moira.planets import planet_at
from moira.progressions import secondary_progression_declination, solar_arc

# Kosmopathie, Figs. 3 and 6. The inferred UT1 epoch independently matches
# the printed Moon, whose minutes and unknown clock limit the reconstruction.
_FEHLING_EPOCH = 2423898.3834405458
_FEHLING_LONGITUDES = {
    "Sun": (32, 30), "Moon": (258, 47), "Mercury": (50, 31), "Venus": (78, 6),
    "Mars": (298, 59), "Jupiter": (259, 28), "Saturn": (208, 45), "Uranus": (349, 56),
    "Neptune": (137, 36), "Pluto": (100, 25), "North Node": (149, 2), "Asc": (263, 0),
    "MC": (203, 0),
}


def test_fehling_secondary_life_diagram_matches_the_plate_geometry(planetary_reader):
    printed = {name: degree + Fraction(minute, 60) for name, (degree, minute) in _FEHLING_LONGITUDES.items()}
    cosmogram = ebertin_cosmogram(printed)
    assert planet_at("Moon", _FEHLING_EPOCH, reader=planetary_reader).longitude == pytest.approx(
        float(printed["Moon"]), abs=1e-7,
    )
    result = ebertin_life_diagram(_FEHLING_EPOCH, cosmogram=cosmogram, age_start_years=10, reader=planetary_reader)

    assert isinstance(result, EbertinLifeDiagram)
    assert (result.age_start_years, result.age_end_years, result.dial_size_deg) == (10, 60, 45)
    assert result.radix_source == "supplied"
    lines = {line.name: line for line in result.radix_lines}
    assert len(lines) == 13
    for name, coordinate in printed.items():
        assert lines[name].coordinate_deg == float(coordinate)
        assert lines[name].plot_deg == pytest.approx(float(coordinate % 45), abs=1e-12)

    tracks = {track.body: track for track in result.tracks}
    assert "Moon" not in tracks
    for track in tracks.values():
        first, last = track.segments[0][0], track.segments[-1][-1]
        assert (first.age_years, last.age_years) == (10, 60)
        assert (first.ephemeris_jd_ut1, last.ephemeris_jd_ut1) == (_FEHLING_EPOCH + 10, _FEHLING_EPOCH + 60)
    for left, right in zip(tracks["Sun"].segments, tracks["Sun"].segments[1:]):
        assert (left[-1].plot_deg, right[0].plot_deg) == (45, 0)
        assert left[-1].ephemeris_jd_ut1 == right[0].ephemeris_jd_ut1

    jupiter = [hit for hit in result.crossings if hit.body == "Jupiter" and hit.line.name in ("Mars", "Saturn")]
    assert len(jupiter) == 2
    for hit, expected in zip(jupiter, (
        ("Mars", 315, 2423950.818770906, (1976, 9, 28)),
        ("Saturn", 45, 2423952.703239116, (1978, 8, 17)),
    ), strict=True):
        name, branch, jd, date = expected
        assert (hit.line.name, hit.aspect, hit.angle_deg, hit.directed_angle_deg, hit.motion) == (
            name, "longitude", 45, branch, "retrograde",
        )
        assert hit.point.ephemeris_jd_ut1 == pytest.approx(jd, rel=0, abs=2 / 86400)
        assert hit.point.age_years == pytest.approx(jd - _FEHLING_EPOCH, abs=2 / 86400)
        assert calendar_from_jd(hit.point.life_jd_ut1)[:3] == date
        assert hit.point.plot_deg == lines[name].plot_deg

        def residual(jd_ut1):
            return remainder(
                planet_at("Jupiter", jd_ut1, reader=planetary_reader).longitude - float(printed[name]) - branch,
                360,
            )

        assert abs(residual(hit.point.ephemeris_jd_ut1)) <= 1e-7
        assert residual(hit.point.ephemeris_jd_ut1 - 1 / 1440) > 0 > residual(hit.point.ephemeris_jd_ut1 + 1 / 1440)

    # Fig. 6 draws Venus first increasing down the page and then retrograding
    # up after the bend near age 48. Keep the physical station in the plot.
    station_age, = tracks["Venus"].station_ages_years
    assert station_age == pytest.approx(48.151462555, abs=2 / 86400)
    segment = next(seg for seg in tracks["Venus"].segments if seg[0].age_years < station_age < seg[-1].age_years)
    index = next(i for i, item in enumerate(segment) if item.age_years == station_age)
    assert segment[index].plot_deg == pytest.approx(17.583457681, abs=1e-7)
    assert segment[index - 1].plot_deg < segment[index].plot_deg > segment[index + 1].plot_deg


@pytest.mark.parametrize(
    ("mode", "engine"),
    [("solar_arc", solar_arc), ("progressed_declination", secondary_progression_declination)],
)
def test_life_diagram_modes_match_the_progression_engine(mode, engine, planetary_reader):
    natal = julian_day(1924, 4, 22, 21.2)
    diagram = ebertin_life_diagram(
        natal, mode=mode, bodies=("Venus", "Saturn"), age_start_years=11, age_end_years=13,
        plot_step_years=1, reader=planetary_reader,
    )
    for track in diagram.tracks:
        point = next(p for seg in track.segments for p in seg if p.age_years == 12)
        assert point.ephemeris_jd_ut1 == natal + 12
        chart = engine(natal, utc_datetime_from_ut1(point.life_jd_ut1), bodies=[track.body], reader=planetary_reader)
        if mode == "solar_arc":
            expected = chart.positions[track.body].longitude
            displayed = expected % 45
        else:
            expected = chart.positions[track.body].declination
            displayed = abs(expected)
        assert point.coordinate_deg == pytest.approx(expected, abs=1e-8)
        assert point.plot_deg == pytest.approx(displayed, abs=1e-8)


@pytest.mark.parametrize(("offset", "count"), [(-1e-8, 2), (1e-8, 0), (-1e-6, 2)])
def test_de441_solstice_grazes_are_stable_when_the_study_and_plot_grids_change(offset, count, planetary_reader):
    # Independently maximized apparent geocentric Sun declination near the
    # June 2000 solstice in DE441. Place its peak between default plot samples.
    peak_jd = 2451716.5718400558
    peak_declination = 23.437844164904284
    natal = peak_jd - 1.125
    target = peak_declination + offset
    radix = ebertin_cosmogram({"Asc": 0}, declinations={"Asc": target})
    parameters = {"mode": "progressed_declination", "cosmogram": radix, "bodies": ("Sun",),
                  "reader": planetary_reader}
    default = ebertin_life_diagram(natal, age_start_years=1, age_end_years=1.25, **parameters)
    dense = ebertin_life_diagram(natal, age_start_years=1, age_end_years=1.25, plot_step_years=0.01, **parameters)
    wide = ebertin_life_diagram(natal, age_start_years=0.98, age_end_years=1.3, **parameters)
    assert default.crossings == dense.crossings
    assert len(default.crossings) == len(wide.crossings) == count
    assert [hit.point.age_years for hit in default.crossings] == pytest.approx(
        [hit.point.age_years for hit in wide.crossings], rel=0, abs=1e-6,
    )
    segment, = default.tracks[0].segments
    peak = max(segment, key=lambda point: point.plot_deg)
    assert peak.age_years == pytest.approx(1.125, rel=0, abs=1e-4)
    assert max(segment[0].plot_deg, segment[-1].plot_deg) < target
    if count:
        before, after = default.crossings
        assert (before.motion, after.motion) == ("northward", "southward")
        assert before.point in segment and after.point in segment
        assert before.point.plot_deg == after.point.plot_deg == target < peak.plot_deg
        assert before.point.age_years < peak.age_years < after.point.age_years
    else:
        assert peak.plot_deg < target

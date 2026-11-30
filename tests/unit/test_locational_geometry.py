"""Independent forward checks and synthetic coverage fixtures for locational geometry."""

from datetime import datetime
import math
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import erfa
import pytest

from moira._angular_search import AngularSearchEvidence, tt_bounds
from moira._event_search.frames import Differential
from moira._event_search.intervals import EnclosureUnavailable, Interval
from moira._geodetic_birth_time import _cover_range
from moira._relocated_arrivals import _resolve_plane
from moira.astrocartography import acg_lines, prime_vertical_loci, subplanetary_points, zenith_nadir_points
from moira.geodetic_curves import GeodeticBirthTimeLoci, geodetic_birth_time_membership
from moira.julian import jd_from_datetime, utc_to_ut1
from moira.spk_reader import OutOfRangeError


def test_zenith_nadir_follow_geodetic_normal_and_preserve_radial_result():
    directions = {"Body": (10.0, 45.0), "Pole": (129.0, -90.0)}
    gast = 190.0
    zenith, nadir, south, north = zenith_nadir_points(directions, gast)
    assert (zenith.latitude, zenith.longitude) == (45.0, -180.0)
    assert (nadir.latitude, nadir.longitude) == (-45.0, 0.0)
    assert (south.latitude, south.longitude, north.latitude, north.longitude) == (-90.0, None, 90.0, None)
    for point, expected in ((zenith, 90.0), (nadir, -90.0)):
        h, d, p = map(math.radians, (gast + point.longitude - 10.0, 45.0, point.latitude))
        assert math.degrees(erfa.hd2ae(h, d, p)[1]) == pytest.approx(expected, abs=1e-12)
    radial = subplanetary_points({"Body": directions["Body"]}, gast)[0]
    assert radial.latitude == pytest.approx(45.19242321598192, abs=1e-12)
    x, y, z = erfa.gd2gc(1, math.radians(radial.longitude), math.radians(radial.latitude), 0.0)
    assert math.degrees(math.atan2(z, math.hypot(x, y))) == pytest.approx(45.0, abs=1e-12)
    assert math.degrees(erfa.hd2ae(0.0, math.pi / 4.0, math.radians(radial.latitude))[1]) == pytest.approx(
        89.80757678401808, abs=1e-12,
    )


@pytest.mark.parametrize("declination", [-89.999, -30.0, -1e-8, -1e-16, 0.0, 1e-16, 1e-8, 23.0, 89.999])
def test_prime_vertical_runs_against_erfa_on_both_date_line_sides(declination):
    direction = {"Body": (40.0, declination)}
    gast = 218.0
    result, = prime_vertical_loci(direction, gast, sample_step_deg=5.0)
    assert len(result.runs) == 4
    assert {run.branch for run in result.runs} == {"VX", "AVX"}
    for run in result.runs:
        assert all(abs(b[0] - a[0]) <= 5.000000000001 for a, b in zip(run.coordinates, run.coordinates[1:]))
        longitudes = [lon for _, lon in run.coordinates if lon is not None]
        if len(set(longitudes)) > 1:
            assert all(0 <= b - a <= 5.000000000001 for a, b in zip(longitudes, longitudes[1:]))
        for i, (lat, lon) in enumerate(run.coordinates):
            if lon is None:
                assert abs(lat) == 90 and i in (0, len(run.coordinates) - 1)
                continue
            h, d, p = map(math.radians, (gast + lon - 40.0, declination, lat))
            azimuth, altitude = erfa.hd2ae(h, d, p)
            assert math.cos(altitude) * math.cos(azimuth) == pytest.approx(0, abs=3e-14)
            if i in (0, len(run.coordinates) - 1):
                continue
            east = math.cos(altitude) * math.sin(azimuth)
            if run.branch == "VX":
                assert east < 0.0
            else:
                assert east > 0.0
    if declination == 0:
        meridians = [run for run in result.runs if run.coordinates[0][1] is None]
        assert [run.coordinates[9] for run in meridians] == [
            (-45.0, -268.0), (-45.0, -88.0),
        ]


def test_prime_vertical_poles_and_legacy_four_angles():
    directions = {"North": (1.0, 90.0), "South": (1.0, -90.0)}
    for locus in prime_vertical_loci(directions, 22.0):
        assert locus.runs == ()
        assert locus.indeterminate_poles == (-90.0, 90.0)
    assert {line.line_type for line in acg_lines({"Body": (40.0, 20.0)}, 218.0)} == {
        "MC", "IC", "ASC", "DSC",
    }
    with pytest.raises(ValueError, match="declination"):
        zenith_nadir_points({"Body": (0.0, 91.0)}, 0.0)
    with pytest.raises(ValueError, match="sample_step"):
        prime_vertical_loci(directions, 22.0, sample_step_deg=0)


class _Meter:
    counts = {"subdivisions": 0}

    def tick(self, *_args):
        pass


def _clock(a, b):
    box, mid = Interval(a, b), (a + b) / 2
    return Differential(box, Interval.point(1.0), Interval.point(mid), (box - mid).magnitude)


@pytest.mark.parametrize("tangent", [False, True])
def test_timed_crossings_at_grid_boundaries_and_tangent(tangent):
    start, end = 100.0, 102.2
    first = start + 1.0 - 2 / 86400.0
    second = first if tangent else first + 0.83
    astronomy = SimpleNamespace(clock=SimpleNamespace(jet=_clock), meter=_Meter())

    def inertial(a, b):
        t = _clock(a, b)
        return (t - first) * (t - second), Differential.point(1.0), Differential.point(0.0)

    def point(t, axis):
        return axis[0] * (t - first) * (t - second) + axis[1], 1.0

    events, gaps = _resolve_plane(astronomy, inertial, point, (1., 0., 0.), (0., 1., 0.),
                                 ("MC", "IC"), start, end)
    if tangent:
        assert events == ()
        assert any(g.lower_jd_ut1 <= first <= g.upper_jd_ut1 for g in gaps)
    else:
        assert not gaps
        assert [event.direction for event in events] == ["decreasing", "increasing"]
        assert [event.jd_ut1 for event in events] == pytest.approx([first, second], abs=1e-9)
        assert [event.angle for event in events] == ["MC", "MC"]


@pytest.mark.parametrize("root", [100.0, 101.0])
def test_timed_range_owns_exact_closed_boundary_once(root):
    astronomy = SimpleNamespace(clock=SimpleNamespace(jet=_clock), meter=_Meter())

    def inertial(a, b):
        t = _clock(a, b)
        return t - root, Differential.point(-1.0), Differential.point(0.0)

    def point(t, axis):
        return axis[0] * (t - root) - axis[1], 1.0

    events, gaps = _resolve_plane(astronomy, inertial, point, (1., 0., 0.), (0., 1., 0.),
                                 ("MC", "IC"), 100.0, 101.0)
    assert not gaps
    event, = events
    assert (event.angle, event.jd_ut1) == ("IC", root)


def test_source_clock_keeps_unavailable_boxes_and_requests_mixed_subdivision():
    def epoch(jd):
        if jd < 2461000.0:
            raise OutOfRangeError("synthetic miss", True)
        return SimpleNamespace(identity="synthetic_clock")

    astronomy = SimpleNamespace(context=SimpleNamespace(epoch=epoch), tt=Interval)
    with pytest.raises(EnclosureUnavailable, match="coverage_unavailable"):
        tt_bounds(astronomy, 2460998.0, 2460999.0)
    with pytest.raises(EnclosureUnavailable, match="coverage_requires_subdivision"):
        tt_bounds(astronomy, 2460999.0, 2461001.0)
    assert tt_bounds(astronomy, 2461000.0, 2461001.0) == Interval(2461000.0, 2461001.0)


def test_geodetic_range_retains_gap_and_uses_circular_arcs():
    def point(t):
        return (359.5 + 2 * t + (3.0 if t >= 0.6 else 0.0)) % 360.0

    def enclose(a, b, reference):
        if a < 0.6 and b > 0.4:
            raise EnclosureUnavailable("synthetic_spk_coverage_requires_subdivision")
        lower = point(a)
        lower += 360 * round((reference - lower) / 360)
        rate = Interval.point(2)
        upper = lower + 2 * (b - a)
        span = Interval(lower, upper).expand(3e-13)
        return Differential(span, rate), _clock(a, b)

    cells, gaps = _cover_range(enclose, point, 0.0, 1.0, _Meter(), 1e-4)
    assert all(c.upper_jd_ut1 <= 0.4 or c.lower_jd_ut1 >= 0.6 for c in cells)
    assert gaps and any(g.lower_jd_ut1 <= 0.5 <= g.upper_jd_ut1 for g in gaps)
    evidence = AngularSearchEvidence((), 0, 0)
    result = GeodeticBirthTimeLoci("Mercury", 23.44, 1e-4, (0., 1.), cells, gaps, evidence)
    assert geodetic_birth_time_membership(result, 0.0, 0.1, "MC").status == "possible"
    assert geodetic_birth_time_membership(result, 0.0, 2.0, "MC").status == "indeterminate"
    polar = geodetic_birth_time_membership(result, 90.0, 0.1, "ASC")
    assert (polar.status, polar.reason) == ("indeterminate", "polar_refusal")


@pytest.mark.parametrize("month, day, hours", [(3, 8, 23), (11, 1, 25)])
def test_geodetic_range_uses_resolved_civil_window(month, day, hours):
    zone = ZoneInfo("America/New_York")
    start, end = [utc_to_ut1(jd_from_datetime(datetime(2026, month, d, tzinfo=zone))) for d in (day, day + 1)]
    assert (end - start) * 24 == pytest.approx(hours, abs=1e-5)

    def point(t):
        return (359.5 + 2 * (t - start)) % 360.0

    def enclose(a, b, reference):
        x = 359.5 + 2 * (_clock(a, b) - start)
        x -= 360 * round((359.5 + 2 * ((a + b) / 2 - start) - reference) / 360)
        return x, _clock(a, b)

    cells, gaps = _cover_range(enclose, point, start, end, _Meter(), 1e-4)
    assert not gaps
    assert (cells[0].lower_jd_ut1, cells[-1].upper_jd_ut1) == (start, end)
    result = GeodeticBirthTimeLoci("Sun", 23.44, 1e-4, (start, end), cells, gaps, AngularSearchEvidence((), 0, 0))
    assert geodetic_birth_time_membership(result, 10.0, 0.2, "MC").status == "possible"
    assert geodetic_birth_time_membership(result, 0.0, -0.5, "MC").reason == "forward_point"
    assert geodetic_birth_time_membership(result, -10.0, 2.0, "MC").status == "outside"
    assert geodetic_birth_time_membership(result, 0.0, -90.0, "ASC").status == "possible"
    assert geodetic_birth_time_membership(result, 0.0, 90.0, "DSC").status == "possible"
    assert geodetic_birth_time_membership(result, 0.0, -180.0, "IC").status == "possible"

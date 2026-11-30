"""Hostile geographic and numerical seams for the locational engine additions."""
from __future__ import annotations

import math
from types import SimpleNamespace

import erfa
import pytest

from moira._angular_search import AngularSearchEvidence
from moira._paran_lunar import _isolate_circle_roots
from moira.astrocartography import prime_vertical_loci, zenith_nadir_points
from moira.geodetic_curves import GeodeticBirthTimeLoci, GeodeticLongitudeCell, geodetic_birth_time_membership
from moira.local_space import local_space_destination_alignment
from moira.paran_contacts import finite_distance_moon_paran_contacts, fixed_direction_paran_contacts


def test_zenith_keeps_sub_ulp_greenwich_separation_and_canonical_date_line():
    directions = {"near": (1e-14, 23), "on": (0, 23), "near_date_line": (180, 23)}
    zenith, _, greenwich, nadir, date_line, _ = zenith_nadir_points(directions, 0)
    assert zenith.longitude == 1e-14
    assert greenwich.longitude == 0.0
    assert nadir.longitude == date_line.longitude == -180.0
    # Shift before rounding so the nadir can retain a tiny positive offset.
    _, near_nadir = zenith_nadir_points({"test": (-180.0, -23)}, -1e-14)
    assert near_nadir.longitude == 1e-14


@pytest.mark.parametrize("sign", [-1, 1])
def test_prime_vertical_one_ulp_from_celestial_pole_preserves_geographic_endpoints(sign):
    declination = sign * math.nextafter(90.0, 0.0)
    result, = prime_vertical_loci({"Body": (0.0, declination)}, 0.0)
    assert len(result.runs) == 4 and not result.indeterminate_poles
    for run in result.runs:
        assert sum(abs(lat) == 90 for lat, _ in run.coordinates) == 1
        for lat, lon in run.coordinates:
            if abs(lat) == 90:
                assert lon is None
                continue
            az, alt = erfa.hd2ae(*map(math.radians, (lon, declination, lat)))
            assert abs(math.cos(alt) * math.cos(az)) < 1e-14


def test_local_space_same_near_pole_uses_spherical_half_angle_geometry():
    latitude = math.nextafter(90.0, 0.0)
    colatitude = math.radians(90.0 - latitude)
    delta = math.radians(135.0)
    result = local_space_destination_alignment((latitude, 0.0), (latitude, 135.0), 0.0)
    expected_angle = 2 * math.asin(math.sin(colatitude) * math.sin(delta / 2))
    assert result.status == "resolved"
    assert result.destination_bearing_deg == pytest.approx(22.5, abs=1e-12)
    assert result.central_angle_deg == pytest.approx(math.degrees(expected_angle), rel=1e-12, abs=0.0)
    assert result.bearing_projection_norm == pytest.approx(math.sin(expected_angle), rel=1e-12, abs=0.0)


def test_local_space_near_opposite_poles_combines_distinct_colatitudes_before_rounding():
    latitude = math.nextafter(90.0, 0.0)
    destination = math.nextafter(math.nextafter(-90.0, 0.0), 0.0)
    result = local_space_destination_alignment((latitude, 0.0), (destination, 0.0), 0.0)
    from_antipode = math.radians((90.0 - latitude) + (90.0 + destination))
    assert result.status == "resolved"
    assert result.destination_bearing_deg == 180.0
    assert result.bearing_projection_norm == pytest.approx(math.sin(from_antipode), rel=1e-12, abs=0.0)


def test_fixed_paran_distinguishes_a_pole_from_unresolved_near_polar_contacts():
    result = fixed_direction_paran_contacts({"A": (0.0, 0.0), "B": (45.0, 1e-14)},
                                            jd_ut1=2451545.0, gast_deg=0.0)
    hh = [row for row in result.diagnostics if row.locus1 == row.locus2 == "horizon"]
    mm = [row for row in result.diagnostics if row.locus1 == row.locus2 == "meridian"]
    # Two non-equatorial planes intersect just off the geographic poles.
    assert {row.status for row in hh} == {"ill_conditioned"}
    assert {row.status for row in mm} == {"polar_contact"}
    assert not result.coverage_complete


def test_fixed_paran_pole_proof_uses_angles_before_sine_rounding():
    altitude = 75.0
    other_dec = math.nextafter(altitude, 90.0)
    # At the north pole ERFA's altitude identity reduces to declination.
    # A and B differ by one ulp even when both Cartesian sin(alt) values tie.
    result = fixed_direction_paran_contacts(
        {"A": (0.0, altitude), "B": (90.0, other_dec)}, jd_ut1=2451545.0,
        gast_deg=0.0, horizon_altitude_deg=altitude,
    )
    assert any(row.locus1 == row.locus2 == "horizon" and row.status == "ill_conditioned"
               for row in result.diagnostics)
    assert all(row.status != "polar_contact" for row in result.diagnostics if row.locus1 == row.locus2 == "horizon")


def test_lunar_budget_exhaustion_keeps_a_full_circle_of_possible_contacts(monkeypatch):
    monkeypatch.setattr("moira._paran_lunar._MAX_INTERVALS", 11)
    roots, gaps = _isolate_circle_roots(lambda _phase: 0.0)
    assert roots == []
    assert sum(gap.end - gap.start for gap in gaps) == pytest.approx(math.tau, abs=1e-14)
    assert all(a.end <= b.start for a, b in zip(gaps, gaps[1:]))


@pytest.mark.parametrize("pole_offset_deg", [1e-10, 1e-13, 0.0])
def test_lunar_near_pole_uncertainty_has_no_precise_longitude(monkeypatch, pole_offset_deg):
    distance = 384400.0
    moon = SimpleNamespace(x=distance, y=0.0, z=0.0)
    monkeypatch.setattr("moira.planets.planet_at", lambda *args, **kwargs: moon)
    monkeypatch.setattr("moira.corrections.apply_diurnal_aberration", lambda xyz, *args, **kwargs: xyz)
    monkeypatch.setattr("moira.corrections.PolarMotionRegistry.polar_motion_at", lambda jd: (0.0, 0.0))
    phi = math.radians(90.0 - pole_offset_deg)
    observer = erfa.gd2gc(1, 0.0, phi, 0.0) / 1000.0
    ra, dec = erfa.c2s((moon.x - observer[0], -observer[1], -observer[2]))
    horizon = math.degrees(erfa.hd2ae(-ra, dec, phi)[1])
    result = finite_distance_moon_paran_contacts(
        {"Moon": (0, 0), "Other": (0, 20)},
        jd_ut1=2451545.0, gast_deg=0.0, horizon_altitude_deg=horizon,
    )
    assert not result.coverage_complete
    assert any(
        row.locus1 == "horizon" and row.locus2 == "meridian"
        and row.status in {"lunar_interval_unresolved", "lunar_branch_unresolved", "ill_conditioned"}
        and row.parameter_interval_rad is not None
        for row in result.diagnostics
    )
    assert all(abs(row.latitude_deg) < 89.999 for row in result.contacts if row.angle1 in ("ASC", "DSC"))


@pytest.mark.parametrize("point_witness", [(), ((1.0, 360.0),)])
def test_geodetic_near_aries_does_not_use_a_rounded_turn_as_equality(point_witness):
    cell = GeodeticLongitudeCell(1.0, 2.0, (359.9, 360.0), (359.9, 360.0), point_witness, (0.1, 0.1))
    loci = GeodeticBirthTimeLoci("Sun", 23.44, .001, (1.0, 2.0), (cell,), (), AngularSearchEvidence((), 0, 0))
    assert geodetic_birth_time_membership(loci, 0.0, 0.0, "MC").status == "possible"
    assert geodetic_birth_time_membership(loci, 0.0, 1e-14, "MC").status == "outside"


def test_seeded_zenith_turn_reduction_matches_exact_dyadic_geometry():
    import random
    from fractions import Fraction

    rng = random.Random(94173)
    angles = [0.0, 1e-14, -1e-14, 180.0, -180.0, math.nextafter(180.0, 0.0),
              math.nextafter(-180.0, -math.inf), 1e300, -1e300]
    pairs = [(ra, gast) for ra in angles for gast in angles]
    pairs.extend((rng.uniform(-1e6, 1e6), rng.uniform(-1e6, 1e6)) for _ in range(256))
    for ra, gast in pairs:
        points = zenith_nadir_points({"X": (ra, 45.0)}, gast)
        for point, offset in zip(points, (0, 180), strict=True):
            exact = (Fraction(ra) - Fraction(gast) + offset + 180) % 360 - 180
            expected = float(exact)
            assert point.longitude == (-180.0 if expected == 180.0 else expected)


def test_timed_solver_keeps_covered_crossing_next_to_gap():
    from moira._event_search.frames import Differential
    from moira._event_search.intervals import EnclosureUnavailable, Interval
    from moira._relocated_arrivals import _resolve_plane

    # The same linear signal has a source hole and a later ordinary root.
    root = 101.25
    gap_lower, gap_upper = 100.5, 100.75

    def clock(a, b):
        value, mid = Interval(a, b), (a + b) / 2.0
        return Differential(value, Interval.point(1), Interval.point(mid), (value - mid).magnitude)

    def inertial(a, b):
        if a < gap_upper and b > gap_lower:
            reason = ("coverage_requires_subdivision" if b - a > .01 else "coverage_unavailable")
            raise EnclosureUnavailable(reason)
        return clock(a, b) - root, Differential.point(1), Differential.point(0)

    astronomy = SimpleNamespace(
        clock=SimpleNamespace(jet=clock),
        meter=SimpleNamespace(tick=lambda *_: None, counts={"subdivisions": 0}),
    )
    events, gaps = _resolve_plane(
        astronomy, inertial, lambda t, n: (n[0] * (t - root) + n[1], 1.0),
        (1., 0., 0.), (0., 1., 0.), ("MC", "IC"), 100.0, 102.0,
    )
    event, = events
    assert event.angle == "MC" and event.jd_ut1 == root
    assert any(g.lower_jd_ut1 <= 100.625 <= g.upper_jd_ut1 for g in gaps)
    assert all(g.upper_jd_ut1 < root for g in gaps)


def test_geodetic_range_keeps_canonical_point_even_when_its_lift_rounds_to_360():
    from moira._event_search.frames import Differential
    from moira._event_search.intervals import Interval
    from moira._geodetic_birth_time import _cover_range

    tiny = 1e-14
    start, end = 1.0, 1.25
    rate = Interval(-1.0, 1.0)
    box = Interval(359.99999, 360.00001)
    clock_rate = Differential.point(1.0)
    meter = SimpleNamespace(tick=lambda *_: None)

    def point(jd):
        return tiny if jd == end else math.nextafter(360.0, 0.0)

    def enclose(a, b, _reference):
        # A branch seam precludes interpolation. Only actual point witnesses
        # can establish which tiny angle was attained.
        return Differential(box, rate, centered=False), clock_rate

    cells, gaps = _cover_range(enclose, point, start, end, meter, 1e-3)
    cell, = cells
    assert not gaps and cell.attained_arc_deg is None
    assert cell.point_witnesses[-1] == (end, tiny)
    loci = GeodeticBirthTimeLoci("Sun", 23.44, 1e-3, (start, end), cells, (), AngularSearchEvidence((), 0, 0))
    assert geodetic_birth_time_membership(loci, 0.0, tiny, "MC").reason == "forward_point"
    assert geodetic_birth_time_membership(loci, 0.0, 0.0, "MC").status == "indeterminate"

"""Matched rays, source controls and disallowed terrestrial extrapolations."""

from dataclasses import replace
import json
from pathlib import Path

import pytest

import moira.local_crossings as lc
from moira.heliacal import PhysicalHorizonProfile, PhysicalHorizonSample
from moira.local_horizon import LocalHorizon, register_apparent_skyline
from moira.observer import Atmosphere, ObserverSite, station_refraction

SOURCE = json.loads((Path(__file__).parents[1] / "fixtures/observer_horizon/sources.json").read_text())
SITE = ObserverSite(40, 0, 0, 0)
AIR = Atmosphere(1005, 7, 0.8, "Note 63 control", reference=True)
HORIZON = LocalHorizon("constant", 2, angle_type="apparent")
START = 2461119.7500006654
REQUEST = lc.LocalCrossingRequest("Sun", SITE, HORIZON, START, START + 0.02, atmosphere=AIR)


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_optical_crossing_replays_independent_rays_and_jpl(planetary_reader):
    case = SOURCE["optical_control"]
    result = lc.find_local_crossings(REQUEST, reader=planetary_reader)
    assert not result.unresolved
    (entry,) = result.contacts
    p = entry.point
    assert p.optical_status == "applied"
    assert p.apparent_altitude_deg == pytest.approx(2, abs=2e-7)
    assert abs((p.apparent_boundary_deg - p.boundary_deg) - case["bend_deg"]) * 3600 < case["tolerance_arcsec"]
    expected = SOURCE["horizons"]["solar_track"]["cases"][5]["interpolated_s_after_0600_utc"]
    assert abs((p.jd_ut1 - START) * 86400 - expected) < SOURCE["horizons"]["crossing_tolerance_s"]
    assert lc.local_clearance_at(REQUEST, p.jd_ut1, reader=planetary_reader) == p
    before = lc.local_clearance_at(REQUEST, START, reader=planetary_reader)
    assert before.optical_status == "below_model_horizon"
    assert before.apparent_altitude_deg is None and before.geometric_altitude_deg < 0
    assert before.clearance_deg < 0


def test_unsupported_observations_do_not_make_crossings(monkeypatch):
    with pytest.raises(ValueError, match="atmosphere"):
        replace(REQUEST, atmosphere=None)
    with pytest.raises(ValueError, match="atmosphere"):
        replace(REQUEST, horizon=LocalHorizon())
    with pytest.raises(ValueError, match="airless"):
        LocalHorizon("sea", eye_above_water_m=1, sphere_radius_m=6371000, angle_type="apparent")
    with pytest.raises(ValueError, match="orthometric"):
        replace(REQUEST, site=ObserverSite(40, 0, 17))
    monkeypatch.setattr(lc, "_direction", lambda r, t, k: (90, 3, None))
    for change, reason in [(dict(atmosphere=replace(AIR, temperature_c=60)), "outside_model_environment"),
                           (dict(horizon=replace(HORIZON, altitude_deg=-0.1)), "unsupported_downward_boundary")]:
        req = replace(REQUEST, body="Sirius", **change)
        result = lc.find_local_crossings(req)
        assert result.unresolved[0].reason == reason
        assert not result.contacts and not result.clear_intervals
        point = lc.local_clearance_at(req, START)
        assert point.geometric_altitude_deg == 3
        assert point.apparent_altitude_deg is None and point.clearance_deg is None


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_apparent_profile_maps_its_interiors_and_limiting_ray(planetary_reader):
    profile = PhysicalHorizonProfile(tuple(PhysicalHorizonSample(a, 5 if a == 100 else 1)
                                           for a in range(0, 360, 10)), "test", "survey", "0" * 64)
    skyline = register_apparent_skyline(profile, SITE, resolution_deg=1, uncertainty_deg=0.01)
    with pytest.raises(ValueError, match="angle types"):
        LocalHorizon("profile", skyline=skyline)
    req = replace(REQUEST, horizon=LocalHorizon("profile", skyline=skyline, angle_type="apparent"),
                  criterion="any_disc")
    result = lc.find_local_crossings(req, reader=planetary_reader)
    assert not result.unresolved
    (entry,) = result.contacts
    ray = entry.point.limiting_ray
    observed = station_refraction(ray.boundary_altitude_deg, SITE, AIR)
    assert observed.status == "applied"
    assert observed.altitude_deg == pytest.approx(profile.apparent_altitude_at(ray.boundary_azimuth_deg),
                                                 abs=1e-7, rel=0)
    assert entry.point.apparent_limb_altitude_deg == pytest.approx(observed.altitude_deg, abs=1e-6)
    assert abs(ray.limb_azimuth_deg - entry.point.azimuth_deg) > 0.01


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_first_limb_can_clear_while_center_has_no_supported_ray(planetary_reader):
    req = replace(REQUEST, start_jd_ut1=START - 0.03,
                  horizon=LocalHorizon(angle_type="apparent"), criterion="any_disc")
    result = lc.find_local_crossings(req, reader=planetary_reader)
    assert not result.unresolved
    (entry,) = result.contacts
    point = entry.point
    assert entry.kind == "entry" and point.optical_status == "below_model_horizon"
    assert point.apparent_altitude_deg is None and point.apparent_boundary_deg == 0
    assert point.geometric_altitude_deg < point.boundary_deg < 0
    assert point.limiting_ray.limb_altitude_deg == pytest.approx(point.boundary_deg, abs=2e-7)
    assert result.initial_point.apparent_altitude_deg is None
    assert result.final_point.optical_status == "applied"

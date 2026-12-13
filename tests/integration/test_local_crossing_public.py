"""Binding identity and reader routing for the opt-in public surface."""

import pytest

import moira
import moira.facade as facade
from moira.sky import events


def test_export_identities():
    for name in ("ObserverSite", "Atmosphere", "LocalHorizon", "LocalCrossingRequest",
                 "LocalCrossingResult", "LocalClearance", "find_local_crossings", "local_clearance_at",
                 "GeodeticLocation", "SkyRefraction", "LimitingRay", "station_direction_at",
                 "station_refraction", "local_rise_set", "observed_local_space",
                 "local_contact_report", "local_observing_window", "observed_parans",
                 "observed_solar_day", "LocalRiseSet", "ObservedLocalSpace", "ContactReport",
                 "ObservingWindow", "ObservedParans", "ObservedSolarDay", "register_apparent_skyline",
                 "observer_from_geodetic"):
        for namespace in (moira, facade, events):
            assert name in namespace.__all__
            assert getattr(namespace, name) is getattr(events, name)


def test_pure_facade_operations_need_no_planetary_reader():
    # Simulate the façade after an unavailable kernel, without triggering a retry.
    engine = object.__new__(moira.Moira)
    engine._reader_obj = None
    engine._try_initialize_reader = lambda: pytest.fail("unexpected kernel lookup")
    location = moira.GeodeticLocation(40, 0, "geodetic", "WGS84", ellipsoidal_height_m=40)
    site = engine.observer_from_geodetic(location, instrument_offset_m=2,
                                         geoid_undulation_m=30, geoid_source="survey")
    assert (site.eye_ellipsoidal_m, site.eye_orthometric_m) == (42, 12)
    weather = moira.Atmosphere(1005, 7, 0.8, "control", reference=True)
    assert engine.station_refraction(2, site, weather) == events.station_refraction(2, site, weather)
    profile = moira.PhysicalHorizonProfile(
        tuple(moira.PhysicalHorizonSample(i, 2) for i in range(0, 360, 10)),
        "ridge", "survey", "a" * 64,
    )
    survey = engine.register_apparent_skyline(profile, site, resolution_deg=2, uncertainty_deg=0.1)
    assert survey.apparent and survey.site == site and survey.samples is profile


@pytest.mark.integration
@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_observation_companions_match_direct_reductions(moira_engine, planetary_reader, eclipse_calculator):
    from dataclasses import replace
    from moira.heliacal import _lunar_crescent_details_for_evening
    from moira.spk_reader import use_reader_override

    start = 2461119.5000006654
    site = moira.ObserverSite(40, 0, 0)
    req = events.LocalCrossingRequest("Sun", site, moira.LocalHorizon(), start, start + 1)
    with use_reader_override(planetary_reader):
        details = _lunar_crescent_details_for_evening(start, 40, 0)
    local = eclipse_calculator.solar_local_circumstances(2451400, 50, 0, kind="total")
    eclipse = replace(req, site=moira.ObserverSite(50, 0, 0), start_jd_ut1=local.event.jd_ut - 0.1,
                      end_jd_ut1=local.event.jd_ut + 0.1)
    for name, args in [
        ("station_direction_at", ("Moon", start, site)),
        ("local_rise_set", (req,)),
        ("observed_local_space", (req, start + 0.25)),
        ("local_contact_report", (eclipse, local)),
        ("local_observing_window", (replace(req, body="Moon"), details)),
        ("observed_parans", ((req, replace(req, body="Venus")),)),
        ("observed_solar_day", (replace(req, end_jd_ut1=start + 2),)),
    ]:
        assert getattr(moira_engine, name)(*args) == getattr(events, name)(*args, reader=planetary_reader)


@pytest.mark.integration
@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_facade_reader_and_event_identity(moira_engine, planetary_reader):
    request = events.LocalCrossingRequest("Sun", moira.ObserverSite(40, 0, 0), moira.LocalHorizon(),
                                          2461119.75, 2461119.77, criterion="full_disc")
    direct = events.find_local_crossings(request, reader=planetary_reader)
    assert direct == moira_engine.find_local_crossings(request)
    (event,) = direct.contacts
    assert event.point == moira_engine.local_clearance_at(request, event.point.jd_ut1)


@pytest.mark.integration
@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_pool_keeps_clock_identity_and_independent_height(planetary_reader):
    from dataclasses import replace
    from moira.spk_reader import KernelPool

    start = 2461119.5000006654
    req = events.LocalCrossingRequest("Moon", moira.ObserverSite(40, 0, 0), moira.LocalHorizon(),
                                      start, start + 1)
    pool = KernelPool([planetary_reader])
    direct = events.find_local_crossings(req, reader=planetary_reader)
    pooled = events.find_local_crossings(req, reader=pool)
    assert pooled.provenance.kernel == "DE441"
    assert len(pooled.provenance.kernel_sha256) == 64
    assert pooled.provenance == direct.provenance
    elevated = events.find_local_crossings(replace(req, site=moira.ObserverSite(40, 0, 2000)), reader=pool)
    assert elevated.initial_point.distance_km != direct.initial_point.distance_km
    assert abs(elevated.contacts[0].point.jd_ut1 - direct.contacts[0].point.jd_ut1) * 86400 > 0.05

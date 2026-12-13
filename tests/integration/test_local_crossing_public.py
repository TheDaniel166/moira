"""Binding identity and reader routing for the opt-in public surface."""

import pytest

import moira
import moira.facade as facade
from moira.sky import events


def test_export_identities():
    for name in ("ObserverSite", "Atmosphere", "LocalHorizon", "LocalCrossingRequest",
                 "LocalCrossingResult", "LocalClearance", "find_local_crossings", "local_clearance_at"):
        for namespace in (moira, facade, events):
            assert name in namespace.__all__
            assert getattr(namespace, name) is getattr(events, name)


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

"""Opt-in callers preserve the epochs and semantics of their source products."""

from dataclasses import replace

import pytest

from moira.local_crossings import LocalCrossingRequest
from moira.local_horizon import LocalHorizon
from moira.local_observation import local_rise_set, observed_local_space
from moira.observer import ObserverSite

pytestmark = [pytest.mark.integration, pytest.mark.requires_ephemeris(content_identity="DE441")]
SITE = ObserverSite(40, 0, 0)
START = 2461119.5000006654
REQUEST = LocalCrossingRequest("Sun", SITE, LocalHorizon("constant", 2), START, START + 1)


def test_local_space_and_rise_set(planetary_reader):
    result = local_rise_set(REQUEST, reader=planetary_reader)
    assert result.status == "unique"
    assert result.rise.point.jd_ut1 < result.setting.point.jd_ut1
    local = observed_local_space(REQUEST, START + 0.25 + 12 / 1440, reader=planetary_reader)
    assert local.position.is_above and local.observation.clearance_deg < 0
    assert local.position.altitude == local.observation.geometric_altitude_deg
    ambiguous = local_rise_set(replace(REQUEST, end_jd_ut1=START + 2), reader=planetary_reader)
    assert ambiguous.status == "ambiguous" and not ambiguous.rise and not ambiguous.setting
    assert len(ambiguous.search.contacts) == 4


def test_eclipse_and_occultation_source_epochs(eclipse_calculator, planetary_reader):
    from moira.local_observation import local_contact_report
    from moira.occultations import lunar_occultation
    from moira.spk_reader import use_reader_override

    solar = eclipse_calculator.solar_local_circumstances(2451400, 50, 0, kind="total")
    lunar = eclipse_calculator.lunar_local_circumstances(2451560, 51.5, -0.1, kind="total", mode="native")
    start = 2459921.49999976
    with use_reader_override(planetary_reader):
        event, = lunar_occultation("Mars", start, start + 0.5, observer_lat=40, observer_lon=-105)
    for product, site, body, times in [
        (solar, ObserverSite(50, 0, 0), "Sun", [solar.event.jd_ut]),
        (lunar, ObserverSite(51.5, -0.1, 0), "Moon",
         [getattr(lunar, k).jd_ut for k in ("p1", "u1", "u2", "greatest", "u3", "u4", "p4")]),
        (event, ObserverSite(40, -105, 0), "Mars", [event.jd_ingress, event.jd_mid, event.jd_egress]),
    ]:
        request = replace(REQUEST, site=site, body=body, start_jd_ut1=times[0] - 0.01,
                          end_jd_ut1=times[-1] + 0.01)
        report = local_contact_report(request, product, reader=planetary_reader)
        assert report.original is product
        assert [p.jd_ut1 for _, p in report.observations] == times
        assert all(p.clearance_deg == p.geometric_altitude_deg - 2 for _, p in report.observations)
        if product is not event:
            with pytest.raises(ValueError, match="heights"):
                local_contact_report(replace(request, site=replace(site, instrument_offset_m=2)), product,
                                     reader=planetary_reader)


def test_heliacal_phasis_and_yallop_ownership(planetary_reader):
    from moira.heliacal import _lunar_crescent_details_for_evening, phasis_events_near
    from moira.local_observation import local_observing_window
    from moira.spk_reader import use_reader_override

    with use_reader_override(planetary_reader):
        details = _lunar_crescent_details_for_evening(START, 40, 0)
        phasis = phasis_events_near("Saturn", 2460170.0, 35, 35)
    saved = details.q, details.best_time_jd_ut, details.visibility_class
    req = replace(REQUEST, body="Moon", horizon=LocalHorizon("constant", 45))
    window = local_observing_window(req, details, reader=planetary_reader)
    assert window.original is details and not window.search.clear_intervals
    assert (details.q, details.best_time_jd_ut, details.visibility_class) == saved
    assert window.at_source_epochs[0].jd_ut1 == saved[1]
    assert window.search.request.start_jd_ut1 == details.sunset_jd_ut
    assert window.search.request.end_jd_ut1 == details.moonset_jd_ut
    event = next(item.event for item in phasis.results if item.event)
    req = replace(REQUEST, site=ObserverSite(35, 35, 0), body="Saturn",
                  start_jd_ut1=event.jd_ut - 0.05, end_jd_ut1=event.jd_ut + 0.05)
    a, b = [local_observing_window(req, source, reader=planetary_reader) for source in (event, phasis)]
    assert a.search == b.search and b.original is phasis
    assert a.at_source_epochs[0].jd_ut1 == event.jd_ut
    assert a.at_source_epochs[0] in b.at_source_epochs


def test_observed_parans_and_solar_day(planetary_reader, moira_engine):
    from datetime import date
    from moira.local_observation import observed_parans, observed_solar_day

    pairs = observed_parans((REQUEST, replace(REQUEST, body="Venus")), orb_minutes=1440, reader=planetary_reader)
    assert pairs.status == "resolved" and len(pairs.matches) == 16
    assert {p.crossing1.source_method for p in pairs.matches} == {"find_local_crossings", "get_transit"}
    assert {p.jd1 for p in pairs.matches if p.circle1 == "Rising"} == {
        c.point.jd_ut1 for c in pairs.searches[0].contacts if c.kind == "entry"}
    calendar = moira_engine.daily_panchanga(date(2026, 3, 20), 40, 0, timezone="UTC")
    conventional_rise = calendar.sunrise.jd_ut1
    req = replace(REQUEST, end_jd_ut1=START + 2)
    observed = observed_solar_day(req, conventional=calendar, reader=planetary_reader)
    assert observed.conventional is calendar and observed.conventional.sunrise.jd_ut1 == conventional_rise
    assert observed.status == "resolved" and len(observed.hours.hours) == 24
    assert observed.hours.sunrise_jd > conventional_rise
    assert observed.hours.hours[12].jd_start == observed.hours.sunset_jd
    assert observed.hours.hours[-1].jd_end == observed.search.contacts[2].point.jd_ut1
    polar = observed_solar_day(replace(req, site=ObserverSite(90, 0, 0)), reader=planetary_reader)
    assert polar.status == "missing_entry" and polar.hours is None
    unresolved = observed_solar_day(replace(req, max_evaluations=1), reader=planetary_reader)
    assert unresolved.status == "unresolved" and unresolved.hours is None


def test_repeated_rise_refuses_a_day(monkeypatch, planetary_reader):
    import math
    import moira.local_crossings as lc
    from moira.local_observation import observed_solar_day

    monkeypatch.setattr(lc, "_direction", lambda r, t, k: (90, 5 * math.sin(4 * math.pi * (t - START)), 1.5e8))
    req = replace(REQUEST, end_jd_ut1=START + 2)
    result = observed_solar_day(req, reader=planetary_reader)
    assert result.status == "ambiguous" and result.hours is None

"""Independent Horizons minute brackets and analytic checks for the new search."""

from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path

import pytest

import moira.local_crossings as lc
from moira.julian import jd_from_datetime, utc_to_ut1
from moira.local_horizon import LocalHorizon
from moira.observer import ObserverSite

pytestmark = pytest.mark.integration
SOURCES = json.loads((Path(__file__).parents[1] / "fixtures/observer_horizon/sources.json").read_text())
JPL = SOURCES["horizons"]
UT = datetime(2026, 3, 20, 6, tzinfo=timezone.utc)
JD = utc_to_ut1(jd_from_datetime(UT))
SITE = ObserverSite(40, 0, 0)
START = lc.LocalCrossingRequest("Sun", SITE, LocalHorizon(), JD, JD + 0.02)


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_independent_sun_contact_order(planetary_reader):
    times = []
    for index, boundary in [(4, LocalHorizon("sea", eye_above_water_m=100, sphere_radius_m=6371000)),
                            (2, LocalHorizon()), (3, LocalHorizon("constant", 2))]:
        case = JPL["solar_track"]["cases"][index]
        req = replace(START, horizon=boundary)
        result = lc.find_local_crossings(req, reader=planetary_reader)
        (contact,) = result.contacts
        assert contact.kind == "entry"
        assert abs(contact.point.clearance_deg) < 2e-7
        assert contact.point == lc.local_clearance_at(req, contact.point.jd_ut1, reader=planetary_reader)
        assert contact.point.boundary_deg == pytest.approx(case["target_deg"], abs=1e-10)
        epoch = UT + timedelta(seconds=case["interpolated_s_after_0600_utc"])
        assert abs(contact.point.jd_ut1 - utc_to_ut1(jd_from_datetime(epoch))) * 86400 < JPL["crossing_tolerance_s"]
        assert result.provenance.kernel
        times.append(contact.point.jd_ut1)
    assert times[0] < times[1] < times[2]


@pytest.mark.requires_ephemeris(content_identity="DE441")
@pytest.mark.parametrize("body,product", [("Moon", "astrometric"), ("Venus", "astrometric"),
                                         ("Sirius", "astrometric"), ("Sirius", "apparent")])
def test_airless_products(body, product, planetary_reader):
    req = replace(START, body=body, star_product=product, end_jd_ut1=JD + 1)
    result = lc.find_local_crossings(req, reader=planetary_reader)
    assert {c.kind for c in result.contacts} == {"entry", "exit"}
    for contact in result.contacts:
        p = contact.point
        assert abs(p.clearance_deg) < 2e-7
        assert (p.distance_km is None) == (body == "Sirius")
        assert 0 <= p.azimuth_deg < 360


def test_analytic_track_and_height_independence(monkeypatch):
    def direction(request, t, reader):
        return 90, math.degrees(math.asin(0.75 * math.cos(math.tau * (t - 0.5)))), None

    monkeypatch.setattr(lc, "_direction", direction)
    req = replace(START, body="Sirius", start_jd_ut1=0, end_jd_ut1=1,
                  site=ObserverSite(40, 0, 3000), horizon=LocalHorizon("constant", 2))
    a, b = lc.find_local_crossings(req).contacts
    offset = math.acos(math.sin(math.radians(2)) / 0.75) / math.tau
    assert (a.point.jd_ut1, b.point.jd_ut1) == pytest.approx((0.5 - offset, 0.5 + offset), abs=1e-8, rel=0)
    assert LocalHorizon("sea", eye_above_water_m=0, sphere_radius_m=6371000).altitude_at(42) == 0


def test_conflicting_boundaries_and_products_rejected():
    for kw in (dict(altitude_deg=0), dict(kind="constant"), dict(kind="sea", eye_above_water_m=-1,
               sphere_radius_m=6371000), dict(kind="constant", altitude_deg=2, eye_above_water_m=100),
               dict(vertical="astronomical")):
        with pytest.raises(ValueError):
            LocalHorizon(**kw)
    for kw in (dict(star_product="apparent"), dict(end_jd_ut1=JD), dict(max_evaluations=False)):
        with pytest.raises(ValueError):
            replace(START, **kw)


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_arctic_solstices(planetary_reader):
    for month, state in [(6, "clear"), (12, "obstructed")]:
        jd = utc_to_ut1(jd_from_datetime(UT.replace(month=month, day=21)))
        req = replace(START, site=ObserverSite(80, 0, 0), start_jd_ut1=jd, end_jd_ut1=jd + 1)
        result = lc.find_local_crossings(req, reader=planetary_reader)
        assert result.initial_state == result.final_state == state
        assert not result.unresolved and not result.contacts
        assert len(result.clear_intervals) == int(state == "clear")

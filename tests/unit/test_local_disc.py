"""Compare spherical closest approach with a separate sampled small-circle limb."""

from dataclasses import replace
import math

import pytest

import moira.local_crossings as lc
from moira import _local_disc
from moira._local_disc import limiting_ray
from moira.local_horizon import GeometricHorizonSample, LocalHorizon, RegisteredSkyline
from moira.observer import ObserverSite

SITE = ObserverSite(40, 0, 0)
START = lc.LocalCrossingRequest("Sun", SITE, LocalHorizon(), 2461119.75, 2461119.77)


def skyline(extra):
    rows = [(az, 2) for az in range(0, 360, 10) if az != 90]
    samples = tuple(GeometricHorizonSample(*s) for s in rows + extra)
    return LocalHorizon("profile", skyline=RegisteredSkyline(
        SITE, 0.001, 0.01, "limb", "synthetic", "b" * 64, samples))


def perimeter_extrema(horizon, alt, radius):
    # Direct spherical navigation around the *disc*, independent of the
    # piecewise chord algorithm that searches around the *boundary*.
    h, r = map(math.radians, (alt, radius))
    margins = []
    for i in range(14400):
        theta = math.tau * i / 14400
        y = math.asin(math.sin(h) * math.cos(r) + math.cos(h) * math.sin(r) * math.cos(theta))
        dx = math.atan2(math.sin(theta) * math.sin(r) * math.cos(h),
                        math.cos(r) - math.sin(h) * math.sin(y))
        margins.append(math.degrees(y) - horizon.altitude_at(90 + math.degrees(dx)))
    return min(margins), max(margins)


@pytest.mark.parametrize("any_disc", [True, False])
@pytest.mark.parametrize("rows", [
    [(89, 1), (90, 2), (91, 3)],
    [(89, 2), (90, 2), (90.1, 1.7), (90.2, 2)],
])
def test_off_axis_touch_against_disc_sampling(rows, any_disc):
    horizon = skyline(rows)
    lo, hi = 0, 4
    for _ in range(32):
        alt = (lo + hi) / 2
        ray = limiting_ray(horizon, 90, alt, 0.25, any_disc)
        if ray.signed_distance_deg + (0.25 if any_disc else -0.25) > 0:
            hi = alt
        else:
            lo = alt
    assert abs(perimeter_extrema(horizon, alt, 0.25)[int(any_disc)]) < 0.0002
    if any_disc or len(rows) == 3:
        assert abs(ray.limb_azimuth_deg - 90) > 0.05
    assert abs(ray.limb_altitude_deg - ray.boundary_altitude_deg) < 1e-6
    assert abs(ray.limb_azimuth_deg - ray.boundary_azimuth_deg) < 1e-6


def test_limits_and_non_circular_rejection(monkeypatch):
    with pytest.raises(ValueError, match="Sun and Moon"):
        replace(START, body="Venus", criterion="full_disc")
    monkeypatch.setattr(_local_disc, "_MAX_SPLITS", 0)
    assert limiting_ray(skyline([(90, 1)]), 90, 1, 0.25, True) is None


@pytest.mark.requires_ephemeris(content_identity="DE441")
@pytest.mark.parametrize("body", ["Sun", "Moon"])
def test_flat_disc_order_and_distance(body, planetary_reader):
    import moira.constants as c

    times = []
    for criterion, factor in [("any_disc", 1), ("center", 0), ("full_disc", -1)]:
        req = replace(START, body=body, criterion=criterion, end_jd_ut1=START.start_jd_ut1 + 1)
        result = lc.find_local_crossings(req, reader=planetary_reader)
        assert not result.unresolved
        p = next(c.point for c in result.contacts if c.kind == "entry")
        radius = math.degrees(math.asin((c.SUN_RADIUS_KM if body == "Sun" else c.MOON_RADIUS_KM) / p.distance_km))
        assert abs(p.geometric_altitude_deg + factor * radius) < 2e-7
        if factor:
            assert abs(p.limiting_ray.limb_altitude_deg) < 2e-7
        times.append(p.jd_ut1)
    assert times[0] < times[1] < times[2]

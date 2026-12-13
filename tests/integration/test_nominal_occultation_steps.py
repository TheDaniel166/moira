"""Cross-check the nominal UT1 contact search with the pinned observer cases."""

import json
import math
from pathlib import Path

import pytest

from moira.occultations import lunar_occultation, lunar_star_occultation
from moira.planets import sky_position_at
from moira.spk_reader import use_reader_override
from moira.stars import star_at


pytestmark = [pytest.mark.integration, pytest.mark.requires_ephemeris(content_identity="DE441")]
DATA = Path(__file__).parents[1] / "fixtures" / "observer_horizon" / "baseline.json"
MARS = json.loads(DATA.read_text(encoding="utf-8"))["mars_occultation"]
START = MARS["jd_start_ut1"]
SECOND = 1 / 86400


@pytest.fixture(autouse=True)
def active_kernel(planetary_reader):
    with use_reader_override(planetary_reader):
        yield


def mars_margin(jd, height):
    # Reconstruct the separation independently from apparent equatorial vectors.
    def direction(body):
        p = sky_position_at(body, jd, MARS["latitude_deg"], MARS["longitude_deg"], height)
        ra, dec = math.radians(p.right_ascension), math.radians(p.declination)
        return math.cos(dec) * math.cos(ra), math.cos(dec) * math.sin(ra), math.sin(dec)

    a, b, c = direction("Moon")
    x, y, z = direction("Mars")
    cross = math.hypot(b * z - c * y, c * x - a * z, a * y - b * x)
    return math.degrees(math.atan2(cross, a * x + b * y + c * z)) - 0.2605


@pytest.mark.parametrize("height", [0, 2000])
@pytest.mark.parametrize("step,shift_s,hours", [
    (0.25, 0, 12), (0.025, 0, 12), (0.02, 0, 12), (0.01, 0, 12),
    (0.02, 60, 12), (0.25, 0, 5), (0.25, 0, 6),
])
def test_mars_contacts_match_frozen_pair_and_cross_the_limb(height, step, shift_s, hours):
    event, = lunar_occultation(
        "Mars", START + shift_s * SECOND, START + hours / 24, step_days=step,
        observer_lat=MARS["latitude_deg"], observer_lon=MARS["longitude_deg"],
        observer_elev_m=height,
    )
    assert (event.jd_ingress, event.jd_egress) == pytest.approx(
        MARS["contacts_ut1"][str(height)], rel=0, abs=0.001 * SECOND,
    )
    assert event.is_total and event.jd_ingress < event.jd_mid < event.jd_egress
    for jd, sign in ((event.jd_ingress, -1), (event.jd_egress, 1)):
        assert sign * mars_margin(jd - SECOND, height) < 0
        assert sign * mars_margin(jd + SECOND, height) > 0


def test_regulus_fine_scan_recovers_both_contacts():
    # Independent DE441 apparent directions, 180 s grid, vector angle and
    # Brent roots of separation minus 0.2605 degrees in seconds from the start.
    epoch = 2417306.2688793056
    star = star_at("Regulus", epoch)
    event, = lunar_star_occultation(
        star.longitude, star.latitude, "Regulus", epoch - 0.2, epoch + 0.2,
        step_days=0.01, observer_lat=52, observer_lon=11, observer_elev_m=132,
    )
    assert event.target == "Regulus" and event.is_total
    assert (event.jd_ingress, event.jd_egress) == pytest.approx(
        (2417306.252540019, 2417306.2854082854), rel=0, abs=0.001 * SECOND,
    )

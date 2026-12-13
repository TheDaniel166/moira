"""Stage 0. Keep the pre-observer event definitions distinguishable without a BSP."""

from dataclasses import asdict
from datetime import datetime, timezone
import math
from types import SimpleNamespace

import pytest

from moira import rise_set
from moira._sky_refraction import reduce_sky_refraction
from moira.avasthas import SayanadiName
from moira.coordinates import atmospheric_refraction_extended
from moira.corrections import _observer_position_icrf
from moira.daily_panchanga import DailyPanchangaPolicy, PanchangaSunriseDefinition
from moira.pancha_pakshi import PanchaPakshiLocalSolarContextPolicy
from moira.paran_contacts import fixed_direction_paran_contacts
from moira.rise_set import RiseSetPolicy
from sayanadi_support import install_analytic_birth


def test_omitting_a_policy_is_a_distinct_public_convention():
    assert asdict(RiseSetPolicy()) == {
        "disc_reference": "limb", "fixed_disc_size": False, "hindu_rising": False,
        "refraction": True, "horizon_altitude": None, "star_product": "astrometric",
    }
    for body, omitted, explicit in (
        ("Sun", -0.8333, -0.8334), ("Moon", -0.8333, -0.8392),
        ("Venus", -0.5667, -0.5667), ("Sirius", -0.5667, -0.5667),
    ):
        assert rise_set._effective_horizon_altitude(body, None, None) == omitted
        for flag in (False, True):
            policy = RiseSetPolicy(fixed_disc_size=flag)
            assert policy.horizon_altitude_for(body) == pytest.approx(explicit, abs=1e-14)


@pytest.mark.parametrize("options,sun,moon", [
    ({"disc_reference": "center"}, -0.5667, -0.5667),
    ({"disc_reference": "bottom"}, -0.3000, -0.2942),
    ({"refraction": False}, -0.2667, -0.2725),
    ({"disc_reference": "center", "refraction": False}, 0.0, 0.0),
    ({"disc_reference": "center", "hindu_rising": True}, -0.8334, -0.5667),
])
def test_disc_and_refraction_rules(options, sun, moon):
    policy = RiseSetPolicy(**options)
    for body, expected in (("Sun", sun), ("Moon", moon)):
        assert policy.horizon_altitude_for(body) == pytest.approx(expected, abs=1e-14)


def test_absolute_thresholds_and_rejections():
    policy = RiseSetPolicy(horizon_altitude=1.5, hindu_rising=True)
    assert rise_set._effective_horizon_altitude("Sun", None, policy) == 1.5
    assert rise_set._effective_horizon_altitude("Sun", 0.0, policy) == 0.0
    with pytest.raises(ValueError, match="disc_reference"):
        RiseSetPolicy(disc_reference="rim")
    with pytest.raises(ValueError, match="star_product"):
        RiseSetPolicy(star_product="unknown")
    with pytest.raises(ValueError, match="steps must be positive"):
        rise_set.horizon_crossing_availability("Moon", 2451545.0, 0, 0, steps=0)


def test_independent_technique_defaults():
    definition = PanchangaSunriseDefinition
    assert DailyPanchangaPolicy().sunrise_definition is definition.RASHTRIYA_UPPER_LIMB
    assert definition.RASHTRIYA_UPPER_LIMB.altitude_degrees == -(31 + 16) / 60
    assert definition.USNO_UPPER_LIMB.altitude_degrees == -(34 + 16) / 60
    assert definition.GEOMETRIC_CENTER.altitude_degrees == 0
    policy = PanchaPakshiLocalSolarContextPolicy()
    assert (policy.solar_event_altitude_deg, policy.observer_elevation_m) == (-0.833, 0)
    assert policy.solar_altitude_refraction_mode == (
        "unrefracted_signal_standard_refraction_and_semidiameter_in_threshold"
    )
    result = fixed_direction_paran_contacts(
        {"Sun": (0, 5), "Moon": (90, 10)}, jd_ut1=2451545.0, gast_deg=30,
    )
    assert result.horizon_altitude_deg == 0.0


def test_sayanadi_refuses_a_second_sunrise_before_refinement(monkeypatch):
    dated, reader, _ = install_analytic_birth(monkeypatch)
    day = SimpleNamespace(sunrises=(object(), object()))
    monkeypatch.setattr(dated, "_solar_date", lambda *args: day)
    result = dated.avasthas_for_datetime(
        datetime(2000, 1, 2, 12, tzinfo=timezone.utc), 0, 0,
        name=SayanadiName(value=4), reader=reader,
    )
    assert result.status == "unavailable" and result.chart is None
    assert result.unavailable_reasons == ("multiple_sunrises_in_local_civil_date",)


@pytest.mark.parametrize("latitude,longitude,height", [
    (0, 0, 0), (90, 0, 0), (-90, 0, 2000), (40, -105, 2000),
    (-33.9, 151.2, 250), (31.5, 35.5, -400),
])
def test_undated_position_against_sofa_geodetic_conversion(latitude, longitude, height):
    erfa = pytest.importorskip("erfa")
    # Setting LST equal to longitude puts the meridian on the terrestrial axes.
    station_km = _observer_position_icrf(latitude, longitude, longitude, height)
    reference_m = erfa.gd2gc(erfa.WGS84, math.radians(longitude), math.radians(latitude), height)
    assert station_km == pytest.approx(reference_m / 1000, rel=0, abs=1e-11)


def test_existing_scan_against_analytic_constant_declination(monkeypatch):
    # An airless equatorial target of declination zero culminates at noon.
    start = 2451544.5
    cos_phi = math.cos(math.radians(40))

    def altitude(jd, *args, **kwargs):
        return math.degrees(math.asin(cos_phi * math.cos(math.tau * (jd - start - 0.5))))

    monkeypatch.setattr(rise_set, "_altitude", altitude)
    # Right-triangle tangent length, independent of the acos form in the dossier.
    radius, eye = 6371000.0, 100.0
    dip = math.degrees(math.atan2(math.sqrt(eye * (2 * radius + eye)), radius))
    assert dip == pytest.approx(0.321019184692, abs=1e-11)
    assert atmospheric_refraction_extended(0, observer_height_m=eye)[1] == pytest.approx(0.293)
    for threshold in (-dip, 0.0, 2.0):
        span = math.acos(math.sin(math.radians(threshold)) / cos_phi) / math.tau
        actual = rise_set._scan_horizon_events("Sun", start, 40, 0, threshold, 1013.25, 10)
        expected = {"Rise": start + 0.5 - span, "Set": start + 0.5 + span}
        assert actual == pytest.approx(expected, rel=0, abs=0.1 / 86400)


def test_published_bend_and_airless_fallback_are_distinct():
    # HMNAO 63 Table 1, final row, observed zenith distance 80 degrees.
    weather = dict(requested=True, pressure_mbar=1005, temperature_c=7,
                   relative_humidity=0.8, observer_height_m=0, latitude_deg=50)
    ray = reduce_sky_refraction(10 - 319.18 / 3600, **weather)
    assert ray.status == "applied"
    assert ray.altitude_deg == pytest.approx(10, rel=0, abs=0.02 / 3600)
    floor = ray.minimum_geometric_altitude_deg
    assert floor is not None and floor < 0
    assert reduce_sky_refraction(floor, **weather).status == "applied"
    outside = reduce_sky_refraction(math.nextafter(floor, -math.inf), **weather)
    assert outside.status == "below_model_horizon"
    assert outside.altitude_deg == outside.geometric_altitude_deg
    assert outside.correction_deg == 0

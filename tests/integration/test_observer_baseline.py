"""Offline observer baselines. See docs/observer-horizon-sources.md for scope and units."""

from dataclasses import asdict
from datetime import date, datetime, timedelta
import json
from pathlib import Path

import pytest

from moira._sky_refraction import reduce_sky_refraction
from moira.coordinates import atmospheric_refraction_extended
from moira.daily_panchanga import DailyPanchangaPolicy, PanchangaSunriseDefinition
from moira.heliacal import (
    VisibilityExtinctionModel, _lunar_crescent_details_for_evening, atmospheric_extinction,
)
from moira.julian import (
    DeltaTPolicy, jd_from_datetime, utc_to_tt_with_truth, utc_to_ut1, utc_to_ut1_with_truth,
)
from moira.occultations import lunar_occultation
from moira.parans import _compute_crossing_times
from moira.planets import sky_position_at
from moira.polar_motion import PolarMotionRegistry
from moira.rise_set import (
    RiseSetPolicy, find_phenomena, horizon_crossing_availability, twilight_times,
)
from moira.spk_reader import use_reader_override


pytestmark = [pytest.mark.integration, pytest.mark.requires_ephemeris(content_identity="DE441")]
DATA = Path(__file__).parents[1] / "fixtures" / "observer_horizon"
BASE = json.loads((DATA / "baseline.json").read_text(encoding="utf-8"))
SOURCES = json.loads((DATA / "sources.json").read_text(encoding="utf-8"))
JPL = SOURCES["horizons"]
SITE = BASE["site"]["latitude_deg"], BASE["site"]["longitude_deg"]
MIDNIGHT = datetime.fromisoformat(BASE["site"]["utc"])
START = BASE["clock"]["jd_ut1"]
DAY_TOL = BASE["event_tolerance_s"] / 86400
DEG_TOL = BASE["angle_tolerance_deg"]


@pytest.fixture(autouse=True)
def active_kernel(planetary_reader):
    with use_reader_override(planetary_reader):
        yield


def test_site_clock_and_earth_orientation():
    utc = jd_from_datetime(MIDNIGHT)
    assert asdict(utc_to_ut1_with_truth(utc)) == BASE["clock"]
    assert asdict(utc_to_tt_with_truth(utc)) == BASE["tt"]
    assert PolarMotionRegistry.polar_motion_at(START) == pytest.approx(
        BASE["polar_motion_arcsec"], rel=0, abs=1e-10,
    )


@pytest.mark.parametrize("key,body,options", [
    ("Sun", "Sun", {}), ("Moon", "Moon", {}), ("Venus", "Venus", {}),
    ("Sirius", "Sirius", {}),
    ("Sirius_explicit", "Sirius", {"policy": RiseSetPolicy(star_product="apparent")}),
    ("Sun_explicit", "Sun", {"policy": RiseSetPolicy()}),
    ("Moon_explicit", "Moon", {"policy": RiseSetPolicy()}),
    ("Sun", "Sun", {"pressure_mbar": 800, "temperature_c": 1}),
    ("civil", "Sun", {"altitude": -6.0, "policy": RiseSetPolicy(horizon_altitude=2.0)}),
])
def test_events_in_24_hours(key, body, options):
    events = find_phenomena(body, START, *SITE, **options)
    assert events == pytest.approx(BASE["events_ut1"][key], rel=0, abs=DAY_TOL)
    assert all(START <= t < START + 1 for t in events.values())


def test_polar_absence_and_availability():
    p = BASE["polar"]
    args = "Sun", p["jd_ut1"], p["latitude_deg"], p["longitude_deg"]
    assert find_phenomena(*args) == pytest.approx(p["events_ut1"], rel=0, abs=DAY_TOL)
    result = asdict(horizon_crossing_availability(*args, altitude=-0.8333))
    for field in ("minimum_altitude", "maximum_altitude"):
        assert result[field] == pytest.approx(p["availability"][field], rel=0, abs=DEG_TOL)
    for field in ("state", "target_altitude", "sample_count", "method"):
        assert result[field] == p["availability"][field]


def test_utc_facade_twilight_and_planetary_hours(moira_engine):
    noon = MIDNIGHT + timedelta(hours=12)
    for times in (twilight_times(START, *SITE), moira_engine.twilight(noon, *SITE)):
        assert asdict(times) == pytest.approx(BASE["twilight_ut1"], rel=0, abs=DAY_TOL)
    expected = BASE["hours"]
    day = moira_engine.planetary_hours(noon, *SITE)
    assert len(day.hours) == 24 and day.hours[0].ruler == expected["first_ruler"]
    assert (day.sunrise_jd, day.sunset_jd, day.hours[-1].jd_end) == pytest.approx(
        [expected[k] for k in ("sunrise", "sunset", "next_sunrise")], rel=0, abs=DAY_TOL,
    )


@pytest.mark.parametrize("definition", list(PanchangaSunriseDefinition))
def test_panchanga_ownership_and_policy(moira_engine, definition):
    day = moira_engine.daily_panchanga(
        date(2026, 9, 22), 23 + 11 / 60, 82.5, timezone="UTC+05:30",
        policy=DailyPanchangaPolicy(sunrise_definition=definition),
    )
    assert day.status == "available"
    assert day.provenance.sunrise_altitude_degrees == definition.altitude_degrees
    assert day.provenance.horizon_model == "level_horizon_zero_elevation_no_terrain"
    assert day.provenance.day_boundary == "[sunrise, next_sunrise)"
    assert (day.sunrise.jd_ut1, day.solar_date.sunsets[0].jd_ut1, day.next_sunrise.jd_ut1) == (
        pytest.approx(BASE["panchanga"][definition.value], rel=0, abs=DAY_TOL)
    )


@pytest.mark.parametrize("body", ["Sun", "Moon"])
def test_paran_threshold_is_independent_of_disc_defaults(body):
    crossings = _compute_crossing_times(body, START, *SITE)
    assert {c.circle: c.jd for c in crossings} == pytest.approx(
        BASE["parans_ut1"][body], rel=0, abs=DAY_TOL,
    )
    assert [c.altitude_policy for c in crossings if c.circle in ("Rising", "Setting")] == [
        -0.5667, -0.5667,
    ]


def test_crescent_window_preserves_yallop_inputs():
    c = _lunar_crescent_details_for_evening(START, *SITE)
    assert c is not None
    assert c.best_time_jd_ut == pytest.approx(
        (5 * c.sunset_jd_ut + 4 * c.moonset_jd_ut) / 9, rel=0, abs=DAY_TOL,
    )
    assert c.arcv_deg == pytest.approx(c.moon_altitude_deg - c.sun_altitude_deg, rel=0, abs=DEG_TOL)
    expected = BASE["crescent"]
    assert c.visibility_class.value == expected["visibility_class"]
    assert c.observation_window == expected["observation_window"]
    for key, value in asdict(c).items():
        if key in ("visibility_class", "observation_window"):
            continue
        tol = DAY_TOL if key.endswith("_jd_ut") else DEG_TOL
        assert value == pytest.approx(expected[key], rel=0, abs=tol), key


def test_geocentric_surface_and_elevated_charts(moira_engine):
    when = MIDNIGHT.replace(hour=6, minute=31, second=30)
    for label, options in (
        ("geocentric", {}),
        ("surface", {"observer_lat": SITE[0], "observer_lon": SITE[1]}),
        ("elevated", {"observer_lat": SITE[0], "observer_lon": SITE[1], "observer_elev_m": 2000}),
    ):
        chart = moira_engine.chart(when, bodies=["Sun", "Moon"], include_nodes=False, **options)
        assert {k: v.longitude for k, v in chart.planets.items()} == pytest.approx(
            BASE["chart_longitude_deg"][label], rel=0, abs=DEG_TOL,
        )
    for height, expected in BASE["sky_altitude_deg"].items():
        pos = moira_engine.sky_position(MIDNIGHT.replace(hour=8), "Moon", *SITE, elevation_m=int(height))
        assert pos.altitude == pytest.approx(expected, rel=0, abs=DEG_TOL)


@pytest.mark.parametrize("height", [0, 2000])
def test_height_dependent_optics(height):
    expected = BASE["atmosphere_and_eclipses"][str(height)]
    bend = reduce_sky_refraction(
        2, requested=True, pressure_mbar=1013.25, temperature_c=10,
        relative_humidity=0, observer_height_m=height, latitude_deg=40,
    )
    assert bend.status == "applied"
    assert bend.correction_deg == pytest.approx(expected["optical_correction_deg"], abs=DEG_TOL)
    _, dip = atmospheric_refraction_extended(0, observer_height_m=height)
    assert dip == pytest.approx(expected["legacy_dip_deg"], abs=DEG_TOL)
    extinction = atmospheric_extinction(
        10, model=VisibilityExtinctionModel.SCHAEFER_1993_COMPONENTS,
        observer_altitude_m=height, observer_latitude_deg=40,
        relative_humidity=0.5, sun_right_ascension_deg=0,
    )
    assert extinction.extinction_magnitude == pytest.approx(expected["extinction_mag"], abs=1e-10)


@pytest.mark.parametrize("height", [0, 2000])
def test_eclipse_contacts_and_local_rays(eclipse_calculator, height):
    expected = BASE["atmosphere_and_eclipses"][str(height)]
    solar = eclipse_calculator.solar_local_circumstances(
        2451400, 50, 0, kind="total", elevation_m=height,
    )
    lunar = eclipse_calculator.lunar_local_circumstances(
        2451560, 51.5, -0.1, kind="total", mode="native", elevation_m=height,
    )
    assert (solar.event.jd_ut, lunar.greatest.jd_ut, lunar.u1.jd_ut) == pytest.approx(
        [expected[k] for k in ("solar_max_jd_ut", "lunar_max_jd_ut", "lunar_u1_jd_ut")],
        rel=0, abs=DAY_TOL,
    )
    assert (solar.moon.altitude, solar.topocentric_separation_deg, lunar.u1.altitude) == pytest.approx(
        [expected["solar_moon_altitude_deg"], expected["solar_topocentric_separation_deg"],
         expected["lunar_u1_altitude_deg"]], rel=0, abs=DEG_TOL,
    )


@pytest.mark.parametrize("body", ["Sun", "Moon"])
def test_airless_jpl_directions_and_height_response(body):
    """Check absolute angles and the much smaller 2 km difference independently."""
    pairs = JPL["fixed_times"]
    assert SITE == (JPL["latitude_deg"], JPL["longitude_deg"])
    assert MIDNIGHT.date().isoformat() == JPL["utc_date"]
    refs = {c["height_km"]: c["azimuth_altitude_deg"] for c in pairs["cases"] if c["body"] == body}
    assert set(refs) == {0, 2}
    for i, time in enumerate(pairs["utc_times"]):
        dt = datetime.fromisoformat(f"{JPL['utc_date']}T{time}+00:00")
        jd = utc_to_ut1(jd_from_datetime(dt))
        errors = {}
        for km, directions in refs.items():
            height = 1000 * km
            pos = sky_position_at(body, jd, *SITE, observer_elev_m=height, refraction=False)
            angles = pos.azimuth, pos.altitude
            expected = BASE["airless_deg"][f"{body}_{height}m"][i]
            assert angles == pytest.approx(expected, rel=0, abs=DEG_TOL)
            errors[km] = [(a - b) * 3600 for a, b in zip(angles, directions[i], strict=True)]
            assert max(map(abs, errors[km])) <= JPL["direction_tolerance_arcsec"]
        for elevated, ground in zip(errors[2], errors[0], strict=True):
            assert abs(elevated - ground) <= JPL["height_difference_tolerance_arcsec"]


@pytest.mark.parametrize("height", [0, 2000])
def test_default_occultation_contacts(height):
    # The default 0.25 d step encloses both contacts for this window.
    # See the separate 0.02 d bracketing discrepancy in the source dossier.
    case = BASE["mars_occultation"]
    start = case["jd_start_ut1"]
    event, = lunar_occultation(
        "Mars", start, start + case["duration_days"],
        observer_lat=case["latitude_deg"], observer_lon=case["longitude_deg"],
        observer_elev_m=height,
    )
    assert event.is_total and event.jd_ingress < event.jd_mid < event.jd_egress
    assert (event.jd_ingress, event.jd_egress) == pytest.approx(
        case["contacts_ut1"][str(height)], rel=0, abs=DAY_TOL,
    )


def test_airless_solar_crossings_against_independent_minute_brackets():
    cases = JPL["solar_track"]["cases"]
    keys = ("Sun", "ridge", "horizontal", "ridge_center", "dip", "optical_center")
    for key, row in zip(keys, cases, strict=True):
        lo, hi = row["bracket_deg"]
        target = row["target_deg"]
        assert lo < target < hi
        elapsed = 60 * (row["bracket_start_minute"] + (target - lo) / (hi - lo))
        assert elapsed == pytest.approx(row["interpolated_s_after_0600_utc"], rel=0, abs=0.000001)
        epoch = MIDNIGHT.replace(hour=6) + timedelta(seconds=elapsed)
        reference = utc_to_ut1(jd_from_datetime(epoch))
        events = find_phenomena("Sun", START, *SITE, altitude=target)
        assert events == pytest.approx(BASE["events_ut1"][key], rel=0, abs=DAY_TOL)
        assert abs(events["Rise"] - reference) * 86400 <= JPL["crossing_tolerance_s"]


def test_above_horizon_optical_control():
    # The independent angular integral maps an observed center altitude to a
    # geometric target. Recover the observed center through the production ray.
    optical = SOURCES["optical_control"]
    target = optical["apparent_altitude_deg"] - optical["bend_deg"]
    events = find_phenomena("Sun", START, *SITE, altitude=target)
    assert events == pytest.approx(BASE["events_ut1"]["optical_center"], rel=0, abs=DAY_TOL)
    assert events["Rise"] < BASE["events_ut1"]["ridge_center"]["Rise"]
    for event in ("Rise", "Set"):
        pos = sky_position_at(
            "Sun", events[event], *SITE, refraction=True, pressure_mbar=optical["pressure_mbar"],
            temperature_c=optical["temperature_c"], relative_humidity=optical["relative_humidity"],
        )
        assert abs(pos.altitude - optical["apparent_altitude_deg"]) * 3600 <= optical["tolerance_arcsec"]


@pytest.mark.parametrize("fixed", [True, False])
def test_nrel_elevated_solar_position(fixed):
    src = SOURCES["nrel_spa"]
    # A.5 starts from local standard time minus the zone offset as UT.
    jd = jd_from_datetime(datetime.fromisoformat(src["local_time"]))
    assert jd == pytest.approx(src["jd_ut"], rel=0, abs=0.5e-6)
    policy = DeltaTPolicy(model="fixed", fixed_delta_t=src["delta_t_s"]) if fixed else None
    s = sky_position_at(
        "Sun", jd, src["latitude_deg"], src["longitude_deg"],
        observer_elev_m=src["elevation_m"], pressure_mbar=src["pressure_mbar"],
        temperature_c=src["temperature_c"], relative_humidity=0.0, delta_t_policy=policy,
    )
    actual = {"zenith": 90 - s.altitude, "azimuth": s.azimuth}
    assert actual == pytest.approx(BASE["spa_fixed_dt_deg" if fixed else "spa_deg"], rel=0, abs=DEG_TOL)
    if fixed:
        for coordinate, angle in actual.items():
            assert abs(angle - src[coordinate + "_deg"]) * 3600 <= src["tolerance_arcsec"]

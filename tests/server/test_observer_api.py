"""HTTP and direct engine parity for opt-in station and observing products."""

from dataclasses import asdict, replace
from datetime import date
import json
import os
from pathlib import Path

from fastapi.encoders import jsonable_encoder
from fastapi.testclient import TestClient
import pytest

from moira import Atmosphere, GeodeticLocation, LocalCrossingRequest, LocalHorizon, ObserverSite
from moira.heliacal import _lunar_crescent_details_for_evening, phasis_events_near
from moira.occultations import lunar_occultation, lunar_star_occultation
from moira.stars import star_at
from moira.spk_reader import use_reader_override
from moira_server.app import create_app
from moira_server.config import ServerConfig

pytestmark = [pytest.mark.loopback, pytest.mark.requires_ephemeris(content_identity="DE441")]
START = 2461119.5000006654
SITE = ObserverSite(40, 0, 0)
SUN = LocalCrossingRequest("Sun", SITE, LocalHorizon("constant", 2), START, START + 1)
DAY = "planetary-hours/observed-solar-day"
WINDOW = "observer/observing-window"
REPORT = "observer/contact-report"


@pytest.fixture(scope="module")
def client(moira_engine):
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("moira_server.app.create_engine", lambda config: moira_engine)
        with TestClient(create_app(ServerConfig(docs_enabled=False))) as api:
            yield api


def post(client, path, payload, expected=200):
    response = client.post("/v1/" + path, json=jsonable_encoder(payload))
    assert response.status_code == expected, response.text[:500]
    return response.json()


def test_observer_route_catalog_and_discriminators(client):
    paths = {
        "observer/from-geodetic", "observer/apparent-skyline", "observer/station-direction",
        "observer/station-refraction", "rise-set/local-clearance", "rise-set/local",
        "local-space/observed", "parans/observed", DAY, WINDOW, REPORT,
    }
    catalog = client.get("/v1/meta/routes", params={"tag": "observer", "method": "post"})
    assert {r["path"] for r in catalog.json()["routes"]} == {"/v1/" + p for p in paths}
    schema = client.app.openapi()
    for path in paths:
        operation = schema["paths"]["/v1/" + path]["post"]
        assert operation["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
    for name in ("LocalContactReportRequest", "LocalObservingWindowRequest"):
        source = schema["components"]["schemas"][name]["properties"]["source"]
        assert source["discriminator"]["propertyName"] == "type"
    assert "503" in schema["paths"]["/v1/" + WINDOW]["post"]["responses"]


def test_station_conversion_direction_and_weather(client, moira_engine):
    location = GeodeticLocation(40, 0, "geodetic", "WGS 84", ellipsoidal_height_m=45,
                                coordinate_epoch=2025.5, source="survey")
    meta = dict(instrument_offset_m=2.1, geoid_undulation_m=32, geoid_source="survey")
    site = moira_engine.observer_from_geodetic(location, **meta)
    converted = post(client, "observer/from-geodetic", dict(location=location, **meta))
    assert converted == dict(site=asdict(site), eye_ellipsoidal_m=47.1, eye_orthometric_m=15.1)
    station = converted["site"]
    actual = post(client, "observer/station-direction", dict(body="Moon", site=station, jd_ut1=START))
    expected = moira_engine.station_direction_at("Moon", START, site)
    assert actual == {k: getattr(expected, k) for k in actual}
    assert actual["altitude"] != moira_engine.station_direction_at("Moon", START, SITE).altitude
    weather = Atmosphere(1005, 7, 0.8, "station", reference=True)
    for altitude in (2.0, -4.0):
        body = dict(site=station, altitude_deg=altitude, weather=weather)
        data = post(client, "observer/station-refraction", body)
        ray = moira_engine.station_refraction(altitude, site, weather)
        assert data == dict(asdict(ray), apparent_altitude_deg=ray.altitude_deg if altitude > 0 else None)
    post(client, "observer/from-geodetic", dict(location=replace(location, datum="NAD83")), 422)
    post(client, "observer/station-refraction", dict(body, site=SITE), 422)
    post(client, "observer/station-direction", dict(body="Sun", site=ObserverSite(40, 0), jd_ut1=START), 422)
    star = post(client, "observer/station-direction", dict(body="Sirius", site=site, jd_ut1=START), 422)
    assert "unsupported planet body" in star["message"]


def test_apparent_skyline_round_trip_and_contact_instant(client):
    site = replace(SITE, orthometric_height_m=0)
    survey = dict(
        site=site, profile_id="ridge", source_id="survey", source_receipt_sha256="a" * 64,
        resolution_deg=1, uncertainty_deg=0.1,
        samples=[dict(azimuth_deg=a, altitude_deg=2) for a in range(0, 360, 10)],
    )
    horizon = post(client, "observer/apparent-skyline", survey)
    assert horizon["angle_type"] == "apparent" and horizon["skyline"] == jsonable_encoder(survey)
    weather = dict(pressure_mbar=1005, temperature_c=7, relative_humidity=0.8, source="station",
                   observed_at="2026-03-20T06:00:00Z")
    request = dict(asdict(SUN), site=site, horizon=horizon, atmosphere=weather,
                   criterion="any_disc", start_jd_ut1=2461119.75, end_jd_ut1=2461119.78)
    search = post(client, "rise-set/local-crossings", request)
    point = search["contacts"][0]["point"]
    instant = dict(request, jd_ut1=point["jd_ut1"])
    assert post(client, "rise-set/local-clearance", instant) == point
    assert point["optical_status"] == "applied" and point["limiting_ray"]
    post(client, "rise-set/local-crossings", instant, 422)
    post(client, "rise-set/local-clearance", dict(instant, site=SITE), 422)
    post(client, "rise-set/local-clearance", dict(instant, atmosphere=None), 422)
    post(client, "observer/apparent-skyline", dict(survey, samples=survey["samples"][1:]), 422)


def test_airless_local_space_and_inclusive_instant(client, moira_engine):
    for epoch in (START, START + 0.25 + 12 / 1440, START + 1):
        instant = dict(asdict(SUN), jd_ut1=epoch)
        result = post(client, "local-space/observed", instant)
        point = post(client, "rise-set/local-clearance", instant)
        assert result["observation"] == point == asdict(moira_engine.local_clearance_at(SUN, epoch))
        assert result["position"]["altitude"] == point["geometric_altitude_deg"]
        if START < epoch < START + 1:
            assert result["position"]["is_above"] and point["clearance_deg"] < 0
    for bad in (START - 0.1, START + 1.1, False, str(START)):
        post(client, "rise-set/local-clearance", dict(instant, jd_ut1=bad), 422)
    post(client, "local-space/observed", dict(instant, altitude=10), 422)


@pytest.mark.parametrize("request_data,status", [
    (SUN, "unique"), (replace(SUN, end_jd_ut1=START + 2), "ambiguous"),
    (replace(SUN, max_evaluations=1), "unresolved"),
    (replace(SUN, end_jd_ut1=START + 0.5), "partial"),
    (replace(SUN, end_jd_ut1=START + 0.1), "no_crossing"),
])
def test_local_rise_set_preserves_every_contact(client, moira_engine, request_data, status):
    actual = post(client, "rise-set/local", request_data)
    assert actual["status"] == status
    assert actual == jsonable_encoder(moira_engine.local_rise_set(request_data))


def test_shared_station_parans_and_unresolved_search(client, moira_engine):
    venus = replace(SUN, body="Venus")
    data = post(client, "parans/observed", dict(requests=[SUN, venus], orb_minutes=1440))
    direct = moira_engine.observed_parans((SUN, venus), orb_minutes=1440)
    assert data["status"] == "resolved" and len(data["matches"]) == 16
    assert data["searches"] == jsonable_encoder(direct.searches)
    assert [(m["jd1"], m["jd2"], m["crossing1"]["source_method"]) for m in data["matches"]] == [
        (p.jd1, p.jd2, p.crossing1.source_method) for p in direct.matches
    ]
    pending = post(client, "parans/observed", dict(requests=[SUN, replace(venus, max_evaluations=1)]))
    assert pending["status"] == "unresolved" and pending["matches"] == []
    for other in (SUN, replace(venus, site=ObserverSite(40, 0, 1)), replace(venus, horizon=LocalHorizon())):
        post(client, "parans/observed", dict(requests=[SUN, other]), 422)
    post(client, "parans/observed", dict(requests=[SUN] * 17), 422)


def test_hours_preserve_conventional_panchanga(client, moira_engine):
    obs = replace(SUN, end_jd_ut1=START + 2)
    calendar = dict(local_date="2026-03-20", latitude=40, longitude=0, timezone="UTC")
    direct = moira_engine.daily_panchanga(date(2026, 3, 20), 40, 0, timezone="UTC")
    data = post(client, DAY, dict(observation=obs, conventional=calendar))
    assert data["status"] == "resolved"
    assert data["conventional"] == post(client, "panchanga/day", calendar)
    assert data["conventional"]["solar_date"]["sunrises"][0]["jd_ut1"] == direct.sunrise.jd_ut1
    assert data["hours"]["sunrise_jd"] > direct.sunrise.jd_ut1
    hours = data["hours"]["hours"]
    expected = moira_engine.observed_solar_day(obs, conventional=direct)
    assert len(hours) == 24
    assert [{k: h[k] for k in asdict(row)} for h, row in zip(hours, expected.hours.hours, strict=True)] == [
        asdict(h) for h in expected.hours.hours
    ]
    for req, status in [(replace(obs, site=ObserverSite(90, 0, 0)), "missing_entry"),
                        (replace(obs, max_evaluations=1), "unresolved")]:
        result = post(client, DAY, dict(observation=req))
        assert result["status"] == status and result["hours"] is None
    post(client, DAY, dict(observation=SUN), 422)
    post(client, DAY, dict(observation=obs, conventional=dict(calendar, longitude=1)), 422)

def test_eclipse_epochs_and_station_height(client, moira_engine, eclipse_calculator):
    solar = eclipse_calculator.solar_local_circumstances(2451400, 50, 0, kind="total", elevation_m=12)
    lunar = eclipse_calculator.lunar_local_circumstances(2451560, 51.5, -0.1, kind="total")
    for source, product, site, body, mid, labels in [
        (dict(type="solar_eclipse", jd_start=2451400, kind="total"), solar,
         ObserverSite(50, 0, 10, instrument_offset_m=2), "Sun", solar.event.jd_ut, ["greatest"]),
        (dict(type="lunar_eclipse", jd_start=2451560, kind="total"), lunar,
         ObserverSite(51.5, -0.1, 0), "Moon", lunar.greatest.jd_ut,
         ["p1", "u1", "u2", "greatest", "u3", "u4", "p4"]),
    ]:
        obs = replace(SUN, body=body, site=site, start_jd_ut1=mid - 0.5, end_jd_ut1=mid + 0.5)
        reported = post(client, REPORT, dict(observation=obs, source=source))
        assert reported["status"] == "reported"
        report, = reported["reports"]
        original = report["original"]
        assert original["elevation_m"] == site.eye_ellipsoidal_m
        expected = moira_engine.local_contact_report(obs, product)
        assert [row["label"] for row in report["observations"]] == labels
        assert report["observations"] == [dict(label=k, point=asdict(p)) for k, p in expected.observations]
        for row in report["observations"]:
            origin = original["event"] if body == "Sun" else original[row["label"]]
            assert origin["jd_ut"] == row["point"]["jd_ut1"]
    post(client, REPORT, dict(observation=replace(obs, body="Sun"), source=source), 422)
    post(client, REPORT, dict(observation=SUN, source=source), 422)
    post(client, REPORT, dict(observation=obs, source=dict(source, elevation_m=123)), 422)


def test_nominal_occultation_and_empty_window(client, planetary_reader):
    start = 2459921.49999976
    site = ObserverSite(40, -105, 0)
    obs = replace(SUN, body="Mars", site=site, start_jd_ut1=start, end_jd_ut1=start + 0.5)
    source = dict(type="lunar_occultation", target="Mars")
    record, = lunar_occultation("Mars", start, start + 0.5, reader=planetary_reader, **site.chart_arguments())
    for body in ("Moon", "Mars"):
        reports = post(client, REPORT, dict(source=source, observation=replace(obs, body=body)))
        report, = reports["reports"]
        assert [o["label"] for o in report["observations"]] == ["ingress", "mid", "egress"]
        assert [o["point"]["jd_ut1"] for o in report["observations"]] == [
            record.jd_ingress, record.jd_mid, record.jd_egress,
        ]
        assert report["original"]["jd_mid"] == record.jd_mid
    empty = replace(obs, start_jd_ut1=start + 1, end_jd_ut1=start + 1.5)
    data = post(client, REPORT, dict(source=source, observation=empty))
    assert data["status"] == "no_event" and data["reports"] == []
    post(client, REPORT, dict(source=source, observation=replace(empty, body="Sun")), 422)


def test_fixed_star_occultation_uses_observer_and_named_star(client, planetary_reader):
    # Regulus case from the offline local occultation reference in swe_t.exp.
    epoch = 2417306.2688793056
    site = ObserverSite(52, 11, 132)
    start, end = epoch - 0.2, epoch + 0.2
    obs = replace(SUN, body="Regulus", site=site, star_product="apparent",
                  start_jd_ut1=start, end_jd_ut1=end)
    star = star_at("Regulus", epoch)
    event, = lunar_star_occultation(star.longitude, star.latitude, "Regulus", start, end,
                                    reader=planetary_reader, **site.chart_arguments())
    source = dict(type="lunar_star_occultation", target="Regulus")
    data = post(client, REPORT, dict(observation=obs, source=source))
    assert data["source"] == source
    report, = data["reports"]
    assert report["original"]["jd_mid"] == event.jd_mid
    assert [p["point"]["jd_ut1"] for p in report["observations"]] == [
        event.jd_ingress, event.jd_mid, event.jd_egress,
    ]
    assert abs(event.jd_mid - epoch) * 86400 < 180


def test_crescent_retains_yallop_score_despite_obstruction(client, planetary_reader, moira_engine):
    with use_reader_override(planetary_reader):
        details = _lunar_crescent_details_for_evening(START, 40, 0)
    obs = replace(SUN, body="Moon", horizon=LocalHorizon("constant", 45))
    source = dict(type="crescent", jd_midnight=START)
    result = post(client, WINDOW, dict(observation=obs, source=source))
    original = result["original"]
    assert (result["requested_start_jd_ut1"], result["requested_end_jd_ut1"]) == (START, START + 1)
    assert original["q"] == details.q
    assert original["visibility_class"] == details.visibility_class.value
    assert original["best_time_jd_ut"] == details.best_time_jd_ut
    direct = moira_engine.local_observing_window(obs, details)
    assert result["search"] == jsonable_encoder(direct.search)
    assert result["at_source_epochs"] == jsonable_encoder(direct.at_source_epochs)
    assert result["at_source_epochs"][0]["clearance_deg"] < 0
    assert result["search"]["clear_intervals"] == []
    post(client, WINDOW, dict(observation=SUN, source=source), 422)
    post(client, WINDOW, dict(observation=replace(obs, end_jd_ut1=START + 0.1), source=source), 422)


def test_morning_crescent_and_absent_source(client):
    midnight = START - 4
    obs = replace(SUN, body="Moon", start_jd_ut1=midnight, end_jd_ut1=midnight + 1)
    source = dict(type="crescent", period="morning", jd_midnight=midnight)
    data = post(client, WINDOW, dict(observation=obs, source=source))
    original, effective = data["original"], data["search"]["request"]
    assert original["observation_window"] == "morning"
    assert effective["start_jd_ut1"] == original["moonset_jd_ut"]
    assert effective["end_jd_ut1"] == original["sunset_jd_ut"]
    assert data["at_source_epochs"][0]["jd_ut1"] == original["best_time_jd_ut"]
    polar = replace(obs, site=ObserverSite(90, 0, 0))
    absent = post(client, WINDOW, dict(observation=polar, source=source))
    assert absent["status"] == "no_event" and absent["original"] is None
    assert absent["search"] is None and absent["at_source_epochs"] == []


def test_phasis_and_visibility_events_retain_original_times(client, planetary_reader):
    with use_reader_override(planetary_reader):
        result = phasis_events_near("Saturn", 2460170.0, 35, 35)
    epoch = next(item.event.jd_ut for item in result.results if item.event)
    obs = replace(SUN, body="Saturn", site=ObserverSite(35, 35, 0),
                  start_jd_ut1=epoch - 0.05, end_jd_ut1=epoch + 0.05)
    phasis = post(client, WINDOW, dict(observation=obs, source=dict(type="phasis", jd_ut=2460170.0)))
    assert phasis["at_source_epochs"][0]["jd_ut1"] == epoch
    assert [e["event"]["jd_ut"] for e in phasis["original"]["events"] if e["event"]] == [
        item.event.jd_ut for item in result.results if item.event
    ]
    for kind, path, limit in [("planet_heliacal", "heliacal/planet", "search_days"),
                              ("visibility_event", "heliacal/visibility-event", "search_window_days")]:
        event = dict(kind="acronychal_rising", jd_start=epoch - 2)
        direct = post(client, path, dict(event, body="Saturn", lat=35, lon=35, **{limit: 5}))
        source = dict(event, type=kind, search_days=5)
        data = post(client, WINDOW, dict(observation=obs, source=source))
        assert data["status"] == "reported"
        assert data["original"] == direct
        assert data["at_source_epochs"][0]["jd_ut1"] == direct["jd_ut"]
        post(client, WINDOW, dict(observation=obs, source=dict(source, search_days=401)), 422)


def test_general_visibility_preserves_embedded_crescent_and_empty_search(client):
    event = dict(kind="evening_first", jd_start=2460397.5)
    criterion = "yallop_lunar_crescent"
    reference = post(client, "heliacal/visibility-event", dict(
        event, body="Moon", lat=0, lon=0, criterion=criterion, search_window_days=30,
    ))
    details = reference["lunar_crescent_details"]
    mid = details["best_time_jd_ut"]
    obs = replace(SUN, body="Moon", site=ObserverSite(0, 0, 0),
                  start_jd_ut1=mid - 0.5, end_jd_ut1=mid + 0.5)
    source = dict(event, type="visibility_event", policy=dict(criterion_family=criterion), search_days=30)
    data = post(client, WINDOW, dict(observation=obs, source=source))
    assert data["original"] == reference["lunar_event"]
    assert data["embedded_crescents"] == [details]
    assert data["at_source_epochs"][0]["jd_ut1"] == mid
    assert data["search"]["request"]["start_jd_ut1"] == details["sunset_jd_ut"]
    empty = post(client, WINDOW, dict(observation=obs, source=dict(source, search_days=1)))
    assert empty["status"] == "no_event" and empty["search"] is None


def test_physical_visibility_requires_server_owned_pack(client, tmp_path, moira_engine, monkeypatch):
    source = dict(type="physical_visibility", phase="morning_first_rising", jd_start=START,
                  search_days=2, policy=dict(background=dict(
                      kind="bortle", light_pollution_class=3, scotopic_to_photopic_ratio=1.5,
                      spectral_ratio_source_id="control", source_receipt_sha256="a" * 64,
                  )))
    obs = replace(SUN, body="Mars")
    post(client, WINDOW, dict(observation=obs, source=source), 503)
    post(client, WINDOW, dict(observation=obs, source=dict(source, data_pack_directory="local")), 422)
    monkeypatch.setattr("moira_server.app.create_engine", lambda config: moira_engine)
    config = ServerConfig(docs_enabled=False, physical_visibility_data_pack_directory=str(tmp_path))
    with TestClient(create_app(config)) as api:
        data = post(api, WINDOW, dict(observation=obs, source=source))
    original = data["original"]
    assert original["status"] == "not_evaluable" and original["reason"] == "visibility_data_pack_missing"
    assert original["solver_receipt"]["search_window_days"] == 2
    assert data["at_source_epochs"] == []
    assert data["search"]["request"]["body"] == "Mars"


@pytest.mark.slow
def test_physical_window_replays_external_visibility_goldens(moira_engine, monkeypatch):
    directory = os.environ.get("MOIRA_PHASE3_VISIBILITY_PACK")
    if not directory:
        pytest.skip("set MOIRA_PHASE3_VISIBILITY_PACK to replay the external event goldens")
    path = Path(__file__).parents[1] / "golden" / "physical_visibility_phase3_events.json"
    golden = json.loads(path.read_text(encoding="utf-8"))
    digest = golden["exact_data_pack"]["manifest_sha256"]
    background = dict(
        golden["policy"]["background"], kind="directional", component_ids=["phase3_reference_dark_sky"],
        source_id="phase3_reference_dark_sky_v1", source_receipt_sha256="a" * 64,
        method_id="source_locked_reference_anchor_v1",
    )
    config = ServerConfig(docs_enabled=False, physical_visibility_data_pack_directory=directory,
                          physical_visibility_data_pack_manifest_sha256=digest)
    monkeypatch.setattr("moira_server.app.create_engine", lambda config: moira_engine)
    with TestClient(create_app(config)) as api:
        for case in golden["cases"]:
            source = dict(type="physical_visibility", phase=case["phase"], jd_start=case["jd_start"],
                          search_days=case["search_window_days"],
                          policy=dict(background=background, expected_manifest_sha256=digest))
            epoch = case["engine_result"]["event_jd_ut"]
            site = ObserverSite(case["latitude_deg"], case["longitude_deg"], 20)
            obs = replace(SUN, body=case["target"], site=site,
                          start_jd_ut1=epoch - 0.2, end_jd_ut1=epoch + 0.2)
            data = post(api, WINDOW, dict(observation=obs, source=source))
            assert data["original"]["status"] == "evaluated"
            actual = data["original"]["event_jd_ut"]
            assert abs(actual - epoch) * 86400 <= 0.5
            assert asdict(moira_engine.local_clearance_at(obs, actual)) in data["at_source_epochs"]

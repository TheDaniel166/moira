"""Light Box checks for dated planetary and sky outputs at the HTTP boundary."""

from datetime import datetime
from itertools import product
import math
from types import SimpleNamespace

import erfa
from fastapi.testclient import TestClient
import pytest

from moira.julian import datetime_from_jd, jd_from_datetime, utc_to_tt, utc_to_ut1
from moira.planets import planet_at, sky_position_at
from moira_server.app import create_app
from moira_server.config import ServerConfig
from moira_server.dependencies import get_engine
from tests.integration.test_lightbox_relative_planet import inpop_position_reader as inpop_position_reader
from tests.support.lightbox_position_reference import (
    APPARENT_REFERENCE,
    POSITION_REFERENCE,
    SKY_REFRACTION_REFERENCE,
    direction_error_arcsec,
    ecliptic_from_jpl_vector,
    record_position_evidence,
)


pytestmark = [pytest.mark.requires_ephemeris, pytest.mark.loopback]
_PLANET_ROUTES = {"position_planet": "/v1/positions/planet", "position_planet_reduction": "/v1/positions/planet/reduction"}
_SKY = "/v1/positions/sky"
_AU_KM = 149597870.7
_J2000 = "2000-01-01T12:00:00Z"
_HISTORICAL = "1500-01-01T00:00:00Z"
_PLANET_OBSERVER = {"observer_lat": 40.7128, "observer_lon": -74.006, "observer_elev_m": 10.0}
_PLANET_FLAGS = ("apparent", "aberration", "grav_deflection", "nutation")
_SKY_FLAGS = ("aberration", "grav_deflection", "nutation", "refraction")


@pytest.fixture(params=_PLANET_ROUTES)
def surface(request):
    return request.param


def _client(engine):
    app = create_app(ServerConfig(docs_enabled=False))
    app.dependency_overrides[get_engine] = lambda: engine
    return TestClient(app)


def _post(client, route, request):
    response = client.post(route, json=request)
    assert response.status_code == 200, (request, response.text)
    body = response.json()
    if route.endswith("/reduction"):
        return body["result"], body["reduction"]
    truth = body.pop("computation_truth")
    return body, truth


def _clock_orientation(truth, request, longitude=None):
    jd_utc = jd_from_datetime(datetime.fromisoformat(request["dt"]))
    assert truth["jd_ut"] == pytest.approx(utc_to_ut1(jd_utc), abs=2e-9, rel=0)
    assert truth["jd_tt"] == pytest.approx(utc_to_tt(jd_utc), abs=2e-9, rel=0)
    tt = (2451545.0, truth["ephemeris_jd_tt"] - 2451545.0)
    ut = (2451545.0, truth["jd_ut"] - 2451545.0)
    epsilon = erfa.obl06(*tt)
    if request.get("nutation", True):
        _, deps = erfa.nut06a(*tt)
        epsilon += deps
        sidereal = erfa.gst06a(*ut, *tt)
    else:
        sidereal = erfa.gmst06(*ut, *tt) + erfa.eect00(*tt)
    assert truth["obliquity_deg"] == pytest.approx(math.degrees(epsilon), rel=0, abs=2e-7)
    supplied = truth["observer"]["local_sidereal_time_deg"]
    if longitude is None:
        assert supplied is None
    else:
        assert abs(math.remainder(supplied - math.degrees(sidereal) - longitude, 360)) < 2e-6


def _planet_fields(result, truth, request, *, stages=True):
    flags = {name: request.get(name, True) for name in _PLANET_FLAGS}
    topo = request.get("observer_lat") is not None
    assert truth["center"] == ("topocentric" if topo else "geocentric")
    assert result["is_topocentric"] is topo
    assert truth["source_vessel"] == "PlanetData"
    assert truth["selection_surface"] == "planet_at"
    assert "planet_at" in truth["stage_sequence"]
    corrections = truth["correction_truth"]
    for name, value in flags.items():
        assert corrections[f"{name}_requested"] is value
    assert corrections["topocentric_requested"] is topo
    assert corrections["topocentric_applied"] is topo
    assert corrections["apparent_applied"] is flags["apparent"]
    assert corrections["light_time_applied"] is flags["apparent"]
    assert corrections["aberration_applied"] is (flags["apparent"] and flags["aberration"])
    suppressed = result["name"] in {"Sun", "Moon"}
    assert corrections["grav_deflection_applied"] is (flags["apparent"] and flags["grav_deflection"] and not suppressed)
    assert corrections["nutation_applied"] is flags["nutation"]
    assert result["retrograde"] is (result["speed"] < 0)
    assert result["distance_au"] == pytest.approx(result["distance"] / _AU_KM, rel=1e-12, abs=0)
    if stages:
        terminal = truth["stage_longitudes"]["topocentric"]
        # The trace rounds ecliptic longitudes to six decimal places.
        assert abs(math.remainder(terminal - result["longitude"], 360)) < 5.1e-7, (terminal, result["longitude"])
        deltas = [row["delta"] for row in truth["stages"] if row["enabled"] and row["delta"] is not None]
        assert truth["total_delta_arcsec"] == pytest.approx(math.fsum(deltas), rel=0, abs=1e-6)
    else:
        assert truth["stages"] is None and truth["total_delta_arcsec"] is None
    _clock_orientation(truth, request, request.get("observer_lon"))


def _planet_external_residuals(result, expected):
    return {
        "direction_arcsec": direction_error_arcsec(
            result["longitude"], result["latitude"], expected["longitude_deg"], expected["latitude_deg"],
        ),
        "distance_km": result["distance"] - expected["distance_au"] * _AU_KM,
    }


def test_planet_http_apparent_positions_against_horizons(moira_engine, surface, record_property):
    route = _PLANET_ROUTES[surface]
    by_case = APPARENT_REFERENCE["scenarios"]
    with _client(moira_engine) as client:
        for case, date, observer in (
            ("j2000-geocentric", _J2000, {}),
            ("eclipse-topocentric-moon", "2024-04-08T18:00:00Z", _PLANET_OBSERVER),
        ):
            for name, entry in by_case[case]["body_samples"].items():
                request = {"dt": date, "body": name, **observer}
                result, truth = _post(client, route, request)
                assert result["name"] == name
                _planet_fields(result, truth, request)
                before, expected, after = entry["samples"]
                assert truth["ephemeris_jd_tt"] == pytest.approx(expected["jd_tt"], abs=2e-9, rel=0)
                residuals = _planet_external_residuals(result, expected)
                if observer:
                    assert residuals["direction_arcsec"] < 2.0
                    assert abs(residuals["distance_km"]) < 2.0
                else:
                    assert residuals["direction_arcsec"] < 1.0
                    assert abs(residuals["distance_km"]) < 0.25
                    rate = math.remainder(after["longitude_deg"] - before["longitude_deg"], 360)
                    rate /= after["jd_tt"] - before["jd_tt"]
                    residuals["speed_deg_per_day"] = result["speed"] - rate
                    assert abs(residuals["speed_deg_per_day"]) < 0.002
                record_position_evidence(record_property, surface, f"{case}/{name}", residuals)


def _geometric_witness(client, surface, record_property, case, name, date, with_nutation):
    request = {"dt": date, "body": case["body"], "apparent": False, "nutation": with_nutation}
    result, truth = _post(client, _PLANET_ROUTES[surface], request)
    _planet_fields(result, truth, request)
    sample = case["samples"][1]
    assert truth["ephemeris_jd_tt"] == pytest.approx(sample["jd_tt"], abs=2e-9, rel=0)
    lon, lat, distance = ecliptic_from_jpl_vector(sample, nutation=with_nutation)
    residuals = {
        "direction_arcsec": direction_error_arcsec(result["longitude"], result["latitude"], lon, lat),
        "distance_km": result["distance"] - distance,
    }
    assert residuals["direction_arcsec"] < 0.001, residuals
    assert abs(residuals["distance_km"]) < 0.02, residuals
    record_position_evidence(record_property, surface, name, residuals)
    return truth


def test_planet_http_geometric_frames_and_historical_clock(moira_engine, surface, record_property):
    cases = {row["case"]: row for row in POSITION_REFERENCE["relative_de441"]}
    with _client(moira_engine) as client:
        for nutation in (False, True):
            _geometric_witness(client, surface, record_property, cases["mercury-earth"], f"geometric-nutation-{int(nutation)}",
                               _J2000, nutation)
        historical = _geometric_witness(client, surface, record_property, cases["moon-earth-historical"],
                                        "historical-moon", _HISTORICAL, True)
        assert abs(historical["ephemeris_jd_tt"] - historical["jd_tt"]) * 86400 > 1


def test_planet_http_inpop_geometric_position(inpop_position_reader, surface, record_property):
    (case,) = [row for row in POSITION_REFERENCE["relative_inpop19a"]["cases"] if row["center"] == "Earth"]
    utc = case["jd_ut1"]
    for _ in range(3):
        utc += case["jd_ut1"] - utc_to_ut1(utc)
    with _client(SimpleNamespace(_reader=inpop_position_reader)) as client:
        _geometric_witness(client, surface, record_property, case, "inpop-geometric-moon",
                           datetime_from_jd(utc).isoformat(), True)


def _assert_same_result(result, direct, keys):
    for key in keys:
        assert result[key] == pytest.approx(getattr(direct, key), rel=0, abs=1e-8), key


def test_planet_http_combines_correction_flags(moira_engine, surface, record_property):
    ut = utc_to_ut1(jd_from_datetime(datetime.fromisoformat(_J2000)))
    route = _PLANET_ROUTES[surface]
    with _client(moira_engine) as client:
        for label, observer in (("geo", {}), ("topo", _PLANET_OBSERVER)):
            for bits in product((False, True), repeat=len(_PLANET_FLAGS)):
                flags = dict(zip(_PLANET_FLAGS, bits, strict=True))
                request = {"dt": _J2000, "body": "Mars", **flags, **observer}
                result, truth = _post(client, route, request)
                _planet_fields(result, truth, request)
                lst = truth["observer"]["local_sidereal_time_deg"]
                direct = planet_at("Mars", ut, reader=moira_engine._reader, lst_deg=lst, **flags, **observer)
                _assert_same_result(result, direct, ("longitude", "latitude", "speed", "distance"))
                pattern = "".join(str(int(bit)) for bit in bits)
                record_position_evidence(record_property, surface, f"{label}-flags-{pattern}", {"policy_mismatches": 0})


def _sky_fields(result, truth, request):
    flags = {name: request.get(name, True) for name in _SKY_FLAGS}
    corrections = truth["correction_truth"]
    assert truth["source_vessel"] == "SkyPosition"
    for flag, value in flags.items():
        assert corrections[f"{flag}_requested"] is value
    assert corrections["light_time_applied"] is True
    assert corrections["topocentric_applied"] is True
    assert corrections["apparent_pipeline_applied"] is True
    assert corrections["aberration_applied"] is flags["aberration"]
    assert corrections["nutation_applied"] is flags["nutation"]
    masked = result["name"] in {"Sun", "Moon"}
    assert corrections["grav_deflection_applied"] is (flags["grav_deflection"] and not masked)
    refraction = truth["refraction_truth"]
    assert corrections["refraction_applied"] is (refraction["status"] == "applied")
    assert (refraction["status"] != "disabled") is flags["refraction"]
    assert result["altitude"] == pytest.approx(
        refraction["geometric_altitude_deg"] + refraction["correction_deg"], rel=0, abs=1e-12,
    )
    _clock_orientation(truth, request, request["longitude"])


def test_sky_http_airless_equatorial_and_horizontal_against_horizons(moira_engine, record_property):
    with _client(moira_engine) as client:
        for case in POSITION_REFERENCE["de441_sky"]:
            request = case["request"]
            result, truth = _post(client, _SKY, request)
            _sky_fields(result, truth, request)
            assert truth["ephemeris_jd_tt"] == pytest.approx(case["jd_tt"], abs=2e-9, rel=0)
            residuals = {
                "equatorial_arcsec": direction_error_arcsec(
                    result["right_ascension"], result["declination"], case["ra_deg"], case["dec_deg"],
                ),
                "horizontal_arcsec": direction_error_arcsec(
                    result["azimuth"], result["altitude"], case["azimuth_deg"], case["altitude_deg"],
                ),
                "distance_km": result["distance"] - case["distance_au"] * _AU_KM,
            }
            assert residuals["equatorial_arcsec"] < 2.0, residuals
            assert residuals["horizontal_arcsec"] < 3.0, residuals
            assert abs(residuals["distance_km"]) < 2.0, residuals
            record_position_evidence(record_property, "position_sky", case["case"], residuals)


def test_sky_http_combines_corrections_and_environment(moira_engine, record_property):
    base = {"dt": _J2000, "body": "Mars", "latitude": 0.0, "longitude": 0.0, "elevation_m": 150.0}
    ut = utc_to_ut1(jd_from_datetime(datetime.fromisoformat(_J2000)))
    request_environment = {"pressure_mbar": 823.0, "temperature_c": 14.0, "relative_humidity": 0.72}
    with _client(moira_engine) as client:
        for bits in product((False, True), repeat=len(_SKY_FLAGS)):
            flags = dict(zip(_SKY_FLAGS, bits, strict=True))
            request = {**base, **flags, **request_environment}
            result, truth = _post(client, _SKY, request)
            _sky_fields(result, truth, request)
            for field, expected in request_environment.items():
                assert truth["environment_truth"][f"{field}_requested"] == expected
                assert truth["environment_truth"][f"{field}_applied"] == (expected if flags["refraction"] else None)
            direct = sky_position_at("Mars", ut, 0.0, 0.0, observer_elev_m=150.0, reader=moira_engine._reader,
                                     **flags, **request_environment)
            _assert_same_result(result, direct, ("right_ascension", "declination", "azimuth", "altitude", "distance"))
            pattern = "".join(str(int(bit)) for bit in bits)
            record_position_evidence(record_property, "position_sky", f"sky-flags-{pattern}", {"policy_mismatches": 0})


def test_planet_http_catalog_selection(small_body_reader_pool, surface, record_property):
    route = _PLANET_ROUTES[surface]
    reader = small_body_reader_pool
    cases = (
        ("asteroid-geocentric", "Ceres", _J2000, {}),
        ("asteroid-topocentric", "Ceres", _J2000, _PLANET_OBSERVER),
        ("comet-geocentric", "comet:1P/Halley", "1986-02-09T12:00:00Z", {}),
    )
    with _client(SimpleNamespace(_reader=reader)) as client:
        for case, body, date, observer in cases:
            request = {"body": body, "dt": date, **observer}
            result, truth = _post(client, route, request)
            ut = utc_to_ut1(jd_from_datetime(datetime.fromisoformat(date)))
            direct = planet_at(body, ut, reader=reader, lst_deg=truth["observer"]["local_sidereal_time_deg"], **observer)
            assert result["name"] == direct.name
            _planet_fields(result, truth, request, stages=not body.startswith("comet:"))
            _assert_same_result(result, direct, ("longitude", "latitude", "speed", "distance"))
            record_position_evidence(record_property, surface, case, {"policy_mismatches": 0})
        for case, options in (
            ("comet-topocentric-refused", _PLANET_OBSERVER),
            ("comet-partial-refused", {"nutation": False}),
        ):
            response = client.post(route, json={"body": "comet:1P/Halley", "dt": "1986-02-09T12:00:00Z", **options})
            assert response.status_code == 422 and "comet" in response.json()["message"].lower(), response.text
            record_position_evidence(record_property, surface, case, {"policy_mismatches": 0})


def test_planet_http_refuses_invalid_selection(moira_engine, surface, record_property):
    cases = (
        ("unadmitted-planet", {"body": "Not a planet"}),
        ("partial-observer", {"observer_lat": 40.0}),
        ("planet-naive-datetime", {"dt": "2000-01-01T12:00:00"}),
    )
    with _client(moira_engine) as client:
        for case, overrides in cases:
            response = client.post(_PLANET_ROUTES[surface], json={"body": "Mars", "dt": _J2000, **overrides})
            assert response.status_code == 422 and response.json()["error_code"] == "validation_error", response.text
            record_position_evidence(record_property, surface, case, {"policy_mismatches": 0})


def test_sky_http_catalog_selection(small_body_reader_pool, record_property):
    reader = small_body_reader_pool
    with _client(SimpleNamespace(_reader=reader)) as client:
        for case, body, dt in (
            ("sky-asteroid", "Ceres", _J2000),
            ("sky-comet", "comet:1P/Halley", "1986-02-09T12:00:00Z"),
        ):
            request = {"body": body, "dt": dt, "latitude": 40.0, "longitude": -75.0, "refraction": False}
            result, truth = _post(client, _SKY, request)
            _sky_fields(result, truth, request)
            ut = utc_to_ut1(jd_from_datetime(datetime.fromisoformat(dt)))
            direct = sky_position_at(body, ut, 40.0, -75.0, reader=reader, refraction=False)
            assert result["name"] == direct.name
            _assert_same_result(result, direct, ("right_ascension", "declination", "azimuth", "altitude", "distance"))
            record_position_evidence(record_property, "position_sky", case, {"policy_mismatches": 0})


def _sky_refraction_pair(client, request, status):
    result, truth = _post(client, _SKY, request)
    assert _post(client, _SKY + "/reduction", request) == (result, truth)
    _sky_fields(result, truth, request)
    airless, _ = _post(client, _SKY, {**request, "refraction": False})
    for field in ("right_ascension", "declination", "azimuth", "distance"):
        assert result[field] == airless[field]
    optical = truth["refraction_truth"]
    assert optical["status"] == status
    assert optical["geometric_altitude_deg"] == airless["altitude"]
    if request.get("refraction", True):
        assert optical["model"] == "sinclair_optical_two_layer"
        assert optical["wavelength_micron"] == 0.574
        assert optical["lapse_rate_k_per_m"] == 0.0065
    else:
        assert optical["model"] is None
    for field, default in (("pressure_mbar", 1013.25), ("temperature_c", 10.0), ("relative_humidity", 0.0)):
        value = request.get(field, default)
        assert truth["environment_truth"][f"{field}_requested"] == value
        assert truth["environment_truth"][f"{field}_applied"] == (value if status == "applied" else None)
    if status != "applied":
        assert optical["correction_deg"] == 0.0
        assert result["altitude"] == airless["altitude"]
    return result, optical


def test_sky_http_refraction_against_independent_rays(moira_engine, monkeypatch, record_property):
    request = {"body": "Sun", "dt": _J2000, "longitude": 0.0, "refraction": True}
    with _client(moira_engine) as client:
        for case in SKY_REFRACTION_REFERENCE["ray_reference"]["cases"]:
            altitude = case["geometric_altitude_deg"]
            monkeypatch.setattr("moira.planets.equatorial_to_horizontal", lambda *args: (180.0, altitude))
            parameters = dict(
                latitude=case["latitude"], elevation_m=case["height"], pressure_mbar=case["pressure"],
                temperature_c=case["temperature"], relative_humidity=case["humidity"],
            )
            result, optical = _sky_refraction_pair(client, {**request, **parameters}, case["status"])
            residuals = {
                "optical_altitude_arcsec": (result["altitude"] - case["apparent_altitude_deg"]) * 3600,
                "optical_boundary_arcsec": (optical["minimum_geometric_altitude_deg"]
                                           - case["minimum_geometric_altitude_deg"]) * 3600,
                "policy_mismatches": 0,
            }
            assert abs(residuals["optical_altitude_arcsec"]) < 0.01, case["case"]
            assert abs(residuals["optical_boundary_arcsec"]) < 0.01, case["case"]
            record_position_evidence(record_property, "position_sky", case["case"], residuals)


def test_sky_http_refraction_against_published_table(moira_engine, monkeypatch, record_property):
    table = SKY_REFRACTION_REFERENCE["published_table"]
    request = {"body": "Sun", "dt": _J2000, "longitude": 0.0, "refraction": True, **table["weather"]}
    with _client(moira_engine) as client:
        for observed_zenith, bend in table["entries"]:
            altitude = 90.0 - observed_zenith - bend / 3600
            monkeypatch.setattr("moira.planets.equatorial_to_horizontal", lambda *args: (180.0, altitude))
            _, optical = _sky_refraction_pair(client, request, "applied")
            residual = optical["correction_deg"] * 3600 - bend
            assert abs(residual) < 0.02
            record_position_evidence(
                record_property, "position_sky", f"sky-hmnao-z{observed_zenith}",
                {"published_table_arcsec": residual},
            )


def test_sky_http_refraction_against_horizons_increments(moira_engine, record_property):
    with _client(moira_engine) as client:
        for case in SKY_REFRACTION_REFERENCE["horizons"]["cases"]:
            result, optical = _sky_refraction_pair(client, case["request"], "applied")
            a = case["airless_altitude_deg"]
            expected_bend = case["refracted_altitude_deg"] - a
            residuals = {
                "horizons_airless_altitude_arcsec": (optical["geometric_altitude_deg"] - a) * 3600,
                "horizons_refraction_arcsec": (optical["correction_deg"] - expected_bend) * 3600,
            }
            assert abs(residuals["horizons_airless_altitude_arcsec"]) < 3.0
            assert abs(residuals["horizons_refraction_arcsec"]) < (45.0 if a < 2 else 12.0)
            assert result["altitude"] > optical["geometric_altitude_deg"]
            record_position_evidence(record_property, "position_sky", case["case"], residuals)


def test_sky_http_refraction_discloses_disabled_or_unsupported_environment(moira_engine, record_property):
    request = {"body": "Sun", "dt": _J2000, "latitude": 51.5, "longitude": -0.1}
    cases = {
        "disabled": ({"refraction": False}, "disabled"),
        "outside-pressure": ({"pressure_mbar": 1100.01}, "outside_model_environment"),
        "outside-temperature-low": ({"temperature_c": -60.01}, "outside_model_environment"),
        "outside-temperature-high": ({"temperature_c": 50.01}, "outside_model_environment"),
        "outside-height-low": ({"elevation_m": -500.01}, "outside_model_environment"),
        "outside-height-high": ({"elevation_m": 9000.01}, "outside_model_environment"),
        "outside-water-pressure": (
            {"pressure_mbar": 10.0, "temperature_c": 50.0, "relative_humidity": 1.0},
            "outside_model_environment",
        ),
    }
    with _client(moira_engine) as client:
        for name, (parameters, status) in cases.items():
            _, optical = _sky_refraction_pair(client, {**request, **parameters}, status)
            assert optical["minimum_geometric_altitude_deg"] is None
            record_position_evidence(
                record_property, "position_sky", f"sky-optical-{name}", {"policy_mismatches": 0},
            )

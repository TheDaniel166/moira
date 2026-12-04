"""Replay independent Horizons, ERFA, and USNO evidence through both horizon routes."""

from datetime import datetime
import json
import math

from fastapi.testclient import TestClient
import numpy as np
import pytest

from moira.julian import tt_to_ut
from moira.rise_set import TwilightTimes
from moira_server.app import create_app
from moira_server.config import ServerConfig
from moira_server.dependencies import get_engine
from moira_server.serializers.phenomena import serialize_rise_set_phenomena, serialize_twilight_times
from scripts.replay_lightbox_receipts import (
    HORIZON_EVENT_SURFACES,
    horizon_event_case_limits,
    horizon_event_reference,
)


pytestmark = pytest.mark.loopback
erfa = pytest.importorskip("erfa")
REFERENCE = horizon_event_reference()
TWILIGHT_FIELDS = (
    "astronomical_dawn", "nautical_dawn", "civil_dawn", "sunrise",
    "sunset", "civil_dusk", "nautical_dusk", "astronomical_dusk",
)


@pytest.fixture(scope="module")
def horizon_client(moira_engine):
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("moira_server.app.create_engine", lambda config: moira_engine)
        app = create_app(ServerConfig(docs_enabled=False, prewarm_enabled=False))
        app.dependency_overrides[get_engine] = lambda: moira_engine
        with TestClient(app) as client:
            yield client


SECONDS_PER_DAY = 86400.0
J2000 = 2451545.0
D2R = math.pi / 180
AS2R = D2R / 3600
PHENOMENA_FIELDS = ("rise", "set", "transit", "anti_transit")
TWILIGHT_FIELDS = ("astronomical_dawn", "nautical_dawn", "civil_dawn", "sunrise",
                   "sunset", "civil_dusk", "nautical_dusk", "astronomical_dusk")


def _julian_utc_parts(label):
    value = datetime.fromisoformat(label)
    assert value.utcoffset().total_seconds() == 0
    return erfa.dtf2d("UTC", value.year, value.month, value.day, value.hour, value.minute,
                     value.second + value.microsecond / 1e6)


def _horizons_measure(event):
    if "bracket" not in event:
        minimum, maximum = event["altitude_range_deg"]
        assert event["target_deg"] < minimum or maximum < event["target_deg"]
        return None
    (start, before, dut1_before), (end, after, dut1_after) = event["bracket"]
    direction = event["direction"]
    assert direction * before < 0 <= direction * after
    assert abs((end - start) * SECONDS_PER_DAY - 60.0) < 0.01
    fraction = -before / (after - before)
    return start + fraction * (end - start), dut1_before + fraction * (dut1_after - dut1_before)


def _stellar_measures(reference, product):
    operands = reference["request"]
    dut1_dates, dut1_values = zip(*reference["dut1_samples"], strict=True)
    ra = reference["ra_deg"] * D2R
    dec = reference["dec_deg"] * D2R
    start = operands["jd_start"]
    astrometry = (
        ra, dec, reference["pm_ra_cosdec_mas"] * AS2R / (1000 * math.cos(dec)),
        reference["pm_dec_mas"] * AS2R / 1000, reference["parallax_mas"] / 1000,
        reference["radial_velocity_km_per_s"],
    )

    def dut1_at(epoch):
        return float(np.interp(epoch, dut1_dates, dut1_values))

    def direction(offset):
        epoch = start + offset
        utc = (J2000, epoch - J2000)
        ut1 = erfa.utcut1(*utc, dut1_at(epoch))
        tt = erfa.taitt(*erfa.utctai(*utc))
        if product == "apparent":
            cio_ra, declination, equation_of_origins = erfa.atci13(*astrometry, *tt)
            right_ascension = cio_ra - equation_of_origins
        else:
            propagated_ra, propagated_dec, *_ = erfa.pmsafe(*astrometry, J2000, 0.0, *tt)
            vector = erfa.pnm06a(*tt) @ erfa.s2c(propagated_ra, propagated_dec)
            right_ascension, declination = erfa.c2s(vector)
        hour_angle = erfa.gst06a(*ut1, *tt) + operands["lon"] * D2R - right_ascension
        lat = operands["lat"] * D2R
        altitude = math.asin(math.sin(lat) * math.sin(declination) +
                             math.cos(lat) * math.cos(declination) * math.cos(hour_angle))
        return math.degrees(altitude), math.degrees(hour_angle)

    def crossing(component, target, sign):
        def error(offset):
            return math.remainder(direction(offset)[component] - target, 360.0)

        offsets = np.linspace(0.0, 1.0, 145)
        errors = [error(offset) for offset in offsets]
        (left, right), = [(a, b) for a, b, x, y in zip(offsets[:-1], offsets[1:], errors[:-1], errors[1:], strict=True)
                          if sign * x < 0 <= sign * y and max(abs(x), abs(y)) < 90]
        for _ in range(30):
            midpoint = (left + right) / 2
            if sign * error(midpoint) < 0:
                left = midpoint
            else:
                right = midpoint
        epoch = start + (left + right) / 2
        return epoch, dut1_at(epoch)

    return {
        "rise": crossing(0, -0.5667, 1), "set": crossing(0, -0.5667, -1),
        "transit": crossing(1, 0, 1), "anti_transit": crossing(1, 180, 1),
    }


def _instant_residuals(actual, expected):
    jd_utc, dut1 = expected
    jd_label = _julian_utc_parts(actual["datetime_utc"])
    label_ut1 = erfa.utcut1(*jd_label, dut1)
    return {
        "epoch_seconds": abs((actual["jd_ut"] - jd_utc) * SECONDS_PER_DAY - dut1),
        "utc_label_seconds": abs(math.fsum([*label_ut1, -actual["jd_ut"]])) * SECONDS_PER_DAY,
    }


def _post(client, surface, request):
    route = HORIZON_EVENT_SURFACES[surface][0].removeprefix("rest:POST:")
    response = client.post(route, json=request)
    assert response.status_code == 200, (route, request, response.text)
    return response.json()


def _record(record_property, surface, name, residuals):
    limits = horizon_event_case_limits(surface)[name]
    assert residuals.keys() == limits.keys()
    for metric, measured in residuals.items():
        assert 0 <= measured < limits[metric], (surface, name, metric, measured)
    record_property(f"lightbox_horizon_{surface}", json.dumps({"case": name, "residuals": residuals}))


def _compare_events(result, expected, *, window):
    assert result.keys() == expected.keys()
    residuals = {"decision_mismatches": 0}
    for field, reference in expected.items():
        actual = result[field]
        if reference is None:
            assert actual is None, (field, actual)
            continue
        assert actual is not None, field
        assert window[0] <= actual["jd_ut"] < window[1], (field, actual, window)
        for metric, value in _instant_residuals(actual, reference).items():
            residuals[metric] = max(residuals.get(metric, 0.0), value)
    return residuals


def _published_residual(result, dates):
    differences = [abs(math.fsum([*_julian_utc_parts(result[field]["datetime_utc"]), -jd]))
                   for field, jd in dates.items()]
    return max(differences) * SECONDS_PER_DAY


@pytest.mark.requires_ephemeris(content_identity="DE441")
@pytest.mark.parametrize("name", tuple(REFERENCE["phenomena"]))
def test_phenomena_http_against_horizons(horizon_client, name, record_property):
    case = REFERENCE["phenomena"][name]
    request = case["request"]
    start = request["jd_start"]
    result = _post(horizon_client, "phenomena", request)
    events = {field: _horizons_measure(reference) for field, reference in case["events"].items()}
    residuals = _compare_events(result, events, window=(start, start + 1.0))
    _record(record_property, "phenomena", name, residuals)


@pytest.mark.requires_ephemeris(content_identity="DE441")
def test_phenomena_http_distinguishes_both_sirius_products(horizon_client, record_property):
    case = REFERENCE["sirius"]
    start = case["request"]["jd_start"]
    actual = {}
    expected = {}
    for product in ("astrometric", "apparent"):
        actual[product] = _post(horizon_client, "phenomena", {
            **case["request"], "policy": {"star_product": product},
        })
        expected[product] = _stellar_measures(case, product)
        residuals = _compare_events(actual[product], expected[product], window=(start, start + 1.0))
        residuals["published_utc_seconds"] = _published_residual(actual[product], case["usno_utc_jd"])
        _record(record_property, "phenomena", f"sirius-{product}", residuals)

    for field in expected["astrometric"]:
        apparent_utc, apparent_dut1 = expected["apparent"][field]
        astrometric_utc, astrometric_dut1 = expected["astrometric"][field]
        expected_seconds = ((apparent_utc - astrometric_utc) * SECONDS_PER_DAY
                            + apparent_dut1 - astrometric_dut1)
        delta = (actual["apparent"][field]["jd_ut"] - actual["astrometric"][field]["jd_ut"]) * SECONDS_PER_DAY
        assert abs(expected_seconds) > 0.05
        assert abs(delta - expected_seconds) < 0.02, (field, delta, expected_seconds)


@pytest.mark.requires_ephemeris(content_identity="DE441")
@pytest.mark.parametrize("name", tuple(REFERENCE["twilight"]))
def test_twilight_http_against_horizons_and_usno(horizon_client, name, record_property):
    case = REFERENCE["twilight"][name]
    request = case["request"]
    solar_noon = request["jd_day"] + 0.5 - request["lon"] / 360
    result = _post(horizon_client, "twilight", request)
    assert result.pop("jd_day") == request["jd_day"]
    events = {field: _horizons_measure(reference) for field, reference in case["events"].items()}
    residuals = _compare_events(result, events, window=(solar_noon - 0.5, solar_noon + 0.5))
    reported = [result[field]["jd_ut"] for field in TWILIGHT_FIELDS if result[field] is not None]
    assert reported == sorted(set(reported))
    if case["usno_utc"]:
        published = {field: sum(_julian_utc_parts(label)) for field, label in case["usno_utc"].items()}
        residuals["published_utc_seconds"] = _published_residual(result, published)
        assert result["civil_dusk"]["datetime_utc"].startswith("2024-06-22T")
    _record(record_property, "twilight", name, residuals)


@pytest.mark.parametrize("surface", tuple(HORIZON_EVENT_SURFACES))
def test_horizon_routes_refuse_invalid_inputs(horizon_client, surface, record_property):
    case = next(iter(REFERENCE[surface].values()))
    route = HORIZON_EVENT_SURFACES[surface][0].removeprefix("rest:POST:")
    invalid = [{"lat": 91.0}, {"lon": -181.0}, {"extra": True}]
    if surface == "phenomena":
        invalid.extend([{"body": "not-a-body"}, {"policy": {"disc_reference": "rim"}},
                        {"policy": {"star_product": "unknown"}}])
    for fields in invalid:
        response = horizon_client.post(route, json={**case["request"], **fields})
        assert response.status_code == 422
        assert response.json()["error_code"] == "validation_error"
    _record(record_property, surface, "input-refusals", {"decision_mismatches": 0})


def test_horizon_serializers_keep_the_ut1_instant_and_carry_the_leap_label():
    tt = sum(erfa.taitt(*erfa.utctai(*erfa.dtf2d("UTC", 2016, 12, 31, 23, 59, 60.25))))
    ut1 = tt_to_ut(tt)
    phenomena = serialize_rise_set_phenomena({"Rise": ut1})
    twilight_values = dict.fromkeys(TWILIGHT_FIELDS)
    twilight_values["sunrise"] = ut1
    twilight = serialize_twilight_times(TwilightTimes(jd_day=2457753.5, **twilight_values))
    for instant in (phenomena.rise, twilight.sunrise):
        assert instant is not None and instant.jd_ut == ut1
        prefix = "2016-12-31T23:59:60"
        assert instant.datetime_utc.startswith(prefix) and instant.datetime_utc.endswith("+00:00")
        fraction = float(instant.datetime_utc[len(prefix):-6])
        assert abs(fraction - 0.25) < 0.0001

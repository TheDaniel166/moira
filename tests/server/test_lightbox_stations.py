"""Measured station HTTP results against Horizons and the installed asteroid SPKs."""

from datetime import datetime
import json
import math

from fastapi.testclient import TestClient
import numpy as np
from numpy.polynomial import Polynomial
import pytest

from moira import Moira
from moira.julian import tt_to_ut
from moira.stations import StationEvent
from moira_server.app import create_app
from moira_server.config import ServerConfig
from moira_server.dependencies import get_engine
from moira_server.serializers.phenomena import serialize_station_event
from scripts.replay_lightbox_receipts import (
    STATION_SURFACES,
    station_asteroid_reference,
    station_case_limits,
    station_reference,
)


pytestmark = pytest.mark.loopback
erfa = pytest.importorskip("erfa")
REFERENCE = station_reference()
ASTEROID_REFERENCE = station_asteroid_reference()
SECONDS_PER_DAY = 86400.0
J2000 = 2451545.0
RATE_HALF_SPAN = 0.002


def _station_client(engine):
    app = create_app(ServerConfig(docs_enabled=False, prewarm_enabled=False))
    app.dependency_overrides[get_engine] = lambda: engine
    return TestClient(app)


@pytest.fixture(scope="module")
def station_client(moira_engine):
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("moira_server.app.create_engine", lambda config: moira_engine)
        with _station_client(moira_engine) as client:
            yield client


@pytest.fixture(scope="module")
def asteroid_station_client(planetary_kernel_path):
    # Use the facade's installed catalog discovery so the real routing
    # receipts carry the catalog manifest and shard identity.
    engine = Moira(kernel_path=str(planetary_kernel_path))
    reader = engine._reader_obj
    try:
        assert engine._supplemental_kernel_init_error is None
        assert reader is not None
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr("moira_server.app.create_engine", lambda config: engine)
            with _station_client(engine) as client:
                yield client, reader
    finally:
        if reader is not None:
            reader.close()


def _post(client, surface, body):
    route = STATION_SURFACES[surface].removeprefix("rest:POST:")
    response = client.post(route, json=body)
    assert response.status_code == 200, (route, body, response.text)
    return response


def _longitude(jd_tt, ra, dec):
    epoch = (J2000, jd_tt - J2000)
    obliquity = erfa.obl06(*epoch) + erfa.nut06a(*epoch)[1]
    transform = erfa.rx(obliquity, erfa.pnm06a(*epoch))
    x, y, _ = transform @ erfa.s2c(*np.radians([ra, dec]))
    return math.degrees(math.atan2(y, x)) % 360.0


def _reference_fit(case, *, station):
    samples = case["samples"]
    center = samples[len(samples) // 2][0]
    x = [jd - center for jd, _ in samples]
    lon = [_longitude(jd, *radec) for jd, radec in samples]
    unwrapped = np.degrees(np.unwrap(np.radians(lon)))
    curve = Polynomial.fit(x, unwrapped, 5).convert()
    t = Polynomial([0.0, 1.0])
    rate = (curve(t + RATE_HALF_SPAN) - curve(t - RATE_HALF_SPAN)) / (2.0 * RATE_HALF_SPAN)
    if station:
        offset, = [value.real for value in rate.roots() if abs(value.imag) < 1e-7 and abs(value.real) < 0.3]
        assert abs(center + offset - case["tt"]) * SECONDS_PER_DAY < 0.002
        assert abs(math.remainder(curve(offset) - case["longitude_deg"], 360)) * 3600 < 1e-5
        assert math.copysign(1, rate.deriv()(offset)) == case["direction"]
    else:
        assert abs(rate(0) - case["speed_deg_per_day"]) < 5e-10


def _record(record_property, surface, case, *, kernel=None, **residuals):
    limits = station_case_limits(surface)[case]
    values = {"decision_mismatches": 0, **residuals}
    assert values.keys() == limits.keys()
    for metric, value in values.items():
        assert abs(value) < limits[metric], (surface, case, metric, value)
    sample = {"case": case, "residuals": values}
    if kernel is not None:
        sample.update(kernel)
    record_property(f"lightbox_{surface}", json.dumps(sample))


def _verify_reduction(result, body, *, small_body=False):
    assert result["body"] == body
    assert result["body_family"] == ("small_body" if small_body else "major_planet")
    scope = "planetary_context_only_body_kernel_unreported" if small_body else "serving_de_le_model_identity"
    assert result["ephemeris_identity_scope"] == scope
    assert (result["planetary_ephemeris"], result["lunar_ephemeris"]) == ("DE441", "LE441")
    assert result["observer_center"] == "geocenter"
    assert result["result_frame"] == "true_ecliptic_and_equinox_of_date"
    assert result["position_mode"] == "apparent"
    assert result["speed_method"] == "centered_circular_finite_difference"
    assert result["speed_sample_timescale"] == "TT"
    assert result["speed_sample_half_span_days"] == (None if small_body else RATE_HALF_SPAN)
    assert all(result[key] is True for key in (
        "light_time_applied", "annual_aberration_applied", "gravitational_deflection_applied", "precession_applied", "nutation_applied",
    ))
    assert result["topocentric_applied"] is False


def _compare_station(actual, expected, *, body, start, end, small_body=False):
    if not small_body:
        _reference_fit(expected, station=True)
    assert actual["body"] == body
    going_direct = expected["direction"] == 1
    assert actual["station_type"] == ("direct" if going_direct else "retrograde")
    truth = actual["computation_truth"]
    reduction = truth["reduction"]
    _verify_reduction(reduction, body, small_body=small_body)
    assert reduction["jd_ut1"] == actual["jd_ut"]
    assert start <= truth["coarse_bracket_start_jd_ut"] < actual["jd_ut"] < truth["coarse_bracket_end_jd_ut"] <= end
    assert expected["direction"] * truth["speed_at_bracket_start_deg_per_day"] < 0
    assert expected["direction"] * truth["speed_at_bracket_end_deg_per_day"] > 0
    assert abs(truth["signed_speed_at_station_deg_per_day"]) < 1e-6
    assert truth["station_speed_threshold_deg_per_day"] == 0.0

    # Parse the published civil label through the independent leap-aware atomic
    # reduction and require agreement with the same event's TT clock.
    dt = datetime.fromisoformat(actual["datetime_utc"])
    assert dt.utcoffset().total_seconds() == 0.0
    utc = erfa.dtf2d("UTC", dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second + dt.microsecond / 1e6)
    label_tt = erfa.taitt(*erfa.utctai(*utc))
    return {
        "epoch_seconds": abs(reduction["jd_tt"] - expected["tt"]) * SECONDS_PER_DAY,
        "longitude_arcsec": abs(math.remainder(actual["longitude"] - expected["longitude_deg"], 360.0)) * 3600.0,
        "label_seconds": abs(math.fsum([*label_tt, -reduction["jd_tt"]])) * SECONDS_PER_DAY,
    }


@pytest.mark.requires_ephemeris
@pytest.mark.parametrize("body", tuple(REFERENCE))
def test_station_search_against_horizons(station_client, body, record_property):
    case = REFERENCE[body]
    start, end = case["start_jd_ut1"], case["end_jd_ut1"]
    step = 0.75 if body in ("Mercury", "Venus") else None
    request = dict(body=body, jd_start=start, jd_end=end, step_days=step)
    response = _post(station_client, "station_search", request).json()
    events = response["events"]
    assert [e["jd_ut"] for e in events] == sorted({e["jd_ut"] for e in events})
    truth = response["computation_truth"]
    assert truth["requested_step_days"] == step
    assert truth["search_timescale"] == "UT1"
    assert truth["station_detection_rule"] == "strict_signed_speed_sign_change"
    assert truth["no_result_reason"] is None
    assert truth["result_count"] == len(events) == len(case["station_cases"])
    assert (truth["search_start_jd_ut"], truth["search_end_jd_ut"]) == (start, end)
    _verify_reduction(truth["source_identity_at_search_start"], body)
    comparisons = [_compare_station(event, reference, body=body, start=start, end=end)
                   for event, reference in zip(events, case["station_cases"], strict=True)]
    _record(record_property, "station_search", f"{body}/authority",
            **{field: max(item[field] for item in comparisons) for field in comparisons[0]})


@pytest.mark.requires_ephemeris
@pytest.mark.parametrize("body", tuple(REFERENCE))
def test_next_station_against_horizons(station_client, body, record_property):
    case = REFERENCE[body]
    start = case["start_jd_ut1"]
    actual = _post(station_client, "station_next", {"body": body, "jd_start": start}).json()
    assert actual is not None
    measured = _compare_station(actual, case["station_cases"][0], body=body, start=start, end=start + 400)
    _record(record_property, "station_next", f"{body}/authority", **measured)


def _compare_state(client, body, case, *, small_body=False):
    if not small_body:
        _reference_fit(case, station=False)
    jd = tt_to_ut(case["tt"])
    result = _post(client, "station_state", {"body": body, "jd_ut": jd}).json()
    truth = result["computation_truth"]
    _verify_reduction(truth["reduction"], body, small_body=small_body)
    assert truth["reduction"]["jd_tt"] == pytest.approx(case["tt"], rel=0, abs=1e-9)
    assert (result["body"], result["jd_ut"]) == (body, jd)
    assert result["is_retrograde"] is (case["speed_deg_per_day"] < 0.0)
    assert truth["station_speed_threshold_deg_per_day"] == 0.0
    assert truth["retrograde_rule"] == "signed_longitude_speed_deg_per_day_below_zero"
    assert result["signed_longitude_speed_deg_per_day"] == truth["signed_longitude_speed_deg_per_day"]
    return abs(result["signed_longitude_speed_deg_per_day"] - case["speed_deg_per_day"])


@pytest.mark.requires_ephemeris
@pytest.mark.parametrize("body", tuple(REFERENCE))
def test_retrograde_state_against_horizons(station_client, body, record_property):
    differences = [_compare_state(station_client, body, case) for case in REFERENCE[body]["state_cases"]]
    _record(record_property, "station_state", f"{body}/authority", signed_speed_deg_per_day=max(differences))


@pytest.mark.requires_ephemeris(content_identity="DE441")
@pytest.mark.parametrize("body", tuple(ASTEROID_REFERENCE["bodies"]))
def test_station_routes_against_installed_catalog(
    asteroid_station_client, body, monkeypatch, record_property,
):
    design = ASTEROID_REFERENCE["bodies"][body]
    source = design["source"]
    client, reader = asteroid_station_client
    evaluate = reader.position_and_velocity_tdb_with_receipt
    kernel_evaluations = 0
    observed_source = None

    def observe_route(center, target, epoch_tdb, *, snapshot=None):
        nonlocal kernel_evaluations, observed_source
        state = evaluate(center, target, epoch_tdb, snapshot=snapshot)
        # The pool's leased evaluation reenters this method with its snapshot.
        # Count each consumed target state once, at that inner call.
        if snapshot is not None and target == source["target_naif"]:
            leg, = (leg for leg in state.legs if leg.target == target)
            assert leg.coverage_start_tdb <= epoch_tdb <= leg.coverage_end_tdb
            identity = leg.source
            observed_source = {
                "target_naif": leg.target,
                "label": identity.label,
                "catalog_id": identity.catalog_id,
                "catalog_version": identity.catalog_version,
                "manifest_sha256": identity.manifest_sha256,
                "sha256": identity.sha256,
                "spk_type": leg.data_type,
            }
            assert observed_source == source, (body, observed_source, source)
            kernel_evaluations += 1
        return state

    def record_route(surface, **residuals):
        nonlocal kernel_evaluations
        assert kernel_evaluations > 0, (body, surface)
        _record(record_property, surface, f"{body}/installed-catalog",
                kernel={"kernel_source": observed_source, "kernel_evaluations": kernel_evaluations},
                **residuals)
        kernel_evaluations = 0

    monkeypatch.setattr(reader, "position_and_velocity_tdb_with_receipt", observe_route)
    start, end = (tt_to_ut(ASTEROID_REFERENCE[key]) for key in ("start_tt", "end_tt"))
    expected = design["station_cases"]
    search = _post(client, "station_search", {"body": body, "jd_start": start, "jd_end": end}).json()
    truth = search["computation_truth"]
    assert truth["result_count"] == len(search["events"]) == len(expected)
    assert (truth["search_start_jd_ut"], truth["search_end_jd_ut"]) == (start, end)
    _verify_reduction(truth["source_identity_at_search_start"], body, small_body=True)
    comparison = {"body": body, "start": start, "end": end, "small_body": True}
    if expected:
        assert truth["no_result_reason"] is None
        observations = [_compare_station(actual, reference, **comparison)
                        for actual, reference in zip(search["events"], expected, strict=True)]
        record_route("station_search", **{key: max(row[key] for row in observations) for key in observations[0]})
    else:
        assert truth["no_result_reason"] == "no_station_in_search_window"
        record_route("station_search")

    # Match the frozen TT window while giving the API its UT1-day span.
    next_response = _post(client, "station_next", {"body": body, "jd_start": start, "max_days": end - start})
    if expected:
        record_route("station_next", **_compare_station(next_response.json(), expected[0], **comparison))
    else:
        assert next_response.json() is None
        assert next_response.headers["x-moira-station-no-result-reason"] == "no_station_in_search_window"
        record_route("station_next")

    differences = [_compare_state(client, body, case, small_body=True) for case in design["state_cases"]]
    record_route("station_state", signed_speed_deg_per_day=max(differences))


@pytest.mark.parametrize("body", ("Sun", "Moon"))
def test_nonretrograding_policy(station_client, body, record_property):
    start = 2460310.5
    search = _post(station_client, "station_search", {"body": body, "jd_start": start, "jd_end": start + 1}).json()
    expected = "body_has_no_retrograde_motion"
    assert search["events"] == []
    assert search["computation_truth"]["no_result_reason"] == expected
    assert search["computation_truth"]["source_identity_at_search_start"] is None
    next_result = _post(station_client, "station_next", {"body": body, "jd_start": start})
    assert next_result.json() is None
    assert next_result.headers["x-moira-station-no-result-reason"] == expected
    state = _post(station_client, "station_state", {"body": body, "jd_ut": start}).json()
    assert state["is_retrograde"] is False
    assert state["signed_longitude_speed_deg_per_day"] == 0.0
    assert state["computation_truth"]["reduction"] is None
    assert state["computation_truth"]["state_reason"] == expected
    for surface in STATION_SURFACES:
        _record(record_property, surface, f"{body}/policy")


@pytest.mark.requires_ephemeris
def test_station_search_controls(station_client, monkeypatch, record_property):
    body = "Venus"
    case = REFERENCE[body]
    start, end = case["start_jd_ut1"], case["end_jd_ut1"]
    # One coarse cell has direct motion at both ends and cannot witness the
    # two reference sign changes in its interior.
    result = _post(station_client, "station_search", {
        "body": body, "jd_start": start, "jd_end": end, "step_days": end-start,
    }).json()
    assert result["events"] == []
    assert result["computation_truth"]["no_result_reason"] == "no_station_in_search_window"
    assert result["computation_truth"]["effective_step_days"] == end-start
    limited = _post(station_client, "station_next", {"body": body, "jd_start": start, "max_days": 1, "step_days": 0.5})
    assert limited.json() is None
    assert limited.headers["x-moira-station-no-result-reason"] == "no_station_in_search_window"
    assert float(limited.headers["x-moira-station-search-end-jd-ut"]) == start+1
    assert float(limited.headers["x-moira-station-effective-step-days"]) == 0.5
    monkeypatch.setattr("moira.stations._speed", lambda *_args: 0.0)
    zero = _post(station_client, "station_state", {"body": body, "jd_ut": start}).json()
    assert zero["signed_longitude_speed_deg_per_day"] == 0.0
    assert zero["is_retrograde"] is False
    for surface in STATION_SURFACES:
        _record(record_property, surface, "controls")


@pytest.mark.parametrize(("surface", "payload"), (
    ("station_search", {"body": "Mercury", "jd_start": 2460311.5, "jd_end": 2460310.5}),
    ("station_search", {"body": "Mercury", "jd_start": 2460310.5, "jd_end": 2460311.5, "step_days": 0}),
    ("station_next", {"body": "Mercury", "jd_start": 2460310.5, "max_days": 0}),
    ("station_state", {"body": "Unknown", "jd_ut": 2460310.5}),
))
def test_station_routes_refuse_invalid_operands(station_client, surface, payload):
    response = station_client.post(STATION_SURFACES[surface].removeprefix("rest:POST:"), json=payload)
    assert response.status_code == 422


def test_station_serialization_preserves_a_utc_leap_second():
    j = 2457754.5 + (68.184 + 0.25) / SECONDS_PER_DAY
    event = StationEvent("Mercury", "direct", tt_to_ut(j), 12.0)
    payload = serialize_station_event(event)
    label = payload.datetime_utc
    assert label.startswith("2016-12-31T23:59:60.") and label.endswith("+00:00")
    assert float("0." + label.split(".")[1].split("+")[0]) == pytest.approx(0.25, abs=1e-4, rel=0)
    assert event.calendar_utc.is_leap_second


def test_historical_station_serialization_keeps_the_utc_proxy_date():
    epoch = float(sum(erfa.cal2jd(-1321, 7, 20)))
    event = StationEvent("Mercury", "direct", epoch, 12.0)
    assert serialize_station_event(event).datetime_utc == "-1321-07-20T00:00:00+00:00"

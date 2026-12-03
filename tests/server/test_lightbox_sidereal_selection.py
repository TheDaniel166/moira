"""Direct evidence through the three P0 Sidereal calculation entry points."""

from dataclasses import asdict
from itertools import product
import json
import math
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from moira import facade
from moira import sidereal
from moira import spk_reader, stars
from moira.julian import ut_to_tt
from moira_server.app import create_app
from moira_server.config import ServerConfig
from moira_server.dependencies import get_engine
from tests.support.lightbox_position_reference import record_position_evidence
from tests.support.lightbox_sidereal_reference import (
    EPOCHS,
    J2000,
    LIMITS_ARCSEC,
    MODERN_ANCHORS,
    NAMED_POLYNOMIALS,
    SELECTIONS,
    erfa_terms,
    expected_ayanamsa,
)


pytestmark = pytest.mark.loopback
_PYTHON = "ayanamsa_scalar"
_REST = "ayanamsa_rest"
_NAKSHATRA = "nakshatra_position"
_AYANAMSA = "/v1/sidereal/ayanamsa"
_NAK_ROUTE = "/v1/nakshatra/position"
_NAMES = (
    "Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra", "Punarvasu", "Pushya", "Ashlesha",
    "Magha", "Purva Phalguni", "Uttara Phalguni", "Hasta", "Chitra", "Swati", "Vishakha", "Anuradha",
    "Jyeshtha", "Mula", "Purva Ashadha", "Uttara Ashadha", "Shravana", "Dhanishtha", "Shatabhisha",
    "Purva Bhadrapada", "Uttara Bhadrapada", "Revati",
)
_LORDS = ("Ketu", "Venus", "Sun", "Moon", "Mars", "Rahu", "Jupiter", "Saturn", "Mercury")
_ASTRO_COM = json.loads(
    (Path(__file__).parents[1] / "fixtures/sidereal_swetest_reference.json").read_text(encoding="utf-8")
)


def _client(engine=None):
    app = create_app(ServerConfig(docs_enabled=False))
    app.dependency_overrides[get_engine] = lambda: engine
    return TestClient(app)


def _post(client, path, request):
    response = client.post(path, json=request)
    assert response.status_code == 200, (path, request, response.text)
    return response.json()


def _arcsec(actual, expected):
    return math.remainder(actual - expected, 360.0) * 3600.0


def _path(selection, mode):
    family = selection.family
    if family.startswith("star_") and mode == "true":
        return "live_star_anchor"
    if family.startswith("polar_"):
        return "live_star_polar_anchor"
    if family == "galactic":
        return None
    if family in ("graha", "libration", "trepidation"):
        path = {"graha": "grahalaghava_formula", "libration": "surya_siddhanta_libration",
                "trepidation": "suryadeva_trepidation"}[family]
    else:
        path = ("user_defined" if family == "user" else "polynomial") + "_reference_plus_precession_plus_drift"
    return path + ("_plus_nutation" if mode == "true" else "")


def _assert_truth(truth, jd_ut, jd_tt, selection, mode, expected, limit):
    assert truth["jd_ut"] == jd_ut
    clock = (truth["jd_tt"] - jd_tt) * 86400.0
    assert abs(clock) < 0.0001
    assert truth["input_timescale"] == "UT" and truth["computation_timescale"] == "TT"
    assert truth["requested_mode"] == mode
    assert truth["fallback_applied"] is False and truth["fallback_reason"] is None
    assert 0 <= truth["ayanamsa_deg"] < 360
    error = (truth["ayanamsa_unwrapped_deg"] - expected) * 3600
    assert abs(error) < limit, (selection.case, mode, error, limit)
    path = _path(selection, mode)
    if path:
        assert truth["effective_path"] == path
    else:
        coordinate = {"direct": "ecliptic", "polar": "polar", "node": "galactic_node"}[selection.operands[0]]
        assert truth["effective_path"] == f"fixed_icrs_{coordinate}_of_date"
    family = selection.family
    if (family.startswith("star_") and mode == "true") or family.startswith("polar_"):
        assert truth["anchor_star"] == selection.operands[0]
        assert truth["anchor_product"] == family.split("_")[-1]
        assert truth["anchor_target_sidereal_longitude_deg"] == selection.operands[1]
        assert truth["anchor_source_mode"]
    return error, clock


def _assert_nakshatra(position, index, pada, sidereal_longitude, atol_arcsec):
    assert position["nakshatra"] == _NAMES[index]
    assert position["nakshatra_index"] == index
    assert position["nakshatra_number"] == index + 1
    assert position["nakshatra_lord"] == _LORDS[index % 9]
    assert position["pada"] == pada
    truth = position["computation_truth"]
    assert truth["nakshatra_index"] == index and truth["pada"] == pada
    assert truth["taxonomy"] == "twenty_seven_equal_nakshatras"
    assert truth["sector_boundary_policy"] == "half_open_with_one_predecessor_ulp_recovery"
    assert truth["sector_start_longitude_deg"] == pytest.approx(index * 40 / 3, abs=1e-12, rel=0)
    assert truth["sector_end_longitude_deg"] == pytest.approx((index + 1) * 40 / 3, abs=1e-12, rel=0)
    assert truth["sidereal_longitude_deg"] == position["sidereal_longitude_deg"]
    assert 0 <= truth["normalized_tropical_longitude_deg"] < 360
    assert 0 <= position["sidereal_longitude_deg"] < 360
    residual = _arcsec(position["sidereal_longitude_deg"], sidereal_longitude)
    assert abs(residual) < atol_arcsec
    assert position["degrees_in"] + position["degrees_remaining"] == pytest.approx(40 / 3)
    return residual


@pytest.fixture
def sidereal_reader(monkeypatch, moira_engine):
    reader = moira_engine._reader
    assert reader is not None
    monkeypatch.setattr(spk_reader, "_reader", None)
    with spk_reader.use_reader_override(None):
        assert spk_reader.get_active_reader() is None
        yield reader


def test_lightbox_sidereal_catalogue_is_complete():
    names = {s.system for s in SELECTIONS if isinstance(s.system, str)}
    assert names == set(facade.Ayanamsa.ALL) and len(names) == 17
    typed = [s for s in SELECTIONS if not isinstance(s.system, (str, sidereal.UserDefinedAyanamsa))]
    assert len(typed) == len({s.system for s in typed}) == 35
    assert len(SELECTIONS) == len({s.case for s in SELECTIONS}) == 55
    from moira.galactic_ayanamsa import _PRESETS
    assert {s.request["ayanamsa_doctrine"]["preset"] for s in typed if s.family == "galactic"} == set(_PRESETS)


@pytest.mark.requires_ephemeris
def test_lightbox_ayanamsa_scalar_authority(sidereal_reader, moira_engine, record_property):
    for (epoch, jd_ut, graha_year), mode in product(EPOCHS, ("mean", "true")):
        jd_tt = ut_to_tt(jd_ut)
        for selection in SELECTIONS:
            expected, family = expected_ayanamsa(selection, jd_tt, graha_year, mode, sidereal_reader)
            limit = LIMITS_ARCSEC[family]
            with spk_reader.use_reader_override(sidereal_reader):
                value = facade.ayanamsa(jd_ut, selection.system, mode)
                truth = asdict(facade.ayanamsa_with_truth(jd_ut, selection.system, mode))
            assert moira_engine.ayanamsa(jd_ut, selection.system, mode) == value
            assert value == truth["ayanamsa_unwrapped_deg"]
            angle, clock = _assert_truth(truth, jd_ut, jd_tt, selection, mode, expected, limit)
            record_position_evidence(record_property, _PYTHON, f"{epoch}/{selection.case}/{mode}",
                                     {"angle_arcsec": angle, "clock_seconds": clock, "policy_mismatches": 0})


@pytest.mark.requires_ephemeris
def test_lightbox_sidereal_rest_authority(sidereal_reader, moira_engine, record_property):
    assert spk_reader._reader is None
    with _client(moira_engine) as client:
        for (epoch, jd_ut, graha_year), mode in product(EPOCHS, ("mean", "true")):
            jd_tt = ut_to_tt(jd_ut)
            for n, selection in enumerate(SELECTIONS):
                expected, family = expected_ayanamsa(selection, jd_tt, graha_year, mode, sidereal_reader)
                limit = LIMITS_ARCSEC[family]
                request = {"jd_ut": jd_ut, **selection.request}
                body = _post(client, _AYANAMSA, {**request, "mode": mode})
                truth = body["computation_truth"]
                angle, clock = _assert_truth(truth, jd_ut, jd_tt, selection, mode, expected, limit)
                assert body["jd_ut"] == jd_ut and body["mode"] == mode
                assert body["ayanamsa_system"] == truth["ayanamsa_system"] == body["doctrine"]["system"]
                assert body["ayanamsa_deg"] == truth["ayanamsa_deg"]
                assert abs(_arcsec(body["ayanamsa_deg"], expected)) < limit
                case = f"{epoch}/{selection.case}/{mode}"
                metrics = {"angle_arcsec": angle, "clock_seconds": clock, "policy_mismatches": 0}
                record_position_evidence(record_property, _REST, case, metrics)
                if mode == "true":
                    # Place these samples one degree inside varied quarters;
                    # derive tropical inputs from the independent offset.
                    index, offset = divmod(n % 108, 4)
                    sidereal_longitude = (4 * index + offset) * 10 / 3 + 1.0
                    tropical = sidereal_longitude + expected - (720 if n % 2 else 0)
                    result = _post(client, _NAK_ROUTE, {**request, "tropical_longitude_deg": tropical})
                    position = result["position"]
                    assert position["jd_ut"] == jd_ut and position["tropical_longitude_deg"] == tropical
                    assert result["provenance"]["ayanamsa_mode"] == "true"
                    assert position["computation_truth"]["ayanamsa"] == truth
                    sidereal_error = _assert_nakshatra(position, index, offset + 1, sidereal_longitude, limit)
                    record_position_evidence(record_property, _NAKSHATRA, case,
                                             {**metrics, "sidereal_arcsec": sidereal_error})


def test_lightbox_sidereal_swiss_corroboration(record_property):
    values = {_PYTHON: [[], []], _REST: [[], []]}
    with _client() as client:
        for epoch, mode in product(_ASTRO_COM["cases"], ("mean", "true")):
            for system, reference in epoch["systems"].items():
                if system not in NAMED_POLYNOMIALS and system not in MODERN_ANCHORS:
                    continue
                jd_ut = epoch["jd_ut"]
                expected = reference[mode]["ayanamsa_deg"]
                values[_PYTHON][int(system in MODERN_ANCHORS)].append(_arcsec(facade.ayanamsa(jd_ut, system, mode), expected))
                body = _post(client, _AYANAMSA, {"jd_ut": jd_ut, "ayanamsa_system": system, "mode": mode})
                values[_REST][int(system in MODERN_ANCHORS)].append(_arcsec(body["ayanamsa_deg"], expected))
    for surface, (polynomial, star_offsets) in values.items():
        assert len(polynomial) == 28 and len(star_offsets) == 20
        maxima = {"swiss_polynomial_arcsec": max(map(abs, polynomial)), "swiss_star_arcsec": max(map(abs, star_offsets))}
        assert maxima["swiss_polynomial_arcsec"] < 36
        assert maxima["swiss_star_arcsec"] < 126
        record_position_evidence(record_property, surface, "swetest-cross-model", maxima)


def test_lightbox_sidereal_fallback_and_refusal(monkeypatch, record_property):
    monkeypatch.setattr(spk_reader, "_reader", None)
    jd_ut = EPOCHS[1][1]
    tt = ut_to_tt(jd_ut)
    pa, dpsi, _, _ = erfa_terms(tt)
    system = "True Chitrapaksha"
    fallback = MODERN_ANCHORS[system]
    expected = fallback[-2] + pa + fallback[-1] * (tt - J2000) / 36525 + dpsi
    with _client() as client:
        for exception, reason in ((LookupError, "anchor_star_not_found"), (FileNotFoundError, "star_registry_unavailable")):
            with monkeypatch.context() as patch:
                def missing(*args, **kwargs):
                    raise exception("controlled unavailable anchor")
                patch.setattr(stars, "star_at", missing)
                error = _arcsec(facade.ayanamsa(jd_ut, system), expected)
                assert abs(error) < 0.001
                request = {"jd_ut": jd_ut, "ayanamsa_system": system}
                body = _post(client, _AYANAMSA, request)
                placement = _post(client, _NAK_ROUTE, {**request, "tropical_longitude_deg": expected + 20.5})
                truth = body["computation_truth"]
                assert placement["position"]["computation_truth"]["ayanamsa"] == truth
                assert truth["fallback_reason"] == reason and truth["fallback_applied"] is True
                assert truth["effective_path"].startswith("polynomial_fallback")
                for surface, angle in ((_PYTHON, error), (_REST, _arcsec(body["ayanamsa_deg"], expected)),
                                       (_NAKSHATRA, _assert_nakshatra(placement["position"], 1, 3, 20.5, 0.001))):
                    assert abs(angle) < 0.001
                    record_position_evidence(record_property, surface, reason,
                                             {"angle_arcsec": angle, "policy_mismatches": 0})

        with pytest.raises(spk_reader.MissingKernelError):
            facade.ayanamsa(jd_ut, fallback[0])
        with pytest.raises(ValueError, match="Unknown ayanamsa"):
            facade.ayanamsa(jd_ut, "unregistered")
        for invalid in (math.inf, math.nan):
            with pytest.raises(ValueError, match="finite"):
                facade.ayanamsa(invalid)
        with pytest.raises(ValueError, match="mode"):
            facade.ayanamsa(jd_ut, mode="unsupported")
        for path, fields in ((_AYANAMSA, {}), (_NAK_ROUTE, {"tropical_longitude_deg": 70.0})):
            payload = {**fields, "jd_ut": jd_ut}
            unavailable = client.post(path, json={**payload, "ayanamsa_system": fallback[0]})
            assert unavailable.status_code == 503 and unavailable.json()["error_code"] == "kernel_not_ready"
            _post(client, path, payload)
            refused = [
                {**payload, "jd_ut": "NaN"}, {**payload, "ayanamsa_system": "unregistered"},
                {**payload, "ayanamsa_system": system, "ayanamsa_doctrine": {"family": "suryadeva_trepidation"}},
                {**payload, "ayanamsa_doctrine": {"family": "polar_star", "source": "unregistered", "nakshatra": "chitra"}},
                {**payload, "ayanamsa_doctrine": {"family": "galactic_anchor", "preset": "unregistered"}},
                {**payload, "jd_ut": 2451545 + 51 * 36525, "ayanamsa_doctrine": {
                    "family": "galactic_anchor", "preset": "centre_sagittarius"}},
                {**payload, "mode": "unsupported"},
            ]
            if path == _NAK_ROUTE:
                refused.append({**payload, "tropical_longitude_deg": "Infinity"})
            for request in refused:
                response = client.post(path, json=request)
                assert response.status_code == 422, response.text
                assert response.json()["error_code"] == "validation_error"
        for surface in (_PYTHON, _REST, _NAKSHATRA):
            record_position_evidence(record_property, surface, "admission-policy", {"policy_mismatches": 0})


def test_lightbox_nakshatra_sectors_padas_and_zodiac_seam(monkeypatch, record_property):
    # Isolate the rational partition with a zero-valued caller-supplied anchor.
    # Actual clock and offset integration are covered by the full catalogue.
    monkeypatch.setattr(sidereal, "ut_to_tt", lambda jd: J2000)
    monkeypatch.setattr(sidereal, "nutation", lambda jd: (0.0, 0.0))
    common = {"jd_ut": J2000, "ayanamsa_doctrine": {"family": "user_defined", "reference_value_j2000": 0.0}}
    def check(client, longitude, quarter):
        index, pada0 = divmod(quarter % 108, 4)
        position = _post(client, _NAK_ROUTE, {**common, "tropical_longitude_deg": longitude})["position"]
        _assert_nakshatra(position, index, pada0 + 1, longitude % 360.0, 1e-7)

    with _client() as client:
        for quarter in range(1, 108):
            # Each division is the closest binary64 value of the rational k*10/3.
            boundary = quarter * 10 / 3
            check(client, boundary - 1e-7, quarter - 1)
            check(client, boundary, quarter)
            check(client, boundary + 1e-7, quarter)
            prior = math.nextafter(boundary, -math.inf)
            check(client, prior, quarter if quarter % 4 == 0 else quarter - 1)
        for longitude, quarter in ((0.0, 0), (360.0, 0), (-720.0, 0),
                                   (math.nextafter(360.0, 0), 107),
                                   (math.nextafter(0.0, -math.inf), 107)):
            check(client, longitude, quarter)
        for requested in (-math.ulp(0.0), 360.0, 720.0):
            body = _post(client, _AYANAMSA, {
                **common, "ayanamsa_doctrine": {"family": "user_defined", "reference_value_j2000": requested},
            })
            assert body["computation_truth"]["ayanamsa_unwrapped_deg"] == requested
            assert 0.0 <= body["ayanamsa_deg"] < 360.0
    record_position_evidence(record_property, _NAKSHATRA, "sector-pada-boundaries", {"policy_mismatches": 0})
    record_position_evidence(record_property, _REST, "half-open-output", {"policy_mismatches": 0})

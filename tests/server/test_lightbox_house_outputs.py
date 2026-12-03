"""Replay dated house cusps, policy decisions, and experimental polar figures."""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
import json
import math
from pathlib import Path
import re

from fastapi.testclient import TestClient
import pytest

import moira.houses as house_module
from moira._house_quality import strictly_ordered_cusp_cycle
from moira.facade import calculate_houses
from moira.houses import HousePolicy, classify_house_system
from moira.julian import datetime_from_jd, jd_from_datetime, utc_to_ut1
from moira.spk_reader import use_reader_override
from moira_server.app import create_app
from moira_server.dependencies import get_engine
from scripts.compare_swetest import (
    PASS_THRESHOLD,
    _angular_diff,
    _parse_iterations,
    build_iteration_index,
    equatorial_azimuthal_geometry,
    oracle_iteration_for_effective_system,
)


from tests.support.lightbox_house_reference import (
    HouseFrame,
    alcabitius,
    alova,
    equal_cusps,
    makransky,
    pullen,
    quadrant_thirds,
    savard,
    sripati,
)


_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "swe_t.exp"
_ROUTES = (("houses", "/v1/houses"), ("houses_reduction", "/v1/houses/reduction"))


@pytest.fixture
def client_with_engine(moira_engine):
    app = create_app()
    app.dependency_overrides[get_engine] = lambda: moira_engine
    return TestClient(app)


@pytest.fixture(scope="module")
def swiss_figures():
    frozen = _FIXTURE.read_text(encoding="utf-8", errors="replace")
    assert "swisseph-version: 2.10.02a" in frozen
    figures = _parse_iterations(frozen)
    assert len(figures) == 3888
    return figures


def _cusp_residual(actual, expected):
    return max(_angular_diff(cusp, reference) for cusp, reference in zip(actual, expected, strict=True))


@pytest.mark.parametrize("mode", ["normal", "python"])
def test_public_calculate_houses_against_frozen_swiss_corpus(swiss_figures, monkeypatch, record_property, mode):
    if mode == "python":
        monkeypatch.setattr(house_module, "_moira_native", None)
    indexed = build_iteration_index(swiss_figures)
    max_residuals = defaultdict(float)
    for figure in swiss_figures:
        system = figure["hsys"]
        got = calculate_houses(figure["jd_ut"], figure["lat"], figure["lon"], system)
        oracle = oracle_iteration_for_effective_system(got, figure, indexed)
        if system == "H" and figure["lat"] == 0 and not strictly_ordered_cusp_cycle(oracle["cusps"]):
            assert equatorial_azimuthal_geometry(got.cusps)
            continue
        residual = _cusp_residual(got.cusps, oracle["cusps"])
        assert residual < PASS_THRESHOLD, (mode, figure, residual)
        max_residuals[system] = max(max_residuals[system], residual)
    for system, largest in sorted(max_residuals.items()):
        record_property("lightbox_calculate_houses", json.dumps({
            "case": f"{mode}/{system}", "residuals": {"cusp_degrees": largest},
        }))


def _civil_datetime_for_ut1(jd_ut1):
    # The Swiss fixture passes UT1 directly. Solve for the civil instant accepted by REST.
    utc = jd_ut1
    for _ in range(3):
        utc += jd_ut1 - utc_to_ut1(utc)
    return datetime_from_jd(utc).isoformat()


@pytest.mark.loopback
@pytest.mark.requires_ephemeris
@pytest.mark.parametrize(("surface", "route"), _ROUTES)
def test_dated_house_http_output_against_frozen_swiss_cusps(
    client_with_engine, swiss_figures, record_property, surface, route,
):
    # Hold the dated geometry fixed where the Swiss corpus reports a direct figure.
    by_system = {}
    for figure in swiss_figures:
        if 20 <= figure["lat"] <= 60:
            by_system.setdefault(figure["hsys"], figure)
    for system, figure in sorted(by_system.items()):
        payload = {
            "dt": _civil_datetime_for_ut1(figure["jd_ut"]),
            "latitude": figure["lat"], "longitude": figure["lon"], "system": system,
        }
        response = client_with_engine.post(route, json=payload)
        assert response.status_code == 200, response.text
        body = response.json()
        if surface == "houses":
            result = body
            truth = body["computation_truth"]
        else:
            result, truth = body["result"], body["reduction"]
        assert truth["normalized_jd_ut"] == pytest.approx(figure["jd_ut"], abs=2e-9, rel=0)
        assert result["system"] == truth["requested_system"] == system
        assert result["effective_system"] == truth["effective_system"] == system
        assert result["fallback"] is truth["fallback"] is False
        assert truth["classification"]["family"] == result["classification_family"]
        assert truth["source_vessel"] == "HouseCusps"
        largest = _cusp_residual(result["cusps"], figure["cusps"])
        assert largest < PASS_THRESHOLD, (route, figure, largest)
        record_property(f"lightbox_{surface}", json.dumps({
            "case": system, "residuals": {"cusp_degrees": largest},
        }))


_GEOMETRY_LIMIT = 2e-6  # degrees, for a same-model geometric construction
_J2000 = 2451545.0
_EXPERIMENTAL = {"polar_fallback": "experimental_search"}
_STRICT_POLAR = {"polar_fallback": "raise"}
_UT1_POLAR_PROOF = Path(__file__).resolve().parents[2] / "wiki/03_validation/EXPERIMENTAL_POLAR_HOUSE_PROOF.md"


@dataclass(frozen=True)
class HouseWitness:
    name: str
    system: str
    jd_ut1: float
    latitude: float
    longitude: float
    cusps: tuple = ()
    limit: float = _GEOMETRY_LIMIT
    policy: dict = field(default_factory=dict)
    options: dict = field(default_factory=dict)
    effective_system: str | None = None
    reasons: tuple[str, ...] = ()
    error: str | None = None

    @property
    def resolved_system(self):
        return self.effective_system or self.system


def _longitude_for_armc(armc, latitude):
    greenwich = HouseFrame.dated(_J2000, latitude, 0).armc
    return math.remainder(armc - greenwich, 360)


def _dated_witness(name, system, armc, latitude, expected=None, *, shift=0.0, **kwargs):
    longitude = _longitude_for_armc(armc, latitude)
    frame = HouseFrame.dated(_J2000, latitude, longitude)
    cusps = tuple((cusp - shift) % 360 for cusp in expected(frame)) if expected else ()
    options = kwargs.pop("options", {})
    if shift:
        options = {**options, "ayanamsa_offset": shift}
    return HouseWitness(name, system, _J2000, latitude, longitude, cusps, options=options, **kwargs)


def _remaining_system_witnesses():
    # The dated standard routes accept caller anchors, and can resolve the
    # omitted anchors themselves from the serving ephemeris.
    horizons = json.loads((_FIXTURE.parent.parent / "evidence/lightbox/chart_horizons_reference.json")
                          .read_text(encoding="utf-8"))
    sun = horizons["scenarios"]["j2000-geocentric"]["body_samples"]["Sun"]["samples"][1]["longitude_deg"]
    for system, anchor in (("N", sun + 30), ("S", 30 * math.floor(sun / 30))):
        yield HouseWitness(f"{system}-implicit", system, utc_to_ut1(_J2000), 51.5, -10, equal_cusps(anchor),
                           limit=PASS_THRESHOLD)

    yield _dated_witness("N-explicit", "N", 45, -35, lambda _: equal_cusps(37), shift=24,
                         options={"sun_longitude": 7})
    # At 7° tropical with 24° offset, the first whole sector is 330° sidereal.
    yield _dated_witness("S-explicit", "S", 45, -35, lambda _: equal_cusps(354), shift=24,
                         options={"sun_longitude": 7})
    yield _dated_witness("S-boundary", "S", 45, -35, lambda _: equal_cusps(24), shift=24,
                         options={"sun_longitude": 24})
    yield _dated_witness("EM", "EM", 45, 51.5, lambda f: equal_cusps(f.angles()[3] + 90), shift=24)
    yield _dated_witness("CT", "CT", 123.456, -65,
                         lambda f: tuple(f.project_ra(ra) for ra in equal_cusps(f.right_ascension(f.rising()))))
    yield _dated_witness("Z", "Z", 123.456, 75,
                         lambda f: tuple(f.project_ra(ra) for ra in equal_cusps(f.armc + 90)), shift=24)
    yield _dated_witness("P5", "P5", 45, 48,
                         lambda f: tuple(cusp - 5 for cusp in quadrant_thirds(f.angles())), shift=24)
    yield _dated_witness("SP", "SP", 45, -42, lambda f: sripati(f)[0],
                         shift=24)
    for system in ("PSD", "PSR"):
        for suffix, armc, latitude in (("ordinary", 45, 48), ("narrow-pre", 245, 65),
                                       ("narrow-post", 295, 65), ("equal", 90, 40)):
            yield _dated_witness(f"{system}-{suffix}", system, armc, latitude, lambda f: pullen(f, system))
    for suffix, armc, latitude in (("low", 45, 35), ("north", 45, 70), ("south", 225, -80)):
        yield _dated_witness(f"AT-{suffix}", "AT", armc, latitude, lambda f: alova(f)[0])
    yield _dated_witness("AT-geographic-pole", "AT", 45, 90, lambda f: alova(f)[0])
    for suffix, latitude in (("north", 45), ("equator", 0), ("south", -45)):
        yield _dated_witness(f"SA-{suffix}", "SA", 0, latitude, savard)
    for suffix, armc, latitude in (("north", 12.37, 51.5), ("south", 30, -45)):
        yield _dated_witness(f"MS-{suffix}", "MS", armc, latitude, lambda f: makransky(f, -18.38),
                             options={"sun_declination": -18.38})
    yield _dated_witness("MS-equinox", "MS", 30, -45, lambda f: makransky(f, 0),
                         options={"sun_declination": 0})
    # Corrected table in Makransky, The Astrological Journal, June/July 2021.
    published = ((200, 23), (221, 28), (252, 13), (295, 52), (334, 44), (0, 38),
                 (20, 23), (46, 12), (77, 50), (115, 52), (150, 5), (176, 30))
    historical = jd_from_datetime(datetime.fromisoformat("1889-04-20T17:03:27+00:00"))
    yield HouseWitness("MS-published", "MS", historical, 48.25, 13 + 2 / 60,
                       tuple(degree + minute / 60 for degree, minute in published), limit=1.6 / 60)

    yield _dated_witness("AT-crossed", "AT", 236, 80, error="ordered cusp cycle")
    yield _dated_witness("SA-reversed", "SA", 270, 80, error="reverses the zodiacal cusp order")
    yield _dated_witness("SA-pole", "SA", 0, 90, error="non-polar")
    yield _dated_witness("MS-polar-day", "MS", 35, 70, options={"sun_declination": 23},
                         error="distinct solar rise and set")
    yield _dated_witness("MS-polar-night", "MS", 35, 70, options={"sun_declination": -23},
                         error="distinct solar rise and set")
    yield _dated_witness("P5-compressed", "P5", 255, 66.4, error="exceed 15")


def _polar_witnesses():
    source = _UT1_POLAR_PROOF.read_text(encoding="utf-8")
    for section in re.split(r"(?=^### Experiment )", source, flags=re.M)[1:]:
        name = section.split()[2]

        def operand(label):
            return re.search(rf"^- {label}: `([^`]+)`", section, re.M)[1]

        date = f"{operand('Date')}T{operand('Time').split()[0]}+00:00"
        jd = jd_from_datetime(datetime.fromisoformat(date))
        latitude = float(operand("Latitude"))
        # The register's numeric time feeds calculate_houses as UT1. P3 and K3
        # print 290° east, the same meridian as the public API's admitted −70°.
        longitude = math.remainder(float(operand("Longitude")), 360)
        system = operand("effective system")
        printed = tuple(float(value) for value in re.findall(r"\| H\d+ \| `([0-9.]+)` \|", section))
        assert len(printed) == 12
        if name == "A3":
            # The archived near-pole figure carries a shifted meridian. Witness
            # the current equatorial-arc construction without replacing the table.
            cusps = alcabitius(HouseFrame.dated(jd, latitude, longitude))
            assert _angular_diff(cusps[0], printed[0]) < _GEOMETRY_LIMIT
            assert 0.0032 < _angular_diff(cusps[9], printed[9]) < 0.0034
            assert _cusp_residual(cusps, printed) == _angular_diff(cusps[9], printed[9])
        else:
            cusps = printed
        yield HouseWitness(f"polar-{name}", system, jd, latitude, longitude, cusps, policy=_EXPERIMENTAL)
        if name in {"P1", "A1", "C1", "R1", "T1"}:
            yield HouseWitness(f"polar-default-{name}", system, jd, latitude, longitude, cusps)
            yield HouseWitness(f"polar-strict-{name}", system, jd, latitude, longitude, cusps, policy=_STRICT_POLAR)
    for system, armc, latitude in (("P", 0, 77), ("K", 0, 77), ("B", 0, 90), ("C", 250, 77),
                                   ("R", 250, 77), ("T", 250, 77)):
        yield _dated_witness(f"polar-refused-{system}", system, armc, latitude, policy=_EXPERIMENTAL,
                             error="experimental")


def _policy_witnesses(swiss_figures):
    placidus = next(row for row in swiss_figures if row["hsys"] == "P" and row["lat"] == 50)
    for name, system, reasons in (("normal-strict", "P", ()), ("unknown-default", "ZZTEST", ("unknown system code",))):
        policy = {"unknown_system": "raise", **_STRICT_POLAR} if system == "P" else {}
        yield HouseWitness(name, system, placidus["jd_ut"], placidus["lat"], placidus["lon"],
                           tuple(placidus["cusps"]), limit=PASS_THRESHOLD, policy=policy, effective_system="P",
                           reasons=reasons)
    yield _dated_witness("unknown-refused", "ZZTEST", 45, 48, policy={"unknown_system": "raise"},
                         error="unknown house system code")
    for system, armc, latitude, reason in (
        ("K", 95, 80, "produces invalid cusps"),
        ("ZZTEST", 0, 77, "has no unique ordered solution"),
        ("Y", 25, -80, "produced an unordered ecliptic cusp cycle"),
    ):
        reasons = ("unknown system code", reason) if system == "ZZTEST" else (reason,)
        for polar, target in (("fallback_to_porphyry", "O"), ("fallback_to_equal", "E"),
                              ("fallback_to_whole_sign", "W")):
            def expected(frame):
                if target == "O":
                    return quadrant_thirds(frame.angles())
                if target == "E":
                    return equal_cusps(frame.rising())
                return equal_cusps(24 + 30 * math.floor(((frame.rising() - 24) % 360) / 30))
            yield _dated_witness(f"policy-{system}-{target}", system, armc, latitude, expected,
                                 shift=24 if target == "W" else 0, policy={"polar_fallback": polar},
                                 effective_system=target, reasons=reasons)

        yield _dated_witness(f"policy-{system}-raise", system, armc, latitude, policy=_STRICT_POLAR,
                             error="policy is RAISE")
    yield _dated_witness("policy-Y-experimental", "Y", 25, -80, policy=_EXPERIMENTAL,
                         error="experimental search for 'Y'")
    yield _dated_witness("policy-Y-degenerate", "Y", 0, 90, error="configured 'O' fallback also failed")


def _record_witness(record_property, surface, case, residuals):
    record_property(f"lightbox_{surface}", json.dumps({"case": case, "residuals": residuals}))


def _compare_witness(result, witness):
    largest = _cusp_residual(result["cusps"], witness.cusps)
    assert largest < witness.limit, (witness.name, largest)
    offset = witness.options.get("ayanamsa_offset", 0)
    frame = HouseFrame.dated(witness.jd_ut1, witness.latitude, witness.longitude)
    assert _angular_diff(result["armc"], frame.armc) < _GEOMETRY_LIMIT
    assert result["system"] == witness.system
    assert result["effective_system"] == witness.resolved_system
    assert result["fallback"] is (witness.resolved_system != witness.system)
    if witness.reasons:
        assert all(reason in result["fallback_reason"] for reason in witness.reasons)
    else:
        assert result["fallback_reason"] is None
    expected_policy = {"unknown_system": "fallback_to_placidus", "polar_fallback": "fallback_to_porphyry",
                       **witness.policy}
    assert result["policy"] == expected_policy
    geometry = result["boundary_geometry"]
    assert geometry["zodiac_offset_deg"] == offset
    assert geometry["observer_latitude_deg"] == witness.latitude
    assert geometry["effective_system"] == witness.resolved_system
    complete = witness.resolved_system in {"AT", "B", "C", "H", "K", "MS", "P", "R", "SA", "T"}
    if complete:
        assert geometry["availability"] == "complete", witness.name
        assert geometry["reason"] is None
        assert [boundary["house"] for boundary in geometry["boundaries"]] == list(range(1, 13))
        for cusp, boundary in zip(result["cusps"], geometry["boundaries"], strict=True):
            assert _angular_diff(cusp, boundary["cusp_longitude"]) < 1e-10
            longitude = math.radians(cusp + offset)
            tilt = frame.epsilon
            direction = (math.cos(longitude), math.sin(longitude) * math.cos(tilt),
                         math.sin(longitude) * math.sin(tilt))
            dot = math.fsum(left * right for left, right in zip(direction, boundary["anchor_direction"], strict=True))
            assert dot == pytest.approx(1, abs=2e-13, rel=0)
            normal = boundary["plane_normal"]
            if normal is not None:
                incidence = math.fsum(left * right for left, right in zip(normal, direction, strict=True))
                assert abs(incidence) < 1e-8
    else:
        assert geometry["availability"] == "cusp_intersections_only", witness.name
        assert not geometry["boundaries"] and geometry["reason"]
    if witness.system == "SP":
        _, centers = sripati(frame)
        expected_centers = tuple((center - offset) % 360 for center in centers)
        assert _cusp_residual(result["house_centers"], expected_centers) < _GEOMETRY_LIMIT
    if witness.system == "AT":
        _, latitude = alova(frame)
        assert result["effective_latitude"] == pytest.approx(latitude, abs=_GEOMETRY_LIMIT, rel=0)
        assert result["astronomical_asc_defined"] is (abs(witness.latitude) < 90)
    return largest


def _python_figure(witness, reader):
    with use_reader_override(reader):
        figure = calculate_houses(witness.jd_ut1, witness.latitude, witness.longitude, witness.system,
                                  policy=HousePolicy(**witness.policy) if witness.policy else None,
                                  include_boundary_geometry=True, **witness.options)
    geometry = figure.boundary_geometry
    result = {key: getattr(figure, key) for key in (
        "cusps", "armc", "system", "effective_system", "fallback", "fallback_reason",
        "house_centers", "effective_latitude", "astronomical_asc_defined",
    )}
    result["boundary_geometry"] = {key: getattr(geometry, key)
                                   for key in ("zodiac_offset_deg", "observer_latitude_deg", "boundaries", "effective_system", "availability", "reason")}
    result["boundary_geometry"]["boundaries"] = [
        {key: getattr(boundary, key) for key in ("house", "cusp_longitude", "anchor_direction", "plane_normal")}
        for boundary in geometry.boundaries
    ]
    result["policy"] = {"unknown_system": figure.policy.unknown_system, "polar_fallback": figure.policy.polar_fallback}
    assert figure.classification == classify_house_system(witness.resolved_system)
    return result


@pytest.mark.requires_ephemeris
@pytest.mark.parametrize("mode", ["normal", "python"])
def test_remaining_dated_house_modes(swiss_figures, moira_engine, monkeypatch, record_property, mode):
    if mode == "python":
        monkeypatch.setattr(house_module, "_moira_native", None)
    for witness in (*_remaining_system_witnesses(), *_polar_witnesses(), *_policy_witnesses(swiss_figures)):
        if witness.error:
            with pytest.raises(ValueError, match=witness.error):
                _python_figure(witness, moira_engine._reader)
            residuals = {"policy_mismatches": 0}
        else:
            residuals = {"cusp_degrees": _compare_witness(_python_figure(witness, moira_engine._reader), witness)}
        _record_witness(record_property, "calculate_houses", f"{mode}/{witness.name}", residuals)


def _route_house_payload(witness):
    payload = {"dt": _civil_datetime_for_ut1(witness.jd_ut1), "latitude": witness.latitude,
               "longitude": witness.longitude, "system": witness.system,
               "include_boundary_geometry": True, **witness.options}
    if witness.policy:
        payload["policy"] = witness.policy
    return payload


@pytest.mark.loopback
@pytest.mark.requires_ephemeris
@pytest.mark.parametrize(("surface", "route"), _ROUTES)
def test_remaining_dated_house_http_modes(client_with_engine, swiss_figures, record_property, surface, route):
    for witness in (*_remaining_system_witnesses(), *_polar_witnesses(), *_policy_witnesses(swiss_figures)):
        response = client_with_engine.post(route, json=_route_house_payload(witness))
        if witness.error:
            assert response.status_code == 422, (witness.name, response.text)
            assert re.search(witness.error, response.text), (witness.name, response.text)
            residuals = {"policy_mismatches": 0}
        else:
            assert response.status_code == 200, (witness.name, response.text)
            body = response.json()
            result, truth = (body, body["computation_truth"]) if surface == "houses" else (body["result"], body["reduction"])
            assert truth["source_vessel"] == "HouseCusps"
            assert truth["normalized_jd_ut"] == pytest.approx(witness.jd_ut1, abs=2e-9, rel=0)
            assert truth["requested_system"] == witness.system
            for name in ("effective_system", "fallback", "fallback_reason"):
                assert truth[name] == result[name]
            assert truth["applied_policy"] == result["policy"]
            assert truth["requested_policy"] == (result["policy"] if witness.policy else None)
            classification = classify_house_system(witness.resolved_system)
            assert truth["classification"] == {
                "family": classification.family.value,
                "cusp_basis": classification.cusp_basis.value,
                "latitude_sensitive": classification.latitude_sensitive,
                "polar_capable": classification.polar_capable,
            }
            residuals = {"cusp_degrees": _compare_witness(result, witness)}
        _record_witness(record_property, surface, witness.name, residuals)

    base = {"dt": "2000-01-01T12:00:00+00:00", "latitude": 45, "longitude": 0}
    for name, overrides, reason in (
        ("time-unknown", {"time_unknown": True}, "unknown birth times"),
        ("naive-datetime", {"dt": "2000-01-01T12:00:00"}, "timezone-aware"),
        ("blank-system", {"system": "  "}, "house system must be non-empty"),
    ):
        response = client_with_engine.post(route, json={**base, **overrides})
        assert response.status_code == 422 and reason in response.text, response.text
        _record_witness(record_property, surface, name, {"policy_mismatches": 0})

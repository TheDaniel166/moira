"""Replay dated house cusps against the frozen Swiss Ephemeris corpus."""

from collections import defaultdict
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

import moira.houses as house_module
from moira._house_quality import strictly_ordered_cusp_cycle
from moira.facade import calculate_houses
from moira.julian import datetime_from_jd, utc_to_ut1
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

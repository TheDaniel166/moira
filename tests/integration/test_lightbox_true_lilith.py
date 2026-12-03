"""Authority-backed state, frame, and signed rate evidence for public True Lilith."""

import hashlib
import json
import math
import os
from pathlib import Path

import erfa
import numpy as np
import pytest

from moira.facade import true_lilith, true_lilith_with_truth
from moira.spk_reader import MissingKernelError, SpkReader, use_reader_override


_REFERENCE = json.loads(
    (Path(__file__).resolve().parents[1] / "evidence" / "lightbox" / "lilith_state_reference.json")
    .read_text(encoding="utf-8"),
)
_HALF_SPAN_DAYS = 0.002


def _authority_longitude(state, mu):
    r = np.asarray(state["position_km"])
    v = np.asarray(state["velocity_km_s"])
    # Expand v × (r × v) by the vector triple-product identity.
    apogee = r / np.linalg.norm(r) - ((v @ v) * r - (r @ v) * v) / mu
    tt = (2451545.0, state["jd_tt"] - 2451545.0)
    x, y, z = erfa.pnm06a(*tt) @ apogee
    _, deps = erfa.nut06a(*tt)
    epsilon = erfa.obl06(*tt) + deps
    return math.degrees(math.atan2(y * math.cos(epsilon) + z * math.sin(epsilon), x)) % 360


def _compare_corpus(case, reader, record_property):
    name, ut = case["case"], case["jd_ut1"]
    model = "inpop19a" if name.startswith("inpop19a") else "de441"
    reference = _REFERENCE[model]["source"]
    mu = reference["earth_moon_gm_km3_s2"]
    before, at, after = case["samples"]
    wrapped = true_lilith_with_truth(ut, reader=reader)
    result = true_lilith(ut, reader=reader)
    assert result == wrapped.result
    with use_reader_override(reader):
        assert true_lilith(ut) == result
    assert result.name == "True Lilith"
    assert 0 <= result.longitude < 360
    assert wrapped.truth.planetary_ephemeris == reference["ephemeris"]
    assert wrapped.truth.center == "Earth_geocenter"
    assert wrapped.truth.speed_sample_half_span_days == _HALF_SPAN_DAYS
    assert wrapped.truth.jd_ut1 == ut
    assert wrapped.truth.jd_tt == pytest.approx(at["jd_tt"], abs=2e-9, rel=0)
    assert wrapped.truth.jd_tdb == pytest.approx(at["jd_tdb"], abs=2e-9, rel=0)
    if model == "inpop19a":
        assert wrapped.truth.gravitational_parameter_km3_s2 == mu
        assert wrapped.truth.gravitational_parameter_source == "INPOP19a_BODY3_GM"
    else:
        assert abs(wrapped.truth.gravitational_parameter_km3_s2 - mu) < 0.0005
        assert wrapped.truth.gravitational_parameter_source == "DE441_Earth_plus_Moon_GM_constants"
    longitude = _authority_longitude(at, mu)
    earlier = _authority_longitude(before, mu)
    later = _authority_longitude(after, mu)
    if name == "rate-wrap":
        assert abs(later - earlier) > 350
    rate = math.remainder(later - earlier, 360) / (2 * _HALF_SPAN_DAYS)
    longitude_error = abs(math.remainder(result.longitude - longitude, 360)) * 3600
    rate_error = abs(result.speed - rate)
    assert longitude_error < 0.01, (name, longitude_error)
    assert rate_error < 0.000002, (name, rate_error)
    record_property("lightbox_true_lilith", json.dumps({
        "case": name, "residuals": {"longitude_arcsec": longitude_error, "speed_deg_per_day": rate_error},
    }))


@pytest.mark.requires_ephemeris
@pytest.mark.parametrize("case", _REFERENCE["de441"]["cases"], ids=lambda case: case["case"])
def test_true_lilith_against_horizons(reader, case, record_property):
    _compare_corpus(case, reader, record_property)


@pytest.mark.parametrize("case", _REFERENCE["inpop19a"]["cases"], ids=lambda case: case["case"])
def test_true_lilith_against_inpop19a_cspice(case, record_property):
    bsp = os.environ.get("MOIRA_INPOP19A_SHORT_BSP")
    if not bsp:
        pytest.skip("Set MOIRA_INPOP19A_SHORT_BSP to the official short IMCCE release")
    path = Path(bsp)
    with path.open("rb") as raw:
        assert hashlib.file_digest(raw, "sha256").hexdigest() == _REFERENCE["inpop19a"]["source"]["bsp_sha256"]
    with SpkReader(path) as reader:
        _compare_corpus(case, reader, record_property)


def test_true_lilith_requires_a_reader(monkeypatch):
    monkeypatch.setattr("moira.nodes.get_active_reader", lambda: None)
    with pytest.raises(MissingKernelError):
        true_lilith(2451545.0)

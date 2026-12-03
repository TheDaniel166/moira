"""Replay relative positions against independently obtained geometric vectors."""

import hashlib
import math
import os
from pathlib import Path

import pytest

from moira.facade import planet_relative_to, planet_relative_to_with_truth
from moira.spk_reader import SpkReader, use_reader_override
from tests.support.lightbox_position_reference import (
    POSITION_REFERENCE,
    direction_error_arcsec,
    ecliptic_from_jpl_vector,
    record_position_evidence,
)


def _relative_witness(case, reader, record_property, source):
    target, center, ut = case["body"], case["center"], case["jd_ut1"]
    closed = planet_relative_to(target, center, ut, reader=reader)
    wrapped = planet_relative_to_with_truth(target, center, ut, reader=reader)
    with use_reader_override(reader):
        assert planet_relative_to(target, center, ut) == closed
    assert wrapped.result == closed and closed.name == target
    truth = wrapped.truth
    assert truth.body == target and truth.center_body == center
    assert truth.planetary_ephemeris == source
    assert truth.jd_ut1 == ut
    assert truth.speed_sample_half_span_days == 0.5
    assert truth.light_time_applied is False and truth.aberration_applied is False
    before, sample, after = case["samples"]
    assert truth.jd_tt == pytest.approx(sample["jd_tt"], abs=2e-9, rel=0)
    assert truth.jd_tdb == pytest.approx(sample["jd_tdb"], abs=2e-9, rel=0)
    lon, lat, distance = ecliptic_from_jpl_vector(sample)
    start = ecliptic_from_jpl_vector(before)[0]
    end = ecliptic_from_jpl_vector(after)[0]
    if case["case"] == "mercury-sun-wrap":
        assert abs(end - start) > 350
    rate = math.remainder(end - start, 360)
    assert closed.retrograde is (rate < 0)

    residuals = {
        "direction_arcsec": direction_error_arcsec(closed.longitude, closed.latitude, lon, lat),
        "distance_km": closed.distance - distance,
        "speed_deg_per_day": closed.speed - rate,
    }
    assert abs(residuals["direction_arcsec"]) < 0.001, residuals
    assert abs(residuals["distance_km"]) < 0.02, residuals
    assert abs(residuals["speed_deg_per_day"]) < 2e-6, residuals
    record_position_evidence(record_property, "planet_relative_to", case["case"], residuals)


@pytest.mark.requires_ephemeris
@pytest.mark.parametrize("case", POSITION_REFERENCE["relative_de441"], ids=lambda case: case["case"])
def test_relative_planet_against_horizons(case, reader, record_property):
    _relative_witness(case, reader, record_property, "DE441")


@pytest.fixture(scope="module")
def inpop_position_reader():
    filename = os.environ.get("MOIRA_INPOP19A_SHORT_BSP")
    if not filename:
        pytest.skip("Set MOIRA_INPOP19A_SHORT_BSP to the official short IMCCE release")
    filename = Path(filename)
    with filename.open("rb") as data:
        digest = hashlib.file_digest(data, "sha256").hexdigest()
    assert digest == POSITION_REFERENCE["relative_inpop19a"]["bsp_sha256"]
    with SpkReader(filename) as reader:
        yield reader


@pytest.mark.parametrize("case", POSITION_REFERENCE["relative_inpop19a"]["cases"], ids=lambda case: case["case"])
def test_relative_planet_against_cspice_inpop(case, inpop_position_reader, record_property):
    _relative_witness(case, inpop_position_reader, record_property, "INPOP19a")


@pytest.mark.requires_ephemeris
@pytest.mark.parametrize(("case", "target", "center", "error"), [
    ("same-body", "Mars", "Mars", ValueError),
    ("unadmitted-target", "Not a planet", "Earth", KeyError),
    ("unadmitted-center", "Venus", "Not a center", KeyError),
])
def test_relative_planet_refuses_undefined_vectors(case, target, center, error, reader, record_property):
    with pytest.raises(error):
        planet_relative_to(target, center, 2451545.0, reader=reader)
    record_position_evidence(record_property, "planet_relative_to", case, {"policy_mismatches": 0})

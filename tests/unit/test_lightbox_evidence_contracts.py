"""Validation tests for replayable Light Box evidence contracts."""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path
import sys
from typing import Any

import pytest


REPO_ROOT = Path(__file__).parents[2]
SCRIPT = REPO_ROOT / "scripts" / "replay_lightbox_receipts.py"
R1B_RELATIONSHIP_SURFACES = {
    "rest:POST:/v1/aspects/from-longitudes",
    "rest:POST:/v1/aspects/motion-witness",
    "rest:POST:/v1/composite/chart",
    "rest:POST:/v1/composite/transits",
    "rest:POST:/v1/davison/chart",
    "rest:POST:/v1/davison/transits",
    "rest:POST:/v1/synastry/overlay",
    "rest:POST:/v1/synastry/overlays",
}
R1C_RELATIONSHIP_SURFACES = {
    "rest:POST:/v1/midpoints/calculate",
    "rest:POST:/v1/midpoints/pictures",
    "rest:POST:/v1/midpoints/weighting",
    "rest:POST:/v1/patterns/find",
    "rest:POST:/v1/synastry/aspects",
    "rest:POST:/v1/synastry/contacts",
}
R2A_CHART_WHEEL_SURFACES = {
    "rest:POST:/v1/website/chart-wheel/packet",
}
R2B_TIME_SURFACES = {
    f"python:moira.facade:{name}"
    for name in (
        "jd_from_datetime",
        "jd_from_datetime_with_truth",
        "datetime_from_jd",
        "datetime_from_jd_with_truth",
        "delta_t_from_jd",
        "delta_t_from_jd_with_truth",
        "utc_to_ut1",
        "utc_to_ut1_with_truth",
        "utc_to_tt",
        "utc_to_tt_with_truth",
        "local_sidereal_time",
        "local_sidereal_time_with_truth",
    )
}
R2B_FRAME_SURFACES = {
    f"python:moira.facade:{name}"
    for name in (
        "ecliptic_to_equatorial",
        "ecliptic_to_equatorial_with_truth",
        "equatorial_to_horizontal",
        "equatorial_to_horizontal_with_truth",
        "true_obliquity",
        "true_obliquity_with_truth",
    )
}
R2B_KERNEL_SURFACES = {
    f"python:moira.facade:{name}"
    for name in (
        "planet_relative_to",
        "planet_relative_to_with_truth",
        "true_lilith",
        "true_lilith_with_truth",
    )
}
R3B_SOLAR_CONDITION_SURFACES = {
    "rest:POST:/v1/solar-condition/instant",
    "rest:POST:/v1/solar-condition/events",
}
R3C_STATION_SURFACES = {
    "rest:POST:/v1/stations/search",
    "rest:POST:/v1/stations/next",
    "rest:POST:/v1/stations/is-retrograde",
}
R3D_VOID_OF_COURSE_SURFACES = {
    "rest:POST:/v1/void-of-course/window",
    "rest:POST:/v1/void-of-course/next",
    "rest:POST:/v1/void-of-course/is-active",
    "rest:POST:/v1/void-of-course/range",
}
R2A_CORE_REST_SURFACES = {
    "rest:POST:/v1/chart",
    "rest:POST:/v1/houses",
    "rest:POST:/v1/positions/planet",
    "rest:POST:/v1/positions/sky",
}
R2C_SIDEREAL_PYTHON_SURFACES = {
    f"python:moira.facade:{name}"
    for name in (
        "all_nakshatras_at",
        "all_nakshatras_at_with_truth",
        "ayanamsa",
        "ayanamsa_with_truth",
        "nakshatra_of",
        "nakshatra_of_with_truth",
        "sidereal_to_tropical",
        "sidereal_to_tropical_with_truth",
        "tropical_to_sidereal",
        "tropical_to_sidereal_with_truth",
    )
}
R2C_SIDEREAL_REST_SURFACES = {
    "rest:POST:/v1/nakshatra/bulk",
    "rest:POST:/v1/nakshatra/position",
    "rest:POST:/v1/sidereal/ayanamsa",
    "rest:POST:/v1/sidereal/convert",
}
R3A_CHART_SHAPE_SURFACES = {
    "python:moira.facade:classify_chart_shape",
    "python:moira.facade:classify_chart_shape_with_truth",
    "rest:POST:/v1/chart-shape/classify",
}


def _module():
    spec = importlib.util.spec_from_file_location("replay_lightbox_receipts", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_contracts_are_unique_and_cover_every_structural_admission() -> None:
    replay = _module()
    contracts, inventory = replay.load_contracts()
    contract_surfaces = {
        surface_id
        for contract in contracts["contracts"]
        for surface_id in contract["surface_ids"]
    }
    admissions = replay._load(
        REPO_ROOT / "wiki" / "03_validation" / "LIGHT_BOX_CONFORMANCE_ADMISSIONS.json"
    )
    admitted = {row["surface_id"] for row in admissions["entries"]}
    assert contract_surfaces == admitted
    assert inventory["surface_fingerprint_sha256"]


def test_passed_count_uses_terminal_pytest_summary() -> None:
    replay = _module()
    assert replay._passed_count(".... 4 passed in 1.00s") == 4
    assert replay._passed_count("1 passed\nthen 7 passed in 2.00s") == 7
    assert replay._passed_count("............... [100%]\npolicy receipt") == 15
    assert replay._passed_count("2 failed") == 0
    wrapped = "." * 72 + " [ 67%]\n" + "." * 35 + " [100%]\npolicy receipt"
    assert replay._passed_count(wrapped) == 107
    assert replay._passed_count("." * 72 + " [ 67%]\n..F [100%]") == 0
    assert replay._passed_count("." * 72 + " [ 67%]\ninterrupted") == 0


@pytest.mark.parametrize("direction", ["forward", "inverse"])
def test_calendar_measurement_requires_complete_in_tolerance_backend_corpora(direction: str) -> None:
    replay = _module()
    cases = getattr(replay, f"CALENDAR_{direction.upper()}_CASES")
    summarize = getattr(replay, f"calendar_{direction}_residual_measurement")
    samples = [
        {"case": case, "backend": backend, "residual_seconds": 0.0, "pyerfa_version": "test"}
        for case in cases for backend in replay.CALENDAR_BACKENDS
    ]
    measurement = summarize(samples)
    assert measurement["surface_id"] == getattr(replay, f"CALENDAR_{direction.upper()}_SURFACE_ID")
    assert summarize(measurement["samples"]) == measurement
    with pytest.raises(replay.ReceiptReplayError, match="every reviewed case and backend"):
        summarize(samples[:-1])
    with pytest.raises(replay.ReceiptReplayError, match="duplicate or unexpected"):
        summarize([samples[1], *samples[1:]])
    samples[0]["residual_seconds"] = measurement["tolerance_seconds"]
    with pytest.raises(replay.ReceiptReplayError, match="strict tolerance"):
        summarize(samples)


def test_chart_shape_receipt_requires_complete_geometry_and_zero_decision_mismatches() -> None:
    replay = _module()
    samples = [
        {"case": case, "residuals": {"angular_degrees": 0.0, "decision_mismatches": 0}}
        for case in replay.CHART_SHAPE_CASES
    ]
    evidence = replay.chart_batch_residual_measurement(samples, surface="chart_shape")
    assert evidence["surface_id"] == "rest:POST:/v1/chart-shape/classify"
    with pytest.raises(replay.ReceiptReplayError, match="every reviewed case"):
        replay.chart_batch_residual_measurement(samples[:-1], surface="chart_shape")
    samples[0]["residuals"]["decision_mismatches"] = 0.5
    with pytest.raises(replay.ReceiptReplayError, match="zero decision_mismatches"):
        replay.chart_batch_residual_measurement(samples, surface="chart_shape")


def test_verified_conjunction_receipt_requires_both_modes_and_all_reference_fields() -> None:
    replay = _module()
    surface = "conjunctions_in_range_with_truth"
    cases = replay.phenomena_case_limits(surface)
    samples = [
        {"case": name, "residuals": dict.fromkeys(limits, 0)}
        for name, limits in cases.items()
    ]
    evidence = replay.phenomena_residual_measurement(samples, surface=surface)
    assert {row["case"].split("/")[0] for row in evidence["samples"]} == {"geocentric", "verified"}
    assert evidence["reference_sha256"] == replay._sha(replay.phenomena_reference())
    with pytest.raises(replay.ReceiptReplayError, match="every reviewed case"):
        replay.phenomena_residual_measurement(samples[:-1], surface=surface)
    samples[-1]["residuals"]["event_mismatches"] = 1
    with pytest.raises(replay.ReceiptReplayError, match="zero event_mismatches"):
        replay.phenomena_residual_measurement(samples, surface=surface)
    samples[-1]["residuals"]["event_mismatches"] = 0
    samples[-1]["residuals"]["epoch_seconds"] = cases[samples[-1]["case"]]["epoch_seconds"]
    with pytest.raises(replay.ReceiptReplayError, match="epoch_seconds exceeds its strict tolerance"):
        replay.phenomena_residual_measurement(samples, surface=surface)


@pytest.fixture
def time_scale_samples():
    replay = _module()

    def samples_for(surface):
        reference = replay.time_scale_reference_cases(surface)
        return [
            {"case": case, **reference[case], "residual_seconds": 0.0, "pyerfa_version": "test"}
            for case in replay.TIME_SCALE_CASES[surface]
        ]

    return replay, samples_for


def test_time_scale_measurements_require_direct_surface_coverage(time_scale_samples) -> None:
    replay, samples_for = time_scale_samples
    surface = "utc_to_ut1"
    samples = samples_for(surface)
    result = replay.time_scale_residual_measurement(samples, surface=surface)
    assert result["surface_id"] == "python:moira.facade:utc_to_ut1"
    with pytest.raises(replay.ReceiptReplayError, match="every reviewed time-scale case"):
        replay.time_scale_residual_measurement(samples, surface="utc_to_tt")
    with pytest.raises(replay.ReceiptReplayError, match="duplicate or unexpected"):
        replay.time_scale_residual_measurement([samples[1], *samples[1:]], surface=surface)
    samples[0]["jd_input"] = float("inf")
    with pytest.raises(replay.ReceiptReplayError, match="invalid time-scale residual jd_input"):
        replay.time_scale_residual_measurement(samples, surface=surface)


@pytest.mark.parametrize("surface", ["utc_to_tt", "utc_to_ut1", "delta_t_from_jd"])
@pytest.mark.parametrize("field", ["jd_input", "reference_offset_seconds"])
def test_time_scale_receipt_rejects_single_operand_substitution(time_scale_samples, surface, field) -> None:
    replay, samples_for = time_scale_samples
    samples = samples_for(surface)
    assert replay.time_scale_residual_measurement(samples, surface=surface)["samples"] == samples

    # Even substituting the adjacent binary64 value fails with the original
    # case label, an in-tolerance residual and the other operand intact.
    samples[0][field] = math.nextafter(samples[0][field], math.inf)
    with pytest.raises(replay.ReceiptReplayError, match=rf"{field} differs from the reviewed time-scale case"):
        replay.time_scale_residual_measurement(samples, surface=surface)


def test_time_scale_receipt_rejects_operand_pair_from_another_reviewed_case(time_scale_samples) -> None:
    replay, samples_for = time_scale_samples
    surface = "delta_t_from_jd"
    samples = samples_for(surface)
    samples[0] = {**samples[1], "case": samples[0]["case"]}
    with pytest.raises(replay.ReceiptReplayError, match="jd_input differs from the reviewed time-scale case"):
        replay.time_scale_residual_measurement(samples, surface=surface)


@pytest.mark.parametrize(
    ("change", "error"),
    [
        ("missing", "every reviewed case and epoch"),
        ("duplicate", "duplicate or unexpected case"),
        ("at_tolerance", "exceeds its strict tolerance"),
        ("nonfinite", "invalid sidereal residual sample residual_arcsec"),
    ],
)
def test_sidereal_measurement_requires_a_complete_in_tolerance_corpus(change: str, error: str) -> None:
    replay = _module()
    samples = [
        {"mode": mode, "tt_source": tt, "corrections": corrections,
         "jd_ut1": jd, "jd_tt": jd + (replay.SIDEREAL_EXPLICIT_TT_OFFSET_DAYS if tt == "explicit" else 0.001),
         "longitude_deg_east": replay.SIDEREAL_LONGITUDES_DEG_EAST[jd],
         "residual_arcsec": 0.0, "pyerfa_version": "test"}
        for mode, tt, corrections in replay.SIDEREAL_CASES
        for jd in replay.SIDEREAL_JD_UT1
    ]
    if change == "missing":
        samples.pop()
    elif change == "duplicate":
        samples[0] = samples[1]
    elif change == "at_tolerance":
        samples[0]["residual_arcsec"] = replay.SIDEREAL_TOLERANCE_ARCSEC
    else:
        samples[0]["residual_arcsec"] = float("nan")
    with pytest.raises(replay.ReceiptReplayError, match=error):
        replay.sidereal_residual_measurement(samples)


@pytest.mark.parametrize(("summarizer", "surface"), [
    ("horizontal_residual_measurement", "equatorial_to_horizontal_with_truth"),
    ("horizontal_value_residual_measurement", "equatorial_to_horizontal"),
])
def test_horizontal_measurement_keeps_undefined_azimuth_out_of_numeric_residuals(
    summarizer: str, surface: str,
) -> None:
    replay = _module()
    summarize = getattr(replay, summarizer)
    samples = [
        {"case": case, "altitude_residual_arcsec": 0.0001,
         "azimuth_residual_arcsec": 0.0002 if fixture[-1] is None else None,
         "pyerfa_version": "test"}
        for case, fixture in replay.HORIZONTAL_CASES.items()
    ]
    measurement = summarize(samples)
    assert measurement["surface_id"] == f"python:moira.facade:{surface}"
    assert measurement["max_abs_azimuth_arcsec"] == 0.0002
    assert sum(not row["azimuth_defined"] for row in measurement["samples"]) == 4
    assert summarize(measurement["samples"]) == measurement
    samples[-1]["azimuth_residual_arcsec"] = 0.0
    with pytest.raises(replay.ReceiptReplayError, match="singularity policy"):
        summarize(samples)


def test_obliquity_measurement_requires_the_scalar_and_both_backend_corpora() -> None:
    replay = _module()
    samples = [
        {"case": case, "pyerfa_version": "test", **dict.fromkeys(replay.OBLIQUITY_RESIDUAL_FIELDS, 0.0)}
        for case in replay.OBLIQUITY_CASES
    ]
    measurement = replay.obliquity_residual_measurement(samples)
    assert {row["nutation_backend"] for row in measurement["samples"]} == {"native", "python"}
    assert replay.obliquity_residual_measurement(measurement["samples"]) == measurement
    with pytest.raises(replay.ReceiptReplayError, match="every reviewed case"):
        replay.obliquity_residual_measurement(samples[:-1])
    samples[-1].pop("scalar_arcsec")
    with pytest.raises(replay.ReceiptReplayError, match="incomplete measurement"):
        replay.obliquity_residual_measurement(samples)


def test_ecliptic_measurement_enforces_pole_and_legacy_tolerances_for_the_tuple() -> None:
    replay = _module()
    samples = [
        {"case": case, "pyerfa_version": "test", **{
            field: None if not fixture[-1] and field in {"ra_arcsec", "tuple_ra_arcsec"} else 0.0
            for field in replay.ECLIPTIC_RESIDUAL_FIELDS
        }}
        for case, fixture in replay.ECLIPTIC_CASES.items()
    ]
    measurement = replay.ecliptic_residual_measurement(samples)
    assert replay.ecliptic_residual_measurement(measurement["samples"]) == measurement
    origin = next(row for row in samples if row["case"] == "origin")
    origin["tuple_direction_arcsec"] = 0.0001
    with pytest.raises(replay.ReceiptReplayError, match="origin tuple_direction_arcsec"):
        replay.ecliptic_residual_measurement(samples)
    origin["tuple_direction_arcsec"] = 0.0
    pole = next(row for row in samples if row["case"] == "equatorial-north")
    pole["tuple_ra_arcsec"] = 0.0
    with pytest.raises(replay.ReceiptReplayError, match="undefined right ascension"):
        replay.ecliptic_residual_measurement(samples)


def test_r2b_foundation_truth_contracts_are_bounded() -> None:
    replay = _module()
    contracts, _ = replay.load_contracts()
    by_id = {contract["claim_id"]: contract for contract in contracts["contracts"]}

    time = by_id["LB-FOUNDATION-TIME-TRUTH"]
    assert set(time["surface_ids"]) == R2B_TIME_SURFACES
    assert set(time["evidence_classes"]) == {
        "authority",
        "invariant",
        "regression",
        "release",
    }
    assert time["minimum_tests"] == 250
    assert "future Delta-T scenario" in time["exclusions"][0]

    frame = by_id["LB-FOUNDATION-FRAME-SINGULARITY-TRUTH"]
    assert set(frame["surface_ids"]) == R2B_FRAME_SURFACES
    assert set(frame["evidence_classes"]) == {
        "authority",
        "invariant",
        "regression",
        "release",
    }
    assert frame["minimum_tests"] == 70
    assert "refraction" in frame["exclusions"][0]

    kernel = by_id["LB-FOUNDATION-KERNEL-RELATIVE-TRUTH"]
    assert set(kernel["surface_ids"]) == R2B_KERNEL_SURFACES
    assert set(kernel["evidence_classes"]) == {
        "invariant",
        "regression",
        "release",
    }
    assert kernel["minimum_tests"] == 24
    assert "tests/integration/test_lightbox_true_lilith.py" in kernel["pytest_targets"]
    assert "tests/integration/test_lightbox_relative_planet.py" in kernel["pytest_targets"]
    assert "INPOP19a comparison cases" in kernel["exclusions"][0]


def test_r1b_relationship_surfaces_have_bounded_replay_contracts() -> None:
    replay = _module()
    contracts, _ = replay.load_contracts()
    by_surface = {
        surface_id: contract
        for contract in contracts["contracts"]
        for surface_id in contract["surface_ids"]
    }

    assert R1B_RELATIONSHIP_SURFACES <= set(by_surface)
    for surface_id in R1B_RELATIONSHIP_SURFACES:
        contract = by_surface[surface_id]
        assert {"invariant", "regression", "release"} <= set(
            contract["evidence_classes"]
        )
        assert contract["pytest_targets"]
        assert contract["minimum_tests"] >= 1
        assert contract["claim_scope"]
        assert contract["exclusions"]


def test_r1c_relationship_surfaces_have_bounded_replay_contracts() -> None:
    replay = _module()
    contracts, _ = replay.load_contracts()
    by_surface = {
        surface_id: contract
        for contract in contracts["contracts"]
        for surface_id in contract["surface_ids"]
    }

    assert R1C_RELATIONSHIP_SURFACES <= set(by_surface)
    for surface_id in R1C_RELATIONSHIP_SURFACES:
        contract = by_surface[surface_id]
        assert {"invariant", "regression", "release"} <= set(
            contract["evidence_classes"]
        )
        assert contract["pytest_targets"]
        assert contract["minimum_tests"] >= 1
        assert contract["claim_scope"]
        assert contract["exclusions"]


def test_r2a_chart_wheel_surface_has_a_bounded_replay_contract() -> None:
    replay = _module()
    contracts, _ = replay.load_contracts()
    by_surface = {
        surface_id: contract
        for contract in contracts["contracts"]
        for surface_id in contract["surface_ids"]
    }

    assert R2A_CHART_WHEEL_SURFACES <= set(by_surface)
    for surface_id in R2A_CHART_WHEEL_SURFACES:
        contract = by_surface[surface_id]
        assert {"invariant", "regression", "release"} <= set(
            contract["evidence_classes"]
        )
        assert "tests/server/test_lightbox_chart_wheel_packet.py" in contract["pytest_targets"]
        assert len(contract["pytest_targets"]) == 8
        assert contract["minimum_tests"] == 17
        assert contract["claim_scope"]
        assert contract["exclusions"]


def test_r3b_solar_condition_surfaces_have_a_bounded_replay_contract() -> None:
    replay = _module()
    contracts, _ = replay.load_contracts()
    by_surface = {
        surface_id: contract
        for contract in contracts["contracts"]
        for surface_id in contract["surface_ids"]
    }

    assert R3B_SOLAR_CONDITION_SURFACES <= set(by_surface)
    for surface_id in R3B_SOLAR_CONDITION_SURFACES:
        contract = by_surface[surface_id]
        assert set(contract["evidence_classes"]) == {
            "doctrine_source",
            "invariant",
            "regression",
            "release",
        }
        assert len(contract["pytest_targets"]) == 5
        assert contract["minimum_tests"] == 5
        assert "8.5 degrees" in contract["claim_scope"]
        assert (
            "not an independent astronomical authority residual"
            in contract["exclusions"][0]
        )


def test_r3c_station_surfaces_have_a_bounded_replay_contract() -> None:
    replay = _module()
    contracts, _ = replay.load_contracts()
    by_surface = {
        surface_id: contract
        for contract in contracts["contracts"]
        for surface_id in contract["surface_ids"]
    }

    assert R3C_STATION_SURFACES <= set(by_surface)
    for surface_id in R3C_STATION_SURFACES:
        contract = by_surface[surface_id]
        assert set(contract["evidence_classes"]) == {
            "authority",
            "invariant",
            "regression",
            "release",
        }
        assert len(contract["pytest_targets"]) == 4
        assert "tests/server/test_lightbox_stations.py" in contract["pytest_targets"]
        assert contract["minimum_tests"] == 51
        assert "retain JSON null with documented reason headers" in contract["claim_scope"]
        assert "/v1/stations/retrograde-periods route is not admitted" in (
            contract["exclusions"][0]
        )


def test_station_measurements_require_authority_catalog_and_control_cases() -> None:
    replay = _module()
    surface = "station_next"
    cases = replay.station_case_limits(surface)
    asteroid_reference = replay.station_asteroid_reference()
    sources = {
        f"{body}/installed-catalog": dict(design["source"])
        for body, design in asteroid_reference["bodies"].items()
    }
    samples = [{"case": case, "residuals": dict.fromkeys(fields, 0)} for case, fields in cases.items()]
    for sample in samples:
        if sample["case"] in sources:
            sample.update(kernel_source=sources[sample["case"]], kernel_evaluations=10)
    result = replay.station_residual_measurement(samples, surface=surface)
    assert result["reference_sha256"] == replay._sha(replay.station_reference())
    assert result["asteroid_reference_sha256"] == replay._sha(asteroid_reference)
    assert result["samples"] == samples
    with pytest.raises(replay.ReceiptReplayError, match="every reviewed case"):
        replay.station_residual_measurement(samples[:-1], surface=surface)
    samples[0]["residuals"]["label_seconds"] = 0.001
    with pytest.raises(replay.ReceiptReplayError, match="label_seconds exceeds"):
        replay.station_residual_measurement(samples, surface=surface)
    samples[0]["residuals"]["label_seconds"] = 0
    sample = next(sample for sample in samples if sample["case"] == "Ceres/installed-catalog")
    sample["kernel_evaluations"] = 0
    with pytest.raises(replay.ReceiptReplayError, match="serving kernel evidence"):
        replay.station_residual_measurement(samples, surface=surface)
    sample["kernel_evaluations"] = 10
    sample["kernel_source"]["sha256"] = "0" * 64
    with pytest.raises(replay.ReceiptReplayError, match="serving kernel evidence"):
        replay.station_residual_measurement(samples, surface=surface)


@pytest.mark.parametrize("surface", ("phenomena", "twilight"))
def test_horizon_measurement_requires_the_route_corpus_and_correct_utc_labels(surface) -> None:
    replay = _module()
    cases = replay.horizon_event_case_limits(surface)
    samples = [{"case": case, "residuals": dict.fromkeys(metrics, 0)} for case, metrics in cases.items()]
    result = replay.horizon_event_measurement(samples, surface=surface)
    assert result["reference_sha256"] == replay._sha(replay.horizon_event_reference())
    with pytest.raises(replay.ReceiptReplayError, match="every reviewed case"):
        replay.horizon_event_measurement(samples[:-1], surface=surface)
    samples[0]["residuals"]["utc_label_seconds"] = 0.01
    with pytest.raises(replay.ReceiptReplayError, match="utc_label_seconds exceeds"):
        replay.horizon_event_measurement(samples, surface=surface)


def test_r3d_void_of_course_surfaces_have_a_bounded_replay_contract() -> None:
    replay = _module()
    contracts, _ = replay.load_contracts()
    by_surface = {
        surface_id: contract
        for contract in contracts["contracts"]
        for surface_id in contract["surface_ids"]
    }

    assert R3D_VOID_OF_COURSE_SURFACES <= set(by_surface)
    for surface_id in R3D_VOID_OF_COURSE_SURFACES:
        contract = by_surface[surface_id]
        assert set(contract["evidence_classes"]) == {
            "invariant",
            "regression",
            "release",
        }
        assert len(contract["pytest_targets"]) == 3
        assert contract["minimum_tests"] == 13
        assert "controlled geometry" in contract["claim_scope"]
        assert "not an independent void-of-course almanac residual" in (
            contract["exclusions"][0]
        )


def test_r2a_core_rest_and_r2c_sidereal_and_r3a_chart_shape_contracts_are_bounded() -> None:
    replay = _module()
    contracts, _ = replay.load_contracts()
    by_id = {contract["claim_id"]: contract for contract in contracts["contracts"]}

    core_rest = by_id["LB-CORE-POSITIONS-HOUSES-CHART-TRUTH"]
    assert set(core_rest["surface_ids"]) == R2A_CORE_REST_SURFACES
    assert set(core_rest["evidence_classes"]) == {
        "invariant",
        "regression",
        "release",
    }
    assert core_rest["minimum_tests"] == 53
    claim = core_rest["claim_scope"]
    assert "airless Horizons directions" in claim
    assert "optical refraction against independent angular quadrature" in claim
    assert "published HMNAO table and paired Horizons increments" in claim
    assert "applied and skipped refraction" in claim

    sidereal_py = by_id["LB-SIDEREAL-PYTHON-TRUTH"]
    assert set(sidereal_py["surface_ids"]) == R2C_SIDEREAL_PYTHON_SURFACES
    assert set(sidereal_py["evidence_classes"]) == {
        "invariant",
        "regression",
        "release",
    }
    assert sidereal_py["minimum_tests"] == 11
    assert "single-evaluation bulk ayanamsa reuse" in sidereal_py["claim_scope"]

    sidereal_rest = by_id["LB-SIDEREAL-REST-TRUTH"]
    assert set(sidereal_rest["surface_ids"]) == R2C_SIDEREAL_REST_SURFACES
    assert set(sidereal_rest["evidence_classes"]) == {
        "invariant",
        "regression",
        "release",
    }
    assert sidereal_rest["minimum_tests"] == 7
    assert "shared-ayanamsa bulk Nakshatra placement" in sidereal_rest["claim_scope"]

    chart_shape = by_id["LB-CHART-SHAPE-TRUTH"]
    assert set(chart_shape["surface_ids"]) == R3A_CHART_SHAPE_SURFACES
    assert set(chart_shape["evidence_classes"]) == {
        "doctrine_source",
        "invariant",
        "regression",
        "release",
    }
    assert chart_shape["minimum_tests"] == 29
    assert "ten-planet canonical body set" in chart_shape["claim_scope"]


def test_r4_phenomena_horizon_visibility_and_locational_contracts_are_bounded() -> None:
    replay = _module()
    contracts, _ = replay.load_contracts()
    by_id = {contract["claim_id"]: contract for contract in contracts["contracts"]}

    expected_claims = {
        "LB-PLANETARY-HOURS-TRUTH": (4, 5),
        "LB-PHENOMENA-CONJUNCTION-RESONANCE-TRUTH": (6, 170),
        "LB-VISIBILITY-ASSESSMENT-TRUTH": (1, 4),
        "LB-ASTROCARTOGRAPHY-REST-TRUTH": (6, 6),
        "LB-LOCATIONAL-PROJECTION-REST-TRUTH": (4, 5),
        "LB-PARAN-SEARCH-PACKET-REST-TRUTH": (2, 4),
        "LB-ECLIPSE-HELIACAL-TWILIGHT-REST-TRUTH": (6, 13),
    }
    for claim_id, (surface_count, min_tests) in expected_claims.items():
        contract = by_id[claim_id]
        assert len(contract["surface_ids"]) == surface_count
        assert {"invariant", "regression", "release"} <= set(
            contract["evidence_classes"]
        )
        assert contract["minimum_tests"] == min_tests
        assert contract["claim_scope"]
        assert contract["exclusions"]


def test_r5a_predictive_and_timelord_contracts_are_bounded() -> None:
    replay = _module()
    contracts, _ = replay.load_contracts()
    by_id = {contract["claim_id"]: contract for contract in contracts["contracts"]}

    expected_claims = {
        "LB-SYNODIC-CYCLE-SYZYGY-TRUTH": (5, 5),
        "LB-TRANSITS-RETURNS-PREDICTIVE-TRUTH": (9, 7),
        "LB-PROGRESSIONS-REST-TRUTH": (3, 6),
        "LB-PRIMARY-DIRECTIONS-REST-TRUTH": (2, 4),
        "LB-TIMELORDS-PROFECTIONS-REST-TRUTH": (5, 6),
        "LB-BATCH-ASSEMBLY-TRUTH": (6, 7),
    }
    for claim_id, (surface_count, min_tests) in expected_claims.items():
        contract = by_id[claim_id]
        assert len(contract["surface_ids"]) == surface_count
        assert {"invariant", "regression", "release"} <= set(
            contract["evidence_classes"]
        )
        assert contract["minimum_tests"] == min_tests
        assert contract["claim_scope"]
        assert contract["exclusions"]


def test_r5b_classical_traditional_western_contracts_are_bounded() -> None:
    replay = _module()
    contracts, _ = replay.load_contracts()
    by_id = {contract["claim_id"]: contract for contract in contracts["contracts"]}

    expected_claims = {
        "LB-CLASSICAL-DIGNITIES-TRUTH": (8, 10),
        "LB-CLASSICAL-LOTS-CHART-TRUTH": (1, 4),
        "LB-ANTISCIA-CONTACTS-TRUTH": (1, 3),
        "LB-MANAZIL-POSITION-TRUTH": (1, 4),
    }
    for claim_id, (surface_count, min_tests) in expected_claims.items():
        contract = by_id[claim_id]
        assert len(contract["surface_ids"]) == surface_count
        assert {"doctrine_source", "invariant", "regression", "release"} <= set(
            contract["evidence_classes"]
        )
        assert contract["minimum_tests"] == min_tests
        assert contract["claim_scope"]
        assert contract["exclusions"]


def test_r5c_vedic_and_electional_contracts_are_bounded() -> None:
    replay = _module()
    contracts, _ = replay.load_contracts()
    by_id = {contract["claim_id"]: contract for contract in contracts["contracts"]}

    expected_claims = {
        "LB-VIMSHOTTARI-DASHA-REST-TRUTH": (3, 6),
        "LB-PANCHA-PAKSHI-SOURCE-SCOPED-REST-TRUTH": (15, 15),
        "LB-SHADBALA-CHART-REST-TRUTH": (2, 4),
        "LB-VEDIC-DIGNITIES-CHART-PROFILE-TRUTH": (1, 3),
        "LB-VEDIC-YOGAS-PROOF-TRUTH": (1, 4),
    }
    for claim_id, (surface_count, min_tests) in expected_claims.items():
        contract = by_id[claim_id]
        assert len(contract["surface_ids"]) == surface_count
        assert {"doctrine_source", "invariant", "regression", "release"} <= set(
            contract["evidence_classes"]
        )
        assert contract["minimum_tests"] == min_tests
        assert contract["claim_scope"]
        assert contract["exclusions"]


def test_r6a_catalog_and_core_tail_contracts_are_bounded() -> None:
    replay = _module()
    contracts, _ = replay.load_contracts()
    by_id = {contract["claim_id"]: contract for contract in contracts["contracts"]}

    expected_claims = {
        "LB-ASTEROIDS-POSITION-AND-FAMILY-TRUTH": (6, 6),
        "LB-COMETS-POSITION-AND-BULK-TRUTH": (3, 4),
        "LB-DEEP-SKY-BULK-PROJECTION-TRUTH": (1, 3),
        "LB-GALACTIC-FRAME-AND-REFERENCE-POINTS-TRUTH": (3, 3),
        "LB-FIXED-STARS-CATALOG-AND-BULK-TRUTH": (3, 4),
        "LB-CORE-TAIL-HOUSES-ASPECT-AND-PIPELINE-TRUTH": (2, 23),
    }
    for claim_id, (surface_count, min_tests) in expected_claims.items():
        contract = by_id[claim_id]
        assert len(contract["surface_ids"]) == surface_count
        assert {"invariant", "regression", "release"} <= set(
            contract["evidence_classes"]
        )
        assert contract["minimum_tests"] == min_tests
        assert contract["claim_scope"]
        assert contract["exclusions"]


def test_r6b_specialist_and_compositional_contracts_are_bounded() -> None:
    replay = _module()
    contracts, _ = replay.load_contracts()
    by_id = {contract["claim_id"]: contract for contract in contracts["contracts"]}

    expected_claims = {
        "LB-HARMONICS-CHART-AND-SPECTRUM-TRUTH": (8, 8),
        "LB-HARMOGRAMS-TRACE-TRUTH": (1, 3),
        "LB-HUBER-LIFE-CLOCK-AND-INTENSITY-TRUTH": (2, 5),
        "LB-URANIAN-HYPOTHETICAL-BODIES-TRUTH": (2, 4),
        "LB-DRACONIC-CHART-AND-POSITIONS-TRUTH": (2, 4),
        "LB-ASTRODYNES-CHART-TRUTH": (1, 3),
        "LB-STELLIUMS-ANALYSIS-TRUTH": (1, 4),
        "LB-RECEIVED-LIGHT-CONE-TRUTH": (1, 4),
    }
    for claim_id, (surface_count, min_tests) in expected_claims.items():
        contract = by_id[claim_id]
        assert len(contract["surface_ids"]) == surface_count
        assert {"invariant", "regression", "release"} <= set(
            contract["evidence_classes"]
        )
        assert contract["minimum_tests"] == min_tests
        assert contract["claim_scope"]
        assert contract["exclusions"]


def test_2026_10_31_product_use_contracts_are_bounded() -> None:
    replay = _module()
    contracts, _ = replay.load_contracts()
    by_id = {contract["claim_id"]: contract for contract in contracts["contracts"]}

    expected_claims = {
        "LB-NATAL-DISCOVERY-PACKETS-TRUTH": (3, 27),
        "LB-HELLENISTIC-CIRCUMAMBULATIONS-TRUTH": (1, 5),
        "LB-PRIMARY-DIRECTIONS-TIMELINE-TRUTH": (1, 17),
        "LB-RISE-SET-PHENOMENA-TRUTH": (1, 17),
        "LB-VARGA-D60-SHODASHVARGA-VIMSHOPAKA-TRUTH": (3, 107),
    }
    for claim_id, (surface_count, min_tests) in expected_claims.items():
        contract = by_id[claim_id]
        assert len(contract["surface_ids"]) == surface_count
        assert {"invariant", "regression", "release"} <= set(
            contract["evidence_classes"]
        )
        assert "authority" not in contract["evidence_classes"]
        assert contract["minimum_tests"] == min_tests
        assert contract["claim_scope"]
        assert contract["exclusions"]





def test_contract_hash_is_order_stable() -> None:
    replay = _module()
    assert replay._sha({"b": 2, "a": 1}) == replay._sha({"a": 1, "b": 2})


def _stub_build(
    replay: Any,
    monkeypatch: pytest.MonkeyPatch,
    snapshots: list[tuple[str, bool]],
) -> None:
    contract = {
        "claim_id": "LB-TEST",
        "surface_ids": ["python:moira.facade:test"],
        "evidence_classes": ["release"],
        "claim_scope": "test",
        "exclusions": ["none"],
        "pytest_targets": ["tests/unit/test_lightbox_evidence_contracts.py"],
        "minimum_tests": 1,
    }
    contracts = {"contracts": [contract]}
    inventory = {
        "engine_version": "test",
        "structural_fingerprint_sha256": "fingerprint",
    }
    snapshots_iter = iter(snapshots)
    monkeypatch.setattr(replay, "load_contracts", lambda: (contracts, inventory))
    monkeypatch.setattr(replay, "_source_snapshot", lambda: next(snapshots_iter))

    def fake_replay_contract(
        raw_contract: dict[str, Any],
        *,
        inventory: dict[str, Any],
        source_revision: str,
        working_tree_clean: bool,
    ) -> dict[str, Any]:
        return {
            "receipt_id": "old-id",
            "claim_id": raw_contract["claim_id"],
            "source_revision": source_revision,
            "working_tree_clean": working_tree_clean,
            "artifact_status": (
                "exact_source_revision"
                if working_tree_clean
                else "local_unreleased_worktree"
            ),
            "status": "passed",
            "passed_tests": 1,
        }

    monkeypatch.setattr(replay, "replay_contract", fake_replay_contract)


def test_exact_replay_requires_a_stable_clean_source_snapshot(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    replay = _module()
    source = "1" * 40
    _stub_build(replay, monkeypatch, [(source, True), (source, True)])
    receipt_set = replay.build_receipt_set(require_exact_source=True)
    assert receipt_set["source_revision"] == source
    assert receipt_set["working_tree_clean"] is True
    assert receipt_set["artifact_status"] == "exact_source_revision"
    assert receipt_set["receipts"][0]["working_tree_clean"] is True
    assert receipt_set["receipts"][0]["artifact_status"] == "exact_source_revision"
    assert receipt_set["receipts"][0]["receipt_id"] != "old-id"


def test_exact_replay_refuses_a_dirty_start(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    replay = _module()
    _stub_build(replay, monkeypatch, [("1" * 40, False)])
    with pytest.raises(
        replay.ReceiptReplayError, match="clean worktree before execution"
    ):
        replay.build_receipt_set(require_exact_source=True)


@pytest.mark.parametrize(
    "final_snapshot",
    [("2" * 40, True), ("1" * 40, False)],
)
def test_exact_replay_refuses_revision_or_worktree_drift(
    monkeypatch: pytest.MonkeyPatch,
    final_snapshot: tuple[str, bool],
) -> None:
    replay = _module()
    _stub_build(replay, monkeypatch, [("1" * 40, True), final_snapshot])
    with pytest.raises(replay.ReceiptReplayError, match="lost its source boundary"):
        replay.build_receipt_set(require_exact_source=True)


def test_local_replay_downgrades_when_source_changes_during_execution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    replay = _module()
    source = "1" * 40
    _stub_build(replay, monkeypatch, [(source, True), ("2" * 40, True)])
    receipt_set = replay.build_receipt_set()
    assert receipt_set["source_revision"] == source
    assert receipt_set["working_tree_clean"] is False
    assert receipt_set["artifact_status"] == "local_unreleased_worktree"
    assert receipt_set["receipts"][0]["working_tree_clean"] is False
    assert receipt_set["receipts"][0]["artifact_status"] == (
        "local_unreleased_worktree"
    )


def test_lilith_measurement_requires_all_de441_cases_and_both_inpop_cases_if_present():
    import scripts.replay_lightbox_receipts as replay

    de441_cases = ("historical-1500", "historical-1850", "j2000", "eclipse-2024", "recent-2026", "rate-wrap")
    all_cases = (*de441_cases, "inpop19a-j2000", "inpop19a-eclipse-2024")
    samples = [
        {"case": case, "residuals": {"longitude_arcsec": 0.009, "speed_deg_per_day": 1e-6}}
        for case in all_cases
    ]
    for expected in (de441_cases, all_cases):
        result = replay.house_node_residual_measurement(samples[:len(expected)], surface="true_lilith")
        assert tuple(sample["case"] for sample in result["samples"]) == expected
    with pytest.raises(replay.ReceiptReplayError, match="requires every reviewed case"):
        replay.house_node_residual_measurement(samples[:-1], surface="true_lilith")
    with pytest.raises(replay.ReceiptReplayError, match="unexpected case"):
        replay.house_node_residual_measurement([*samples[:5], samples[-1]], surface="true_lilith")


@pytest.mark.parametrize("surface", ["calculate_houses", "houses", "houses_reduction"])
def test_dated_house_receipt_requires_the_polar_witness_and_refusal(surface):
    replay = _module()
    cases = replay._HOUSE_NODE_LIMITS[surface]
    samples = [
        {"case": case, "residuals": dict.fromkeys(limits, 0)}
        for case, limits in cases.items()
    ]
    assert replay.house_node_residual_measurement(samples, surface=surface)["schema_version"] == (
        replay.DATED_HOUSE_MEASUREMENT_SCHEMA
    )
    prefix = "normal/" if surface == "calculate_houses" else ""
    drops = {f"{prefix}polar-K1", f"{prefix}policy-Y-degenerate"}
    for omitted in drops:
        assert omitted in cases
        with pytest.raises(replay.ReceiptReplayError, match="requires every reviewed case"):
            replay.house_node_residual_measurement(
                [sample for sample in samples if sample["case"] != omitted], surface=surface,
            )
    ref = next(sample for sample in samples if sample["case"] == f"{prefix}policy-Y-degenerate")
    ref["residuals"]["policy_mismatches"] = 1
    with pytest.raises(replay.ReceiptReplayError, match="requires zero policy_mismatches"):
        replay.house_node_residual_measurement(samples, surface=surface)


@pytest.mark.parametrize("surface", ["planet_relative_to", "position_planet", "position_planet_reduction"])
def test_position_receipts_require_all_primary_cases_and_consistent_kernel_coverage(surface):
    replay = _module()
    cases = replay._POSITION_LIMITS[surface]
    optional = replay.POSITION_INPOP_CASES[surface]
    samples = [{"case": name, "residuals": dict.fromkeys(limits, 0)} for name, limits in cases.items()]
    mandatory = [sample for sample in samples if sample["case"] not in optional]
    for corpus in (samples, mandatory):
        assert replay.position_residual_measurement(corpus, surface=surface)["samples"] == corpus
    with pytest.raises(replay.ReceiptReplayError, match="requires every reviewed case"):
        replay.position_residual_measurement(mandatory[:-1], surface=surface)
    incomplete = [sample for sample in samples if sample["case"] != optional[0]]
    if len(optional) > 1:
        with pytest.raises(replay.ReceiptReplayError, match="requires every reviewed case"):
            replay.position_residual_measurement(incomplete, surface=surface)



def test_sky_position_receipt_requires_optical_authorities_and_boundary_decisions():
    replay = _module()
    surface = "position_sky"
    cases = replay._POSITION_LIMITS[surface]
    samples = [{"case": name, "residuals": dict.fromkeys(limits, 0)} for name, limits in cases.items()]
    result = replay.position_residual_measurement(samples, surface=surface)
    assert result["schema_version"] == replay.SKY_POSITION_MEASUREMENT_SCHEMA
    for omitted in ("sky-optical-grazing-outside", "sky-hmnao-z80", "sky-horizons-london-1"):
        assert omitted in cases
        with pytest.raises(replay.ReceiptReplayError, match="requires every reviewed case"):
            replay.position_residual_measurement(
                [sample for sample in samples if sample["case"] != omitted], surface=surface,
            )
    boundary = next(sample for sample in samples if sample["case"] == "sky-optical-grazing-inside")
    boundary["residuals"]["optical_boundary_arcsec"] = 0.01
    with pytest.raises(replay.ReceiptReplayError, match="optical_boundary_arcsec exceeds its strict tolerance"):
        replay.position_residual_measurement(samples, surface=surface)



@pytest.mark.parametrize(("surface", "required_case"), [
    ("ayanamsa_scalar", "j2000/star-true-chitrapaksha-apparent/true"),
    ("ayanamsa_rest", "modern/user-negative/mean"),
    ("nakshatra_position", "sector-pada-boundaries"),
])
def test_sidereal_selection_receipts_require_public_modes(surface, required_case):
    replay = _module()
    cases = replay.sidereal_selection_case_limits(surface)
    samples = [{"case": name, "residuals": dict.fromkeys(limits, 0)} for name, limits in cases.items()]
    result = replay.sidereal_selection_measurement(samples, surface=surface)
    assert result["schema_version"] == replay.SIDEREAL_SELECTION_SCHEMA
    assert required_case in cases
    with pytest.raises(replay.ReceiptReplayError, match="requires every reviewed case"):
        replay.sidereal_selection_measurement(
            [item for item in samples if item["case"] != required_case], surface=surface,
        )
    if surface == "ayanamsa_rest":
        sample = next(item for item in samples if item["case"] == required_case)
        sample["residuals"]["angle_arcsec"] = cases[required_case]["angle_arcsec"]
        with pytest.raises(replay.ReceiptReplayError, match="angle_arcsec exceeds its strict tolerance"):
            replay.sidereal_selection_measurement(samples, surface=surface)

def test_chart_wheel_receipt_requires_source_and_circular_cases():
    replay = _module()
    samples = [
        {"case": name, "residuals": dict.fromkeys(limits, 0)}
        for name, limits in replay.CHART_WHEEL_CASE_LIMITS.items()
    ]
    assert replay.chart_wheel_measurement(samples)["schema_version"] == replay.CHART_WHEEL_SCHEMA
    for required in ("topocentric", "polar-fallback", "zero-resultant", "optional/H36"):
        assert required in replay.CHART_WHEEL_CASE_LIMITS
        with pytest.raises(replay.ReceiptReplayError, match="requires every reviewed case"):
            replay.chart_wheel_measurement([sample for sample in samples if sample["case"] != required])
    result = next(sample for sample in samples if sample["case"] == "weighted-wrap")
    result["residuals"]["coordinate"] = replay.CHART_WHEEL_CASE_LIMITS["weighted-wrap"]["coordinate"]
    with pytest.raises(replay.ReceiptReplayError, match="coordinate exceeds its strict tolerance"):
        replay.chart_wheel_measurement(samples)

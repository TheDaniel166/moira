"""Governance for successor small-body orbital admissions.

Successors bind their own sealed releases to the applicable frozen Horizons
fixtures and locate each measurement in the declared corpus. The September
receipt remains the immutable predecessor.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from support.orbital_catalog_admission import (
    CATALOG_RECORDS,
    CURRENT_CATALOG_RECORDS,
    CURRENT_CATALOG_RECORD_IDS,
    admitted_release_for_record,
)


ROOT = Path(__file__).resolve().parents[2]
ORACLE = ROOT / "tests" / "artifacts" / "oracle"
SUCCESSOR_PATH = ORACLE / "small_body_orbital_catalog_admission_2026-10-29.json"
PREDECESSOR_PATH = ORACLE / "small_body_orbital_catalog_admission_2026-09-28.json"
MANIFEST_PATH = (
    ROOT / "tests" / "fixtures" / "small_body_release_manifests"
    / "asteroids-2026.10.10.1.json"
)
# Canonical (sorted-key, compact) JSON hash, independent of line endings.
PREDECESSOR_CONTENT_SHA256 = (
    "537eac32fca5f738886a3afcd2d9a93efef4fa2bb8ae771071b2924e216ec04f"
)
ASTEROID_BODIES = ["Ceres", "Hektor", "Atira", "Apophis"]
WINDOWS_ABSOLUTE_PATH = re.compile(r"(?i)(?<!http)(?<!htt)(?:[a-z]:[\\/])")


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _content_sha256(payload: dict) -> str:
    rendered = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(rendered.encode("utf-8")).hexdigest()


def test_predecessor_receipt_is_not_relabelled() -> None:
    predecessor = _load(PREDECESSOR_PATH)
    assert _content_sha256(predecessor) == PREDECESSOR_CONTENT_SHA256
    assert {
        (item["catalog_id"], item["catalog_version"])
        for item in predecessor["catalog_release_identity"]
    } == {("moira-asteroids", "2026.09.18.1"), ("moira-comets", "2026.07.28.1")}


def test_successor_binds_the_same_authority_and_unchanged_gates() -> None:
    rendered = SUCCESSOR_PATH.read_text(encoding="utf-8")
    successor = json.loads(rendered)
    predecessor = _load(PREDECESSOR_PATH)
    authority = successor["authority_fixture"]
    fixture_bytes = (ROOT / authority["path"]).read_bytes()

    assert successor["schema"] == "moira.small-body-orbital-catalog-admission/v1"
    assert successor["status"] == "admitted"
    assert not WINDOWS_ABSOLUTE_PATH.search(rendered)
    assert successor["predecessor"] == PREDECESSOR_PATH.relative_to(ROOT).as_posix()
    assert authority == predecessor["authority_fixture"]
    assert authority["sha256"] == hashlib.sha256(fixture_bytes).hexdigest()
    assert authority["bytes"] == len(fixture_bytes)
    assert successor["acceptance_gates"] == predecessor["acceptance_gates"]
    assert successor["gate_origin"] == predecessor["gate_origin"]
    assert set(successor["measured_maxima"]) == set(successor["acceptance_gates"])
    assert all(
        successor["measured_maxima"][field] < limit
        for field, limit in successor["acceptance_gates"].items()
    )


def test_successor_binds_the_archived_release_manifest_and_its_bodies() -> None:
    successor = _load(SUCCESSOR_PATH)
    manifest_bytes = MANIFEST_PATH.read_bytes()
    manifest = json.loads(manifest_bytes)
    fixture = json.loads(
        (ROOT / successor["authority_fixture"]["path"]).read_bytes()
    )
    records = {record["body"]: record for record in fixture["records"]}

    (release,) = successor["catalog_release_identity"]
    assert (release["catalog_id"], release["catalog_version"]) == (
        "moira-asteroids", "2026.10.10.1",
    )
    assert release["manifest_sha256"] == hashlib.sha256(manifest_bytes).hexdigest()
    assert release["body_count"] == manifest["body_count"]
    assert release["shard_count"] == manifest["shard_count"]
    assert release["sampling_base_step_days"] == manifest["sampling"]["base_step_days"]
    assert release["sampling_policy_version"] == manifest["sampling"]["policy_version"]
    assert release["authority_bodies"] == ASTEROID_BODIES
    assert release["authority_records"] == len(ASTEROID_BODIES)

    shard_of = {
        body_id: shard["path"]
        for shard in manifest["shards"]
        for body_id in shard["bodies"]
    }
    for body in ASTEROID_BODIES:
        assert successor["authority_shards"][body]["shard"] == shard_of[
            records[body]["body_naif_id"]
        ]
    assert set(successor["excluded_records"]) == set(records) - set(ASTEROID_BODIES)


def test_successor_records_its_scope_without_overstating_it() -> None:
    successor = _load(SUCCESSOR_PATH)
    assert successor["full_catalog_gate"]["status"] == "passed"
    assert successor["full_catalog_gate"]["bodies_passed"] == 11720
    assert successor["network_boundary"]["external_network_used"] is True
    assert successor["network_boundary"]["live_drift_audit_cases_total"] == 17
    assert successor["release_or_deployment_performed"] is False
    assert any(
        "not 11223 independent Horizons queries" in limitation
        for limitation in successor["limitations"]
    )
    assert any("not admitted" in limitation for limitation in successor["limitations"])


CURRENT_ASTEROID_SUCCESSOR_PATH = (
    ORACLE / "small_body_orbital_catalog_admission_2026-12-01_asteroids.json"
)
CURRENT_ASTEROID_MANIFEST_PATH = MANIFEST_PATH.with_name("asteroids-2026.11.24.1.json")


def test_current_asteroid_successor_binds_the_four_frozen_measurements() -> None:
    successor = _load(CURRENT_ASTEROID_SUCCESSOR_PATH)
    predecessor = _load(SUCCESSOR_PATH)
    manifest_bytes = CURRENT_ASTEROID_MANIFEST_PATH.read_bytes()
    manifest = json.loads(manifest_bytes)
    authority = successor["authority_fixture"]
    records = {record["body"]: record for record in _load(ROOT / authority["path"])["records"]}
    (release,) = successor["catalog_release_identity"]
    gates = successor["acceptance_gates"]
    measurements = successor["measurements"]

    assert successor["schema"] == predecessor["schema"]
    assert successor["status"] == "admitted"
    assert successor["predecessor"] == SUCCESSOR_PATH.relative_to(ROOT).as_posix()
    assert authority == predecessor["authority_fixture"]
    assert gates == predecessor["acceptance_gates"]
    assert (release["catalog_id"], release["catalog_version"]) == (
        "moira-asteroids", "2026.11.24.1",
    )
    assert release["manifest_sha256"] == hashlib.sha256(manifest_bytes).hexdigest()
    assert release["body_count"] == manifest["body_count"]
    assert release["shard_count"] == manifest["shard_count"]
    assert release["authority_records"] == len(ASTEROID_BODIES)
    assert release["authority_bodies"] == [row["body"] for row in measurements] == ASTEROID_BODIES
    assert set(successor["excluded_records"]) == set(records) - set(ASTEROID_BODIES)

    for row in measurements:
        record = records[row["body"]]
        assert row["case_key"] == record["case_key"]
        assert row["jd_tdb"] == record["jd_tdb"]
        (shard,) = [s for s in manifest["shards"] if record["body_naif_id"] in s["bodies"]]
        receipt = successor["authority_shards"][row["body"]]
        assert receipt["shard"] == shard["path"]
        assert receipt["sha256"] == shard["sha256"]
        assert receipt["bytes"] == shard["bytes"]
        assert set(row["residuals"]) == set(gates)
        assert all(0 <= error < gates[field] for field, error in row["residuals"].items())

    assert successor["measured_maxima"] == {
        field: max(row["residuals"][field] for row in measurements) for field in gates
    }


def test_current_manifest_admits_only_its_exact_asteroid_holdouts(tmp_path: Path) -> None:
    altered_manifest = tmp_path / "manifest.json"
    altered_manifest.write_bytes(CURRENT_ASTEROID_MANIFEST_PATH.read_bytes() + b"\n")
    for record in CATALOG_RECORDS:
        release = admitted_release_for_record(record, (CURRENT_ASTEROID_MANIFEST_PATH,))
        if record["body"] in ASTEROID_BODIES:
            assert release is not None
            assert release["catalog_version"] == "2026.11.24.1"
            assert admitted_release_for_record(record, (altered_manifest,)) is None
        else:
            assert release is None


COMET_SUCCESSOR_PATH = ORACLE / "small_body_orbital_catalog_admission_2026-10-29_comets.json"
COMET_MANIFEST_PATH = (
    ROOT / "tests" / "fixtures" / "small_body_release_manifests"
    / "comets-2026.10.10.1.json"
)
REFRESHED_FIXTURE_PATH = (
    ROOT / "tests" / "fixtures" / "horizons_orbital_elements_catalog_holdout_2026_10_29.json"
)
COMET_BODIES = ["1P/Halley", "2P/Encke"]


def test_default_holdouts_use_current_comet_records_and_retain_historical_admissions() -> None:
    assert CURRENT_CATALOG_RECORD_IDS == (
        "Ceres@2026-09-28",
        "Hektor@2026-09-28",
        "Atira@2026-09-28",
        "Apophis@2026-09-28",
        "1P/Halley@2026-10-29",
        "2P/Encke@2026-10-29",
    )
    historical_comets = [
        record for record in CATALOG_RECORDS if record not in CURRENT_CATALOG_RECORDS
    ]
    assert [record["body"] for record in historical_comets] == COMET_BODIES
    historical_manifest = COMET_MANIFEST_PATH.with_name("comets-2026.07.28.1.json")
    for record in historical_comets:
        assert admitted_release_for_record(record, (COMET_MANIFEST_PATH,)) is None
        release = admitted_release_for_record(record, (historical_manifest,))
        assert release is not None
        assert release["catalog_version"] == "2026.07.28.1"


def test_refreshed_fixture_repeats_the_frozen_queries_and_supersedes_only_comets() -> None:
    refreshed = _load(REFRESHED_FIXTURE_PATH)
    frozen_path = ROOT / refreshed["supersedes"]["fixture"]
    frozen = {record["body"]: record for record in _load(frozen_path)["records"]}

    assert [record["body"] for record in refreshed["records"]] == COMET_BODIES
    assert refreshed["supersedes"]["case_keys"] == [
        frozen[body]["case_key"] for body in COMET_BODIES
    ]
    for record in refreshed["records"]:
        earlier = frozen[record["body"]]
        assert record["case_key"] == earlier["case_key"]
        assert record["requests"] == earlier["requests"]
    # Halley is unchanged; Encke's JPL solution advanced, which is why the
    # earlier record no longer matches live Horizons.
    halley = refreshed["records"][0]
    assert halley["elements_j2000_ecliptic_au_day"] == (
        frozen["1P/Halley"]["elements_j2000_ecliptic_au_day"]
    )
    assert halley["authority"]["target_solution"] == "JPL#75"
    assert refreshed["records"][1]["authority"]["target_solution"] == "JPL#K273/24"
    assert frozen["2P/Encke"]["authority"]["target_solution"] == "JPL#K273/17"


def test_comet_successor_binds_the_refreshed_fixture_and_archived_manifest() -> None:
    rendered = COMET_SUCCESSOR_PATH.read_text(encoding="utf-8")
    successor = json.loads(rendered)
    predecessor = _load(PREDECESSOR_PATH)
    fixture_bytes = REFRESHED_FIXTURE_PATH.read_bytes()
    fixture = json.loads(fixture_bytes)
    manifest_bytes = COMET_MANIFEST_PATH.read_bytes()
    manifest = json.loads(manifest_bytes)
    authority = successor["authority_fixture"]

    assert successor["schema"] == "moira.small-body-orbital-catalog-admission/v1"
    assert successor["status"] == "admitted"
    assert not WINDOWS_ABSOLUTE_PATH.search(rendered)
    assert authority["path"] == REFRESHED_FIXTURE_PATH.relative_to(ROOT).as_posix()
    assert authority["sha256"] == hashlib.sha256(fixture_bytes).hexdigest()
    assert authority["bytes"] == len(fixture_bytes)
    assert authority["record_count"] == len(fixture["records"]) == 2
    assert authority["target_solutions"] == {
        record["body"]: record["authority"]["target_solution"]
        for record in fixture["records"]
    }
    assert successor["acceptance_gates"] == predecessor["acceptance_gates"]
    assert all(
        successor["measured_maxima"][field] < limit
        for field, limit in successor["acceptance_gates"].items()
    )

    (release,) = successor["catalog_release_identity"]
    assert (release["catalog_id"], release["catalog_version"]) == (
        "moira-comets", "2026.10.10.1",
    )
    assert release["manifest_sha256"] == hashlib.sha256(manifest_bytes).hexdigest()
    assert release["body_count"] == manifest["body_count"]
    assert release["shard_count"] == manifest["shard_count"]
    assert release["sampling_base_step_days"] == manifest["sampling"]["base_step_days"]
    assert release["sampling_policy_version"] == manifest["sampling"]["policy_version"]
    assert release["authority_bodies"] == COMET_BODIES
    # The release predates Encke's current solution; the receipt must say so.
    assert successor["release_build_solutions"]["2P/Encke"] == "JPL#K273/22"
    assert any("JPL#K273/22" in limitation for limitation in successor["limitations"])
    assert successor["network_boundary"]["live_drift_audit_cases_passed"] == 17
    assert successor["release_or_deployment_performed"] is False

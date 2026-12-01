"""Verify the embedded provider, its default routing and its optional SPKs."""

import math
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

from moira import Body, Moira
from moira._builtin_ephemeris import BuiltinEphemerisReader
from moira._kernel_paths import KERNEL_PATH_ENV, find_planetary_kernel
from moira._wheel_asteroid_catalog import CATALOG_DIR, load_targets
from moira.asteroids import asteroid_at
from moira.spk_reader import (
    KernelPool, OutOfRangeError, SpkReader, _DE441_CATALOG_CLOCK, _EphemerisKernelIdentity,
)


JD = 2451545.0
START = 2287184.5
END = 2688976.5
TICK = 2.0 ** -34
DATE = datetime(2024, 4, 8, 18, tzinfo=timezone.utc)


@pytest.fixture
def bundled_catalog_only(monkeypatch):
    import moira._kernel_paths as paths

    monkeypatch.delenv(KERNEL_PATH_ENV, raising=False)
    monkeypatch.setattr(paths, "find_all_small_body_manifests", lambda: [CATALOG_DIR / "manifest.json"])


def test_default_chart_uses_builtin_and_the_six_bundled_asteroids(bundled_catalog_only, monkeypatch):
    import moira._facade_kernel as facade_kernel
    import moira._kernel_paths as paths

    def unexpected(*_):
        pytest.fail("A default chart looked for an optional planetary SPK")

    monkeypatch.setattr(paths, "find_planetary_kernel", unexpected)
    monkeypatch.setattr(facade_kernel, "SpkReader", unexpected)
    engine = Moira()
    try:
        chart = engine.chart(DATE)
        assert len(chart.planets) == 10 and len(chart.nodes) == 4
        assert {item.ephemeris for item in chart.planets.values()} == {"VSOP87+DE441"}
        assert "Built-in VSOP87+DE441 ready" in engine.get_kernel_status()
        targets = load_targets()
        assert len(targets) == 6
        for target in targets:
            result = asteroid_at(target["name"], 2460409.25, reader=engine._reader)
            assert result.naif_id == target["naif_id"]
            assert math.isfinite(result.longitude)
    finally:
        engine._reader.close()


def test_builtin_coverage_uses_the_split_epoch_and_exclusive_reader_bounds():
    reader = BuiltinEphemerisReader()
    assert reader.coverage_intervals_tdb(0, 8) == ((START, END),)
    for anchor, inside in ((START, TICK), (END, -TICK)):
        assert reader._has_segment_at_tdb_offset(0, 8, anchor, inside)
        assert reader._position_tdb_offset(0, 8, anchor, inside)
        assert reader.position_tdb(0, 8, anchor)
        with pytest.raises(OutOfRangeError):
            reader._position_tdb_offset(0, 8, anchor, -inside)
    with pytest.raises(KeyError):
        reader.position_tdb(10, 2002060, JD)
    with pytest.raises(ValueError, match="finite"):
        reader.position_tdb(0, 8, math.nan)
    reader.close()
    with pytest.raises(RuntimeError, match="closed"):
        reader.position_tdb(0, 8, JD)


def test_pool_keeps_builtin_identity_when_catalog_declares_de441_clock():
    reader = BuiltinEphemerisReader()
    with KernelPool((reader, SimpleNamespace(
        _integration_kernel_identity=_DE441_CATALOG_CLOCK, close=lambda: None,
    ))) as pool:
        assert pool._ephemeris_kernel_identity_at_tdb(JD) is reader._kernel_identity
        assert pool._ephemeris_kernel_identity_at_tdb(START - 1) is None
    with KernelPool((BuiltinEphemerisReader(), SimpleNamespace(
        _integration_kernel_identity=_EphemerisKernelIdentity("DE-0440LE-0440", "DE440", "LE440", -25.936),
        close=lambda: None,
    ))) as pool:
        with pytest.raises(ValueError, match="conflicting planetary ephemeris"):
            pool._ephemeris_kernel_identity_at_tdb(JD)


def test_explicit_path_and_environment_override_the_default(bundled_catalog_only, monkeypatch, tmp_path):
    import moira._facade_kernel as facade_kernel

    selected = []

    def open_optional(path):
        selected.append(path)
        raise FileNotFoundError(path)

    monkeypatch.setattr(facade_kernel, "SpkReader", open_optional)
    env_path = tmp_path / "environment.bsp"
    explicit_path = tmp_path / "explicit.bsp"
    monkeypatch.setenv(KERNEL_PATH_ENV, str(env_path))
    env_engine = Moira()
    explicit_engine = Moira(kernel_path=str(explicit_path))
    assert selected == [env_path, explicit_path]
    assert not env_engine.is_kernel_available()
    assert not explicit_engine.is_kernel_available()
    assert str(explicit_path) in explicit_engine.get_kernel_status()


def test_explicit_de441_and_builtin_agree_at_j2000(bundled_catalog_only):
    path = find_planetary_kernel()
    if path is None or Path(path).name.lower() != "de441.bsp":
        pytest.skip("Official local DE441 is required for the comparison")
    with SpkReader(path) as kernel:
        assert kernel.ephemeris == "DE441"
        reader = BuiltinEphemerisReader()
        for pair in reader._coverage_pairs_tdb():
            if pair in ((1, 199), (2, 299), (399, 301)):
                continue
            a, av = reader.position_and_velocity_tdb(*pair, JD)
            b, bv = kernel.position_and_velocity_tdb(*pair, JD)
            assert math.dist(a, b) < 6e-6
            assert math.dist(av, bv) < 1.25e-4 * .0864
    engine = Moira(kernel_path=str(path))
    try:
        assert engine.planet_at(Body.MOON, JD, jd_tt=JD).ephemeris == "DE441"
    finally:
        engine._reader.close()

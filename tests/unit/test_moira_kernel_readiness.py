from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

import moira._facade_kernel as facade_kernel
import moira._kernel_paths as kernel_paths
import moira.facade as facade


def test_moira_defaults_to_builtin_and_reports_status(monkeypatch) -> None:
    monkeypatch.delenv(kernel_paths.KERNEL_PATH_ENV, raising=False)
    monkeypatch.setattr(kernel_paths, "find_all_small_body_manifests", lambda: [])
    monkeypatch.setattr(facade_kernel, "SpkReader", lambda path: pytest.fail("opened an SPK"))

    engine = facade.Moira()
    try:
        assert engine.is_kernel_available() is True
        assert "Built-in VSOP87+DE441 ready" in engine.get_kernel_status()
    finally:
        engine._reader.close()


def test_kernel_dependent_calls_raise_moira_specific_error_when_missing(monkeypatch) -> None:
    monkeypatch.setattr(
        facade_kernel,
        "SpkReader",
        lambda path: (_ for _ in ()).throw(FileNotFoundError("missing de441")),
    )

    engine = facade.Moira(kernel_path="missing.bsp")
    dt = datetime(2000, 1, 1, 12, 0, tzinfo=timezone.utc)

    with pytest.raises(facade.MissingEphemerisKernelError) as exc:
        engine.chart(dt)

    assert "moira-download-kernels" in str(exc.value)


def test_configure_kernel_path_recovers_when_kernel_becomes_available(monkeypatch) -> None:
    configured_paths: list[Path] = []

    def fake_reader(path):
        configured_paths.append(Path(path))
        if Path(path) == Path("good.bsp"):
            return SimpleNamespace(path=Path("good.bsp"))
        raise FileNotFoundError("missing de441")

    monkeypatch.setattr(facade_kernel, "SpkReader", fake_reader)

    monkeypatch.setattr(kernel_paths, "find_all_small_body_manifests", lambda: [])
    engine = facade.Moira(kernel_path="missing.bsp")
    assert engine.is_kernel_available() is False

    engine.configure_kernel_path("good.bsp")

    assert configured_paths[-1] == Path("good.bsp")
    assert engine.is_kernel_available() is True
    assert engine.kernel_status.startswith("Kernel ")


def test_moira_keeps_planetary_reader_when_supplemental_kernels_need_native_extension(
    monkeypatch,
) -> None:
    fake_reader = SimpleNamespace(path=Path("kernels/de441.bsp"))

    monkeypatch.setattr(facade_kernel, "SpkReader", lambda path: fake_reader)
    monkeypatch.setattr(
        kernel_paths,
        "find_all_small_body_manifests",
        lambda: [Path("kernels/small-body-manifest.json")],
    )
    monkeypatch.setattr(
        facade_kernel,
        "small_body_readers_from_manifest",
        lambda path: (_ for _ in ()).throw(
            ImportError("Moira small-body kernels require the native extension module.")
        ),
    )

    engine = facade.Moira(kernel_path="kernels/de441.bsp")

    assert engine.is_kernel_available() is True
    assert "Kernel ready" in engine.kernel_status
    assert "Supplemental kernels unavailable" in engine.kernel_status

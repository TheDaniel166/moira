"""Packaging boundary checks for optional lunar dependencies."""

from __future__ import annotations

import importlib.util
import sys

import pytest


def test_lunar_module_imports_without_optional_deps(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_import = __import__

    def fake_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name in {"spiceypy", "laspy"} or name.startswith("laspy."):
            raise ImportError(f"missing optional dependency: {name}")
        return real_import(name, globals, locals, fromlist, level)

    # Keep the original module and its exception classes intact for other tests.
    original = importlib.util.find_spec("moira.lunar_limb")
    spec = importlib.util.spec_from_file_location(
        "moira._lunar_extra_probe", original.origin
    )
    lunar_limb = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, lunar_limb)
    monkeypatch.setattr("builtins.__import__", fake_import)
    spec.loader.exec_module(lunar_limb)

    # Orientation must check the extra before it needs a live ephemeris.
    with pytest.raises(ImportError, match=r"moira-astro\[lunar-graze\]"):
        lunar_limb.official_lunar_limb_profile_adjustment(
            2451545.0,
            0.0,
            0.0,
            0.0,
            0.0,
            400000.0,
            reader=object(),
        )

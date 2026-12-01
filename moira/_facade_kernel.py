"""
Internal kernel-readiness mixin for the public Moira facade.

This module holds facade orchestration only. It does not own kernel I/O,
ephemeris math, or public export policy; those remain in ``moira.spk_reader``
and ``moira.facade`` respectively.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

from ._builtin_ephemeris import BuiltinEphemerisReader
from .spk_reader import MissingKernelError, KernelPool, SpkReader, _reader_uses_inpop19a
from ._spk_body_kernel import small_body_readers_from_manifest


def _facade_module() -> Any:
    """Return the loaded public facade module for compatibility globals."""

    return sys.modules[f"{__package__}.facade"]


class KernelFacadeMixin:
    """RITE: The Gatekeeper — the layer that proves a living kernel is present
    before any celestial computation may begin, and routes every public call
    through a consistent reader context.

THEOREM: Mixin that owns kernel discovery, health reporting, reader
         initialisation, and the `__getattribute__` guard that wraps every
         public method call in an active `use_reader_override` context.

RITE OF PURPOSE:
    KernelFacadeMixin enforces the contract that ``moira.Moira`` never
    operates with an identified planetary provider. It selects the built-in
    ephemeris or opens an explicitly configured SPK, surfaces its status, and
    ensures that downstream mixin methods receive a consistent reader
    without needing to manage it themselves.

LAW OF OPERATION:
    Responsibilities:
        - Bind the built-in ephemeris or the explicitly configured SPK on startup.
        - Report kernel presence via ``is_kernel_available`` and
          ``get_kernel_status``.
        - Wrap every non-private public method call in
          ``use_reader_override(self._reader_obj)`` so that engine
          modules see a consistent reader for the duration of the call.
        - Raise ``MissingEphemerisKernelError`` when a computation is
          attempted without a valid kernel.
    Non-responsibilities:
        - Does not own or implement any astronomical computation.
        - Does not manage thread-level concurrency beyond reader routing.
        - Does not make global kernel mutation or reconfiguration safe under
          concurrent request traffic.
    Dependencies:
        - moira.spk_reader.SpkReader
        - moira.facade.use_reader_override (context manager)
    Structural invariants:
        - ``_reader_obj`` is either None or an open reader or reader pool.
        - ``_kernel_init_error`` captures the most recent init failure.
        - ``_supplemental_kernel_init_error`` captures the most recent
          optional supplemental-kernel load failure without blocking the
          planetary reader.
    Concurrency contract:
        - Pure read-only facade calls on a stable initialized instance are
          admitted across threads.
        - Reader override routing gives each public call a consistent active
          reader context.
        - Lifecycle mutation APIs such as kernel reconfiguration remain
          startup/test operations, not live threaded deployment primitives.

Canon: Moira Sovereign Facade Architecture; moira.facade kernel policy.

[MACHINE_CONTRACT v1]
{
    "scope": "class",
    "id": "moira._facade_kernel.KernelFacadeMixin",
    "risk": "high",
    "api": {"frozen": ["is_kernel_available", "get_kernel_status", "kernel_status", "available_kernels", "configure_kernel_path", "download_missing_kernels"], "internal": ["_reader", "_reader_obj", "_try_initialize_reader"]},
    "state": {"mutable": true, "owners": ["_reader_obj", "_kernel_path", "_kernel_init_error", "_supplemental_kernel_init_error"]},
    "effects": {"signals_emitted": [], "io": ["kernel_file_open"], "mutation": "instance_state"},
    "concurrency": {"thread": "pure_computation", "cross_thread_calls": "safe_read_only"},
    "failures": {"policy": "raise"},
    "succession": {"stance": "mixin", "override_points": []},
    "agent": {"autofix": "disallowed", "requires_human_for": ["api_change", "kernel_policy"]}
}
[/MACHINE_CONTRACT]
    """

    def __init__(self, kernel_path: str | None = None) -> None:
        self._kernel_path: str | None = kernel_path
        self._reader_obj: Any | None = None
        self._kernel_init_error: FileNotFoundError | MissingKernelError | None = None
        self._supplemental_kernel_init_error: Exception | None = None

        self._try_initialize_reader()

    def _try_initialize_reader(self) -> None:
        from ._kernel_paths import KERNEL_PATH_ENV

        try:
            path = self._kernel_path
            if path is None:
                path = os.environ.get(KERNEL_PATH_ENV) or None
            primary_reader = BuiltinEphemerisReader() if path is None else SpkReader(Path(path))
            if _reader_uses_inpop19a(primary_reader):
                self._reader_obj = primary_reader
                self._kernel_init_error = None
                self._supplemental_kernel_init_error = None
                return

            found_supplemental = []
            self._supplemental_kernel_init_error = None
            try:
                # Supplemental asteroid/comet kernels are optional. A stale
                # manifest, unsupported shard, or missing native extension
                # must not block the core planetary reader.
                from ._kernel_paths import find_all_small_body_manifests

                # Every small body — asteroids (incl. centaurs and TNOs) and the
                # numbered periodic comets — loads from its sovereign shard
                # manifest, discovered under each kernel search root.
                for manifest_path in find_all_small_body_manifests():
                    found_supplemental.extend(
                        small_body_readers_from_manifest(manifest_path)
                    )
            except Exception as exc:
                self._supplemental_kernel_init_error = exc

            if found_supplemental:
                self._reader_obj = KernelPool._from_initial_readers(
                    (primary_reader, *found_supplemental)
                )
            else:
                self._reader_obj = primary_reader
            self._kernel_init_error = None
        except (FileNotFoundError, MissingKernelError) as exc:
            self._reader_obj = None
            self._kernel_init_error = exc
            self._supplemental_kernel_init_error = None

    def __getattribute__(self, name: str):
        attr = object.__getattribute__(self, name)
        if (
            callable(attr)
            and not name.startswith("_")
            and name not in {
                "is_kernel_available",
                "get_kernel_status",
                "kernel_status",
                "available_kernels",
                "configure_kernel_path",
                "download_missing_kernels",
            }
        ):

            def _wrapped(*args, **kwargs):
                reader = object.__getattribute__(self, "_reader_obj")
                if reader is None:
                    return attr(*args, **kwargs)
                with _facade_module().use_reader_override(reader):
                    return attr(*args, **kwargs)

            return _wrapped
        return attr

    @property
    def _reader(self):
        if self._reader_obj is None:
            self._try_initialize_reader()
        if self._reader_obj is None:
            raise _facade_module().MissingEphemerisKernelError(self.get_kernel_status())
        return self._reader_obj

    def is_kernel_available(self) -> bool:
        if self._reader_obj is not None:
            return True
        self._try_initialize_reader()
        return self._reader_obj is not None

    @property
    def kernel_status(self) -> str:
        return self.get_kernel_status()

    def get_kernel_status(self) -> str:
        facade = _facade_module()
        if self._reader_obj is not None:
            supplemental_note = ""
            if self._supplemental_kernel_init_error is not None:
                supplemental_note = (
                    " Supplemental kernels unavailable: "
                    f"{self._supplemental_kernel_init_error}"
                )
            reader = self._reader_obj
            primary = reader._primary_planetary_reader() if isinstance(reader, KernelPool) else reader
            if isinstance(primary, BuiltinEphemerisReader):
                lower, upper = primary.coverage_intervals_tdb(0, 10)[0]
                return (f"Built-in {primary.ephemeris} ready (JD(TDB) {lower} to {upper})."
                        f"{supplemental_note}")
            if hasattr(reader, "path"):
                return f"Kernel ready: {reader.path}{supplemental_note}"
            return (
                f"Kernel pool ready ({len(self._reader_obj._readers)} readers)"
                f"{supplemental_note}"
            )

        from ._kernel_paths import KERNEL_PATH_ENV

        configured_path = self._kernel_path if self._kernel_path is not None else os.environ.get(KERNEL_PATH_ENV)
        if configured_path is not None:
            base = (
                f"No ephemeris kernel is loaded. Configured path: {configured_path}. "
                f"User kernel directory: {facade.user_kernels_dir()}."
            )
        else:
            base = (
                "The built-in planetary ephemeris is unavailable. "
                f"User kernel directory: {facade.user_kernels_dir()}."
            )
        if self._kernel_init_error is not None:
            base = f"{base} Last load error: {self._kernel_init_error}"
        return (
            f"{base} Run `moira-download-kernels` or configure a kernel path with "
            "`Moira.configure_kernel_path(path)`."
        )

    @property
    def available_kernels(self) -> list[str]:
        facade = _facade_module()
        from ._kernel_paths import PLANETARY_KERNELS

        # Small bodies (asteroids and numbered periodic comets) are no longer
        # single-file kernels; they load from sovereign shard manifests and are
        # reported through the reader pool, not this planetary-file listing.
        return [
            name for name in PLANETARY_KERNELS if facade.find_kernel(name).exists()
        ]

    def configure_kernel_path(self, path: str) -> None:
        self._kernel_path = path
        self._try_initialize_reader()
        if self._reader_obj is None:
            raise _facade_module().MissingEphemerisKernelError(self.get_kernel_status())

    def load_small_body_manifest(self, manifest_path: str | Path) -> None:
        """
        Load sovereign small-body Type 13 shards from a manifest and merge them
        into the active reader pool.

        This enables the fast native Type 13 path for asteroids/comets without
        hacks. Intended for server "fast API" setups and websites.
        """
        from pathlib import Path as _Path
        from .spk_reader import KernelPool

        manifest_path = _Path(manifest_path)
        if not manifest_path.exists():
            raise FileNotFoundError(f"Small body manifest not found: {manifest_path}")

        current_reader = self._reader_obj
        if _reader_uses_inpop19a(current_reader):
            raise ValueError("INPOP19a requires a separate reader for small-body kernels")
        new_kernels = small_body_readers_from_manifest(manifest_path)

        if current_reader is None:
            # No planetary yet — just use the small body ones (unusual but allowed)
            if len(new_kernels) == 1:
                self._reader_obj = new_kernels[0]
            else:
                pool = KernelPool()
                for k in new_kernels:
                    pool.add(k)
                self._reader_obj = pool
        else:
            # Merge into existing pool or reader
            if isinstance(current_reader, KernelPool):
                for k in new_kernels:
                    current_reader.add(k)
            else:
                # Wrap existing reader + new small body kernels into a pool
                pool = KernelPool()
                pool.add(current_reader)
                for k in new_kernels:
                    pool.add(k)
                self._reader_obj = pool

    def download_missing_kernels(self, interactive: bool = False) -> None:
        from .download_kernels import download_missing

        download_missing(interactive=interactive)
        self._try_initialize_reader()

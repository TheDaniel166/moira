"""Serve the compiled VSOP87 states corrected against JPL DE441."""

from __future__ import annotations

import math

from . import moira_native
from .coordinates import Vec3
from .julian import _tt_to_tdb_split, tdb_to_tt
from .spk_reader import (
    MissingKernelError, OutOfRangeError, _BUILTIN_EPHEMERIS_IDENTITY, _EphemerisKernelIdentity,
)


class BuiltinEphemerisReader:
    """RITE: Built-in planetary state reader.

    THEOREM: Resolve split-TDB ICRF states from the compiled planetary tables.

    RITE OF PURPOSE:
        Supply the ordinary planetary reducers with a bounded, identified
        ephemeris through the reader protocol.

    LAW OF OPERATION:
        Native code owns evaluation and Python owns routing, liveness, and
        mapping native status to existing reader exceptions. TT entry points
        retain the split conversion. Explicit TDB methods use km and km/day.
        Calls can run across threads on a live reader. Closing retires the
        instance and does not mutate the shared compiled tables.

    Canon: Built-in planetary ephemeris and Moira native architecture.

    [MACHINE_CONTRACT v1]
    {
      "scope": "class",
      "id": "moira._builtin_ephemeris.BuiltinEphemerisReader",
      "risk": "high",
      "api": {
        "frozen": ["position", "position_and_velocity", "has_segment", "has_segment_at", "coverage", "covered_bodies", "close"],
        "internal": ["_position_tdb_offset", "_position_and_velocity_tdb_offset", "_ephemeris_kernel_identity_at_tdb"]
      },
      "state": {"mutable": true, "owners": ["_closed"]},
      "effects": {"signals_emitted": [], "io": [], "mutation": "instance_state"},
      "concurrency": {"thread": "pure_computation", "cross_thread_calls": "safe_read_only"},
      "failures": {"policy": "raise"},
      "succession": {"stance": "terminal", "override_points": []},
      "agent": {"autofix": "disallowed", "requires_human_for": ["api_change", "kernel_policy"]}
    }
    [/MACHINE_CONTRACT]
    """

    _kernel_identity = _BUILTIN_EPHEMERIS_IDENTITY
    ephemeris = _BUILTIN_EPHEMERIS_IDENTITY.summary_label
    _pairs = (
        *((0, target) for target in range(1, 11)),
        (1, 199), (2, 299), (3, 301), (3, 399), (399, 301),
    )
    _routes = frozenset(_pairs)

    def __init__(self) -> None:
        self._evaluate = getattr(moira_native, "_builtin_ephemeris_state", None)
        bounds = getattr(moira_native, "_builtin_ephemeris_bounds", None)
        if self._evaluate is None or bounds is None:
            raise MissingKernelError("Moira's native extension lacks the built-in ephemeris. Rebuild Moira.")
        self._bounds = bounds()
        self._closed = False

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("built-in ephemeris reader is closed")

    def _position_and_velocity_tdb_offset(
        self, center: int, target: int, epoch: float, offset: float,
    ) -> tuple[Vec3, Vec3]:
        self._ensure_open()
        status, position, velocity = self._evaluate(center, target, epoch, offset)
        if status == 0:
            return position, velocity
        if status == 1:
            raise KeyError((center, target))
        if status == 2:
            lower, upper = self._bounds
            raise OutOfRangeError(
                f"Built-in {self.ephemeris} covers JD(TDB) {lower} through {upper}.",
                out_of_range_times=True,
            )
        raise ValueError("Built-in ephemeris requires a finite two-part TDB epoch.")

    def _position_tdb_offset(self, center: int, target: int, epoch: float, offset: float) -> Vec3:
        return self._position_and_velocity_tdb_offset(center, target, epoch, offset)[0]

    def position_tdb(self, center: int, target: int, epoch: float) -> Vec3:
        """Return position at a TDB Julian date in ICRF km."""
        return self._position_tdb_offset(center, target, epoch, 0.0)

    def position_and_velocity_tdb(self, center: int, target: int, epoch: float) -> tuple[Vec3, Vec3]:
        """Return position and velocity at a TDB date in ICRF km and km/day."""
        return self._position_and_velocity_tdb_offset(center, target, epoch, 0.0)

    def position(self, center: int, target: int, jd: float) -> Vec3:
        """Return position at a TT Julian date in ICRF km."""
        return self._position_tdb_offset(center, target, *_tt_to_tdb_split(jd))

    def position_and_velocity(self, center: int, target: int, jd: float) -> tuple[Vec3, Vec3]:
        """Return position and velocity at a TT date in ICRF km and km/day."""
        return self._position_and_velocity_tdb_offset(center, target, *_tt_to_tdb_split(jd))

    def has_segment(self, center: int, target: int) -> bool:
        """Return whether a compiled route is available."""
        self._ensure_open()
        return (center, target) in self._routes

    def _has_segment_at_tdb_offset(self, center: int, target: int, epoch: float, offset: float) -> bool:
        lower, upper = self._bounds
        return (self.has_segment(center, target) and math.isfinite(epoch) and math.isfinite(offset)
                and (epoch - lower) + offset >= 0.0 and (epoch - upper) + offset <= 0.0)

    def has_segment_at_tdb(self, center: int, target: int, epoch: float) -> bool:
        """Return whether the route is covered at a TDB date."""
        return self._has_segment_at_tdb_offset(center, target, epoch, 0.0)

    def has_segment_at(self, center: int, target: int, jd: float) -> bool:
        """Return whether the route is covered at a TT date."""
        return self._has_segment_at_tdb_offset(center, target, *_tt_to_tdb_split(jd))

    def coverage_intervals_tdb(self, center: int, target: int) -> tuple[tuple[float, float], ...]:
        """Return the exact closed TDB interval for a supported route."""
        return (self._bounds,) if self.has_segment(center, target) else ()

    def coverage(self) -> dict[tuple[int, int], tuple[float, float]]:
        """Return TT coverage for the existing reader protocol."""
        self._ensure_open()
        lower, upper = self._bounds
        return dict.fromkeys(self._pairs, (tdb_to_tt(lower), tdb_to_tt(upper)))

    def covered_bodies(self) -> frozenset[int]:
        """Return the target IDs served by this reader."""
        self._ensure_open()
        return frozenset(target for _, target in self._pairs)

    def _coverage_pairs_tdb(self) -> tuple[tuple[int, int], ...]:
        self._ensure_open()
        return self._pairs

    def _ephemeris_kernel_identity_at_tdb(self, epoch: float) -> _EphemerisKernelIdentity | None:
        return self._kernel_identity if self.has_segment_at_tdb(0, 10, epoch) else None

    def close(self) -> None:
        """Retire this reader instance."""
        self._closed = True

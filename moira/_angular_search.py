"""Shared source binding and coverage evidence for locational angular searches."""

from __future__ import annotations

import math
from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache
from types import SimpleNamespace

from ._ephemeris_time import _bind_ephemeris_time
from ._event_search.astronomy import AstronomyEnclosures
from ._event_search.budgets import WorkMeter
from ._event_search.intervals import EnclosureUnavailable
from ._event_search.resources import borrow_reader
from .constants import Body
from .julian import julian_day
from .spk_reader import OutOfRangeError, get_reader

_CLOCK_START = julian_day(1900, 1, 1)
_CLOCK_END = julian_day(2101, 1, 1)


@dataclass(frozen=True, slots=True)
class AngularSearchGap:
    """Closed UT1 interval without sufficient evidence for the stated reason."""

    lower_jd_ut1: float
    upper_jd_ut1: float
    reason: str


@dataclass(frozen=True, slots=True)
class AngularSearchEvidence:
    """SHA-256 receipts from the SPK records used and request work counts."""

    spk_source_sha256: tuple[str, ...]
    evaluations: int
    reader_calls: int


def clock_epoch_is_valid(jd_ut1: float) -> bool:
    """Whether a finite UT1 epoch is in the supported clock domain."""
    return not isinstance(jd_ut1, bool) and _CLOCK_START <= jd_ut1 < _CLOCK_END


def validate_search(body: str, start: float, end: float, *, max_days: float) -> None:
    """Check the source-admitted ordinary planets and finite modern clock domain."""
    if body not in Body.ALL_PLANETS:
        raise ValueError("body must be the Sun, Moon, or an admitted ordinary planet")
    if not all(math.isfinite(x) and not isinstance(x, bool) for x in (start, end)):
        raise ValueError("search epochs must be finite JD UT1 values")
    if not _CLOCK_START <= start < end < _CLOCK_END or end - start > max_days:
        raise ValueError(f"search requires a positive interval of at most {max_days:g} days in 1900–2100 UT1")


def clipped_clock_window(lower: float, upper: float) -> tuple[float, float]:
    """Bound optional numerical witness padding to admitted UT1 epochs."""
    return max(lower, _CLOCK_START), min(upper, math.nextafter(_CLOCK_END, -math.inf))


@contextmanager
def source_search(reader, stage):
    """Pin the planetary reader routes for one request, metering point and interval work."""
    limits = SimpleNamespace(max_evaluations=12000, max_reader_calls=100000,
                             max_root_iterations=12000, max_subdivisions=6000)
    meter = WorkMeter(limits, kinds=("evaluations", "reader_calls", "root_iterations", "subdivisions"))
    meter.stage = stage
    with borrow_reader(get_reader() if reader is None else reader, meter) as bound:
        epoch = lru_cache(maxsize=4096)(lambda jd: _bind_ephemeris_time(jd, bound))
        yield AstronomyEnclosures(SimpleNamespace(reader=bound, epoch=epoch, meter=meter))


def source_evidence(astronomy) -> AngularSearchEvidence:
    """Report only sources actually used by the interval evaluator."""
    return AngularSearchEvidence(tuple(sorted(astronomy.records.sources)),
                                 astronomy.meter.counts["evaluations"], astronomy.meter.counts["reader_calls"])


def tt_bounds(astronomy, lower: float, upper: float):
    """Enclose UT1-to-TT and retain source holes even inside the requested window."""
    def identity(jd):
        try:
            return astronomy.context.epoch(jd).identity
        except OutOfRangeError:
            return None

    a, b = identity(lower), identity(upper)
    can_split = upper - lower > 1.0 / 1440.0
    if a is None or b is None:
        if can_split and (a is not None or b is not None or identity((lower + upper) / 2.0) is not None):
            raise EnclosureUnavailable("ephemeris_coverage_requires_subdivision")
        raise EnclosureUnavailable("ephemeris_coverage_unavailable")
    if a != b:
        raise EnclosureUnavailable("clock_identity_requires_subdivision")
    try:
        tt = astronomy.tt(lower, upper)
    except OutOfRangeError as exc:
        reason = "ephemeris_coverage_requires_subdivision" if can_split else "ephemeris_coverage_unavailable"
        raise EnclosureUnavailable(reason) from exc
    if not _CLOCK_START <= tt.lo <= tt.hi < _CLOCK_END:
        if lower < upper and tt.lo < _CLOCK_END and tt.hi >= _CLOCK_START:
            raise EnclosureUnavailable("tt_frame_boundary_requires_subdivision")
        raise EnclosureUnavailable("tt_frame_outside_1900_2100")
    return tt


def source_error_reason(exc: Exception) -> str:
    """Classify a numerical or source-coverage refusal without file-system details."""
    if isinstance(exc, OutOfRangeError):
        return "ephemeris_coverage_unavailable"
    return str(exc)


def require_interval_geometry(exc: ValueError) -> None:
    """Distinguish a subdividable interval singularity from an input or code error."""
    if not any(kind in str(exc) for kind in (
        "interval denominator", "square-root interval", "inverse cosine interval",
    )):
        raise exc
    raise EnclosureUnavailable("singular_interval_geometry_requires_subdivision") from exc

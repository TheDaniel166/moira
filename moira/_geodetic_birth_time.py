"""Birth-time ranges for fixed-obliquity tropical Geodetic angular contacts."""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal

from ._angular_search import (
    AngularSearchEvidence,
    AngularSearchGap,
    require_interval_geometry,
    source_error_reason,
    source_evidence,
    source_search,
    tt_bounds,
    validate_search,
)
from ._event_search.astronomy import longitude_differential
from ._event_search.intervals import EnclosureUnavailable, Interval
from .coordinates import icrf_to_ecliptic
from .geodetic import geodetic_geometry, geodetic_mc
from .obliquity import true_obliquity
from .planets import planet_at
from .spk_reader import KernelReader, OutOfRangeError

_Angle = Literal["MC", "IC", "ASC", "DSC"]
_SOURCE_FAILURES = (EnclosureUnavailable, OutOfRangeError)
_MIN_CELL_DAYS = 60.0 / 86400.0
_DEFAULT_RANGE_MARGIN_DEG = 1e-3


@dataclass(frozen=True, slots=True)
class GeodeticLongitudeCell:
    """One source-bounded UT1 cell and its locally lifted tropical range.

    Outer endpoints enclose all serving longitudes. The optional inner arc
    is attained on a continuous source branch. Each point witness records a
    UT1 sample and its canonical forward longitude. The rate bounds
    are degrees per UT1 day and show where the motion can reverse.
    """

    lower_jd_ut1: float
    upper_jd_ut1: float
    outer_arc_deg: tuple[float, float]
    attained_arc_deg: tuple[float, float] | None
    point_witnesses: tuple[tuple[float, float], ...]
    rate_bounds_deg_per_day: tuple[float, float]


@dataclass(frozen=True, slots=True)
class GeodeticBirthTimeLoci:
    """Possible tropical Geodetic loci over one explicitly resolved UT1 interval."""

    body: str
    obliquity_deg: float
    range_margin_deg: float
    requested_jd_ut1: tuple[float, float]
    cells: tuple[GeodeticLongitudeCell, ...]
    gaps: tuple[AngularSearchGap, ...]
    evidence: AngularSearchEvidence

    @property
    def complete(self) -> bool:
        """Whether an outer bound covers the entire requested time range."""
        return not self.gaps


@dataclass(frozen=True, slots=True)
class GeodeticBirthTimeMembership:
    """Forward Geodetic angle and its status over the requested interval."""

    angle: _Angle
    longitude_deg: float | None
    status: Literal["possible", "outside", "indeterminate"]
    reason: str


def _lift(value, reference):
    return value + 360.0 * round((reference - value) / 360.0)


def _contain(arc, longitude):
    middle = (arc[0] + arc[1]) / 2.0
    turn = 360.0 * round((middle - longitude) / 360.0)
    # Lifting a small longitude to 360° first can erase a deciding difference.
    return math.fsum((longitude, turn, -arc[0])) >= 0.0 >= math.fsum((longitude, turn, -arc[1]))


def _longitude(astronomy, body, a, b, reference):
    tt = tt_bounds(astronomy, a, b)
    try:
        vector = astronomy.coordinates_tt(body, tt.lo, tt.hi, False)[1]
        longitude = longitude_differential(vector, reference)
        return longitude, astronomy.clock.jet(a, b)
    except _SOURCE_FAILURES:
        raise
    except ValueError as exc:
        require_interval_geometry(exc)


def _probe_range(enclose, point, a, b):
    mid = (a + b) / 2.0
    reference = point(mid)
    angle, clock = enclose(a, b, reference)
    rate = angle.rate * clock.rate
    smooth = angle.centered and clock.centered
    monotone = smooth and (rate.lo > 0.0 or rate.hi < 0.0)
    times = (a, b) if monotone else (a, mid, b)
    point_values = tuple((jd, point(jd)) for jd in times)
    if any(not _contain((angle.value.lo, angle.value.hi), value) for _, value in point_values):
        raise EnclosureUnavailable("point_reducer_outside_longitude_enclosure")
    return angle.value, rate, smooth, monotone, reference, point_values


def _range_cell(enclose, a, b, probe):
    outer, rate, smooth, monotone, reference, point_values = probe
    bounds = tuple(enclose(jd, jd, reference)[0].value for jd, _ in point_values)
    if any(not _contain((box.lo, box.hi), value) for (_, value), box in zip(point_values, bounds)):
        raise EnclosureUnavailable("point_reducer_outside_longitude_enclosure")

    if monotone:
        lo = max(outer.lo, min(box.lo for box in bounds))
        hi = min(outer.hi, max(box.hi for box in bounds))
        if lo > hi:
            raise EnclosureUnavailable("inconsistent_monotone_longitude_enclosure")
        outer = Interval(lo, hi)
    inner_lo = min(box.hi for box in bounds)
    inner_hi = max(box.lo for box in bounds)
    inner = (inner_lo, inner_hi) if smooth and inner_lo <= inner_hi else None
    return GeodeticLongitudeCell(a, b, (outer.lo, outer.hi), inner, point_values, (rate.lo, rate.hi))


def _cover_range(enclose, point, start, end, meter, range_margin_deg):
    count = math.ceil((end - start) * 2.0)
    boundaries = [start + (end - start) * i / count for i in range(count)] + [end]
    cells, gaps = [], []
    for lower, upper in zip(boundaries, boundaries[1:]):
        stack = [(lower, upper)]
        reference = None
        observed_lo, observed_hi = math.inf, -math.inf
        while stack:
            a, b = stack.pop()
            mid = (a + b) / 2.0
            reason = None
            can_split = b - a > _MIN_CELL_DAYS and a < mid < b
            cell = None
            try:
                probe = _probe_range(enclose, point, a, b)
                outer, _, _, monotone, _, point_values = probe
                if reference is None:
                    reference = point_values[0][1]
                for _, longitude in point_values:
                    lifted = _lift(longitude, reference)
                    observed_lo = min(observed_lo, lifted)
                    observed_hi = max(observed_hi, lifted)
                # Refine cells that can still change a half-day range extreme.
                # Point values guide subdivision only. Every retained cell
                # keeps its own source enclosure and continuity evidence.
                center = (outer.lo + outer.hi) / 2.0
                shift = 360 * round((reference - center) / 360)
                overhang = max(observed_lo - (outer.lo + shift), (outer.hi + shift) - observed_hi)
                split = can_split and not monotone and overhang > range_margin_deg
                if not split:
                    cell = _range_cell(enclose, a, b, probe)
            except _SOURCE_FAILURES as exc:
                reason = source_error_reason(exc)
                if isinstance(exc, OutOfRangeError):
                    # Recover accessible parts on either side of a known gap.
                    reachable = False
                    for sample in (a, mid, b):
                        try:
                            point(sample)
                        except OutOfRangeError:
                            continue
                        reachable = True
                        break
                    split = can_split and reachable
                else:
                    split = can_split and any(
                        word in reason for word in ("requires_split", "subdivision", "norm_", "denominator")
                    )
            if split:
                meter.tick("subdivisions")
                stack.extend(((mid, b), (a, mid)))
            elif cell is not None:
                cells.append(cell)
            else:
                gaps.append(AngularSearchGap(a, b, reason))
    return tuple(cells), tuple(gaps)


def geodetic_birth_time_loci(
    body: str,
    start_jd_ut1: float,
    end_jd_ut1: float,
    *,
    obliquity: float,
    range_margin_deg: float = _DEFAULT_RANGE_MARGIN_DEG,
    reader: KernelReader | None = None,
) -> GeodeticBirthTimeLoci:
    """Bound one apparent tropical longitude over a resolved birth-time window.

    Endpoints are inclusive and supplied as JD UT1. The caller resolves civil
    dates, gaps, time zones, and date-line conventions before this call.
    Search admits up to 31 days in 1900–2100. The location geometry uses the
    caller's fixed obliquity. The mover's apparent longitude is of date.
    The range margin controls refinement of the outer enclosure. A one-minute
    cell floor can retain wider bounds, so examine the returned arcs directly.
    """
    validate_search(body, start_jd_ut1, end_jd_ut1, max_days=31.0)
    if not math.isfinite(obliquity) or not 22.0 <= obliquity <= 25.0:
        raise ValueError("obliquity must be in [22, 25]")
    if not math.isfinite(range_margin_deg) or not 0.0 < range_margin_deg <= 0.05:
        raise ValueError("range_margin_deg must be in (0, 0.05]")
    with source_search(reader, "geodetic_birth_time_loci") as astronomy:
        @lru_cache(maxsize=4096)
        def point(jd):
            astronomy.meter.tick("evaluations")
            epoch = astronomy.context.epoch(jd)
            xyz = planet_at(body, jd, reader=astronomy.reader, jd_tt=epoch.epoch_tt, frame="cartesian")
            return icrf_to_ecliptic((xyz.x, xyz.y, xyz.z), true_obliquity(epoch.epoch_tt))[0]

        @lru_cache(maxsize=4096)
        def enclose(a, b, reference):
            return _longitude(astronomy, body, a, b, reference)

        cells, gaps = _cover_range(enclose, point, start_jd_ut1, end_jd_ut1, astronomy.meter,
                                   range_margin_deg)
        return GeodeticBirthTimeLoci(body, obliquity, range_margin_deg, (start_jd_ut1, end_jd_ut1),
                                    cells, gaps, source_evidence(astronomy))


def geodetic_birth_time_membership(
    loci: GeodeticBirthTimeLoci,
    latitude_deg: float,
    longitude_deg: float,
    angle: _Angle,
) -> GeodeticBirthTimeMembership:
    """Evaluate a place on the possible tropical zodiacal angular loci.

    A forward point or attained arc establishes possible. Only complete
    outer coverage can establish outside. An undefined local horizon,
    missing coverage or a bound margin can leave membership indeterminate.
    """
    if angle not in ("MC", "IC", "ASC", "DSC"):
        raise ValueError("angle must be MC, IC, ASC, or DSC")
    if not math.isfinite(latitude_deg) or not -90.0 <= latitude_deg <= 90.0:
        raise ValueError("latitude_deg must be in [-90, 90]")
    if angle in ("MC", "IC"):
        target = (geodetic_mc(longitude_deg) + (180.0 if angle == "IC" else 0.0)) % 360.0
    else:
        geometry = geodetic_geometry(longitude_deg, latitude_deg, loci.obliquity_deg)
        if geometry.asc_deg is None:
            return GeodeticBirthTimeMembership(angle, None, "indeterminate", geometry.status)
        target = (geometry.asc_deg + (180.0 if angle == "DSC" else 0.0)) % 360.0

    target_remainder = math.remainder(target, 360.0)
    for cell in loci.cells:
        if any(math.remainder(longitude, 360.0) == target_remainder
               for _, longitude in cell.point_witnesses):
            return GeodeticBirthTimeMembership(angle, target, "possible", "forward_point")
        if cell.attained_arc_deg is not None and _contain(cell.attained_arc_deg, target):
            return GeodeticBirthTimeMembership(angle, target, "possible", "attained_longitude_arc")
    if loci.gaps:
        return GeodeticBirthTimeMembership(angle, target, "indeterminate", "ephemeris_or_range_gap")
    if any(_contain(cell.outer_arc_deg, target) for cell in loci.cells):
        return GeodeticBirthTimeMembership(angle, target, "indeterminate", "longitude_enclosure_margin")
    return GeodeticBirthTimeMembership(angle, target, "outside", "excluded_by_all_source_bounds")

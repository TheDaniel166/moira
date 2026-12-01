"""Birth-time enclosures for signed aspects and midpoint axes on the Geodetic grid."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from itertools import islice
from typing import Literal

from ._angular_search import AngularSearchEvidence, AngularSearchGap, source_evidence, source_search
from ._event_search.intervals import EnclosureUnavailable, Interval
from ._geodetic_birth_time import (
    _DEFAULT_RANGE_MARGIN_DEG,
    GeodeticBirthTimeLoci,
    GeodeticBirthTimeMembership,
    GeodeticLongitudeCell,
    _body_direction_at,
    _contain,
    _cover_range,
    _forward_grid_angle,
    _longitude_enclosures,
    _longitude_display,
    _matches_forward_point,
    _range_membership,
    _signed_exact_longitude,
    _validate_window,
    geodetic_birth_time_loci,
)
from .aspect_angle_lines import _ANGLES, _ASPECTS, Angle, _validate_aspect_angles
from .midpoint_angle_lines import _exact_ecliptic_projection, _projected_angle, _projected_midpoint, _selection
from .spk_reader import KernelReader

_Endpoint = Literal["near", "far", "unoriented"]
_Orientation = _Endpoint | Literal["indeterminate"]
_HALF = Fraction(1, 2)
_OPPOSITE = {"near": "far", "far": "near", "unoriented": "unoriented", "indeterminate": "indeterminate"}


@dataclass(frozen=True, slots=True)
class GeodeticAspectBirthTimeBranch:
    """Tropical longitude cells for one signed angle-minus-body offset."""

    signed_aspect_deg: int
    cells: tuple[GeodeticLongitudeCell, ...]


@dataclass(frozen=True, slots=True)
class GeodeticAspectBirthTimeLoci:
    """Signed aspect ranges with the single-body source coverage and receipt."""

    source: GeodeticBirthTimeLoci
    branches: tuple[GeodeticAspectBirthTimeBranch, ...]

    @property
    def complete(self) -> bool:
        """Whether every signed branch has outer bounds for the whole window."""
        return self.source.complete


@dataclass(frozen=True, slots=True)
class GeodeticMidpointAxisCell:
    """Two locally lifted antipodal rays and their first ray's endpoint roles.

    Witness roles are aligned with the equal UT1 witness times of the two
    rays. The whole-cell role is indeterminate if a near/far switch cannot
    be excluded. Both ray bounds apply throughout that cell.
    """

    rays: tuple[GeodeticLongitudeCell, GeodeticLongitudeCell]
    first_ray_role: _Orientation
    first_ray_witness_roles: tuple[_Endpoint, ...]


@dataclass(frozen=True, slots=True)
class GeodeticMidpointBirthTimeLoci:
    """Ranges of a two-body midpoint axis evaluated on one common time domain."""

    pair: tuple[str, str]
    obliquity_deg: float
    range_margin_deg: float
    requested_jd_ut1: tuple[float, float]
    cells: tuple[GeodeticMidpointAxisCell, ...]
    gaps: tuple[AngularSearchGap, ...]
    evidence: AngularSearchEvidence

    @property
    def complete(self) -> bool:
        """Whether the axis has outer coverage for the whole requested window."""
        return not self.gaps


def _directed_float(value: Fraction, *, upward: bool) -> float:
    rounded = float(value)
    if upward and rounded < value:
        return math.nextafter(rounded, math.inf)
    if not upward and rounded > value:
        return math.nextafter(rounded, -math.inf)
    return rounded


def _affine_cell(cell, scale, offset, witnesses):
    def bounds(arc, shift, *, inward=False):
        return (
            _directed_float(Fraction(arc[0]) * scale + shift, upward=inward),
            _directed_float(Fraction(arc[1]) * scale + shift, upward=not inward),
        )

    outer = bounds(cell.outer_arc_deg, offset)
    attained = None
    if cell.attained_arc_deg is not None:
        lo, hi = bounds(cell.attained_arc_deg, offset, inward=True)
        if lo <= hi:
            attained = (lo, hi)
    return GeodeticLongitudeCell(
        cell.lower_jd_ut1, cell.upper_jd_ut1, outer, attained,
        tuple((jd, _signed_exact_longitude(scale * value + offset)) for jd, value in witnesses),
        bounds(cell.rate_bounds_deg_per_day, 0),
    )


def geodetic_aspect_birth_time_loci(
    body: str, start_jd_ut1: float, end_jd_ut1: float, *, obliquity: float,
    aspects: Sequence[int] = _ASPECTS, range_margin_deg: float = _DEFAULT_RANGE_MARGIN_DEG,
    reader: KernelReader | None = None,
) -> GeodeticAspectBirthTimeLoci:
    """Shift the single-body longitude bounds by both signs of each aspect.

    Accept a closed UT1 window of up to 31 days in 1900–2100. The aspect
    magnitudes are 60°, 90° and 120°. Bounds stay locally lifted and witnesses
    use signed tropical degrees. An offset preserves source gaps and rates.
    """
    error = "aspects must select distinct values from 60, 90, and 120"
    try:
        aspects = tuple(islice(aspects, len(_ASPECTS) + 1))
    except TypeError as exc:
        raise ValueError(error) from exc
    if len(aspects) > len(_ASPECTS) or any(aspect not in _ASPECTS for aspect in aspects):
        raise ValueError(error)
    _validate_aspect_angles(aspects, _ANGLES)
    source = geodetic_birth_time_loci(body, start_jd_ut1, end_jd_ut1, obliquity=obliquity,
                                      range_margin_deg=range_margin_deg, reader=reader)
    branches = []
    for aspect in _ASPECTS:
        if aspect in aspects:
            for offset in (-aspect, aspect):
                cells = tuple(_affine_cell(cell, 1, offset, (
                    (jd, Fraction(value)) for jd, value in cell.point_witnesses
                )) for cell in source.cells)
                branches.append(GeodeticAspectBirthTimeBranch(offset, cells))
    return GeodeticAspectBirthTimeLoci(source, tuple(branches))


def _lift_exact(value: Fraction, reference: Fraction) -> Fraction:
    return value + 360 * round((reference - value) / 360)


def _axis_orientation(phase: Interval, axis_turns: int) -> _Orientation:
    turns = round((phase.lo + phase.hi) / 720.0)
    lower, upper = 360 * turns - 180, 360 * turns + 180
    if lower < phase.lo <= phase.hi < upper:
        return "far" if (axis_turns + turns) % 2 else "near"
    if phase.lo == phase.hi and phase.lo in (lower, upper):
        return "unoriented"
    return "indeterminate"


def _midpoint_sample_at(astronomy, pair, jd):
    directions = []
    for body in pair:
        xyz, obliquity = _body_direction_at(astronomy, body, jd)
        direction, status = _exact_ecliptic_projection(xyz, obliquity)
        if direction is None:
            raise EnclosureUnavailable(f"midpoint_{status}_requires_subdivision")
        directions.append(direction)
    left, right = directions
    midpoint, opposition = _projected_midpoint(left, right)
    return (_projected_angle(*left), _projected_angle(*right)), midpoint, opposition


def geodetic_midpoint_birth_time_loci(
    pair: tuple[str, str], start_jd_ut1: float, end_jd_ut1: float, *, obliquity: float,
    range_margin_deg: float = _DEFAULT_RANGE_MARGIN_DEG, reader: KernelReader | None = None,
) -> GeodeticMidpointBirthTimeLoci:
    """Bound both rays of an ordinary-body midpoint on a closed UT1 window.

    The common-TT sum of continuous apparent tropical longitude lifts is
    the doubled midpoint, modulo 360°. Both endpoints stay valid through
    opposition. Branch roles are established by a separate phase enclosure.
    A role can remain indeterminate at the one-minute cell floor. A direct
    witness at exact opposition marks both endpoints as unoriented.
    """
    (selected,), _ = _selection((pair,), _ANGLES)
    for body in selected:
        _validate_window(body, start_jd_ut1, end_jd_ut1, obliquity, range_margin_deg)
    with source_search(reader, "geodetic_midpoint_birth_time_loci") as astronomy:
        @lru_cache(maxsize=4096)
        def sample(jd):
            return _midpoint_sample_at(astronomy, selected, jd)

        def point(jd):
            _, midpoint, _ = sample(jd)
            return _longitude_display(_signed_exact_longitude(2 * midpoint))

        @lru_cache(maxsize=4096)
        def paired_enclosure(a, b, reference):
            (first, second), _, _ = sample((a + b) / 2.0)
            subjects = ((selected[0], float(first)), (selected[1], float(second)))
            (left, right), clock = _longitude_enclosures(astronomy, subjects, a, b)
            turns = round((Fraction(reference) - first - second) / 360)
            doubled = left + right + 360 * turns
            if (math.fsum((doubled.value.lo, -reference, 180.0)) <= 0.0
                    or math.fsum((doubled.value.hi, -reference, -180.0)) >= 0.0):
                raise EnclosureUnavailable("midpoint_axis_branch_requires_subdivision")
            return doubled, clock, right - left, turns

        def enclose(a, b, reference):
            doubled, clock, _, _ = paired_enclosure(a, b, reference)
            return doubled, clock

        def axis_witnesses(a, b, turns):
            middle = (a + b) / 2.0
            (first, second), _, _ = sample(middle)
            for jd in dict.fromkeys((a, middle, b)):
                (left, right), midpoint, opposition = sample(jd)
                local_sum = _lift_exact(left, first) + _lift_exact(right, second) + 360 * turns
                doubled = 2 * midpoint
                ray_turns = round((local_sum - doubled) / 360)
                role = "unoriented" if opposition else ("far" if ray_turns % 2 else "near")
                yield jd, doubled + 360 * ray_turns, role

        def refine(a, b, reference):
            _, clock, phase, turns = paired_enclosure(a, b, reference)
            if _axis_orientation(phase.value, turns) != "indeterminate":
                return False
            if phase.centered and clock.centered and (phase.rate.lo > 0.0 or phase.rate.hi < 0.0):
                return True
            # Point roles may guide subdivision. Only the phase enclosure
            # assigns a role to the entire cell.
            return len({role for _, _, role in axis_witnesses(a, b, turns)}) > 1

        doubled_cells, gaps = _cover_range(
            enclose, point, start_jd_ut1, end_jd_ut1, astronomy.meter, 2 * range_margin_deg, refine=refine,
        )
        cells = []
        for cell in doubled_cells:
            a, b = cell.lower_jd_ut1, cell.upper_jd_ut1
            _, _, phase, turns = paired_enclosure(a, b, point((a + b) / 2.0))
            samples = tuple(axis_witnesses(a, b, turns))
            witnesses = tuple((jd, value) for jd, value, _ in samples)
            cells.append(GeodeticMidpointAxisCell(
                (_affine_cell(cell, _HALF, 0, witnesses), _affine_cell(cell, _HALF, 180, witnesses)),
                _axis_orientation(phase.value, turns), tuple(role for _, _, role in samples),
            ))
        return GeodeticMidpointBirthTimeLoci(selected, obliquity, range_margin_deg, (start_jd_ut1, end_jd_ut1),
                                            tuple(cells), gaps, source_evidence(astronomy))


def geodetic_aspect_birth_time_membership(
    loci: GeodeticAspectBirthTimeLoci, latitude_deg: float, longitude_deg: float,
    angle: Angle, *, signed_aspect_deg: int,
) -> GeodeticBirthTimeMembership:
    """Test a site's signed tropical angle against one signed aspect branch."""
    branch = next((branch for branch in loci.branches if branch.signed_aspect_deg == signed_aspect_deg), None)
    if branch is None:
        raise ValueError("signed_aspect_deg must select a branch in the result")
    target, issue = _forward_grid_angle(latitude_deg, longitude_deg, angle, loci.source.obliquity_deg, signed=True)
    if issue is not None:
        return GeodeticBirthTimeMembership(angle, None, "indeterminate", issue)
    return _range_membership(branch.cells, loci.source.gaps, angle, target)


def geodetic_midpoint_birth_time_membership(
    loci: GeodeticMidpointBirthTimeLoci, latitude_deg: float, longitude_deg: float,
    angle: Angle, *, endpoint: _Endpoint | Literal["axis"] = "axis",
) -> GeodeticBirthTimeMembership:
    """Test a site's signed tropical angle against the axis or one endpoint role.

    An attained arc proves a role only if the role holds throughout its cell.
    In a role-indeterminate cell, a matching timed witness can still prove
    the requested role. Otherwise an overlapping outer arc is indeterminate.
    """
    if endpoint not in ("axis", "near", "far", "unoriented"):
        raise ValueError("endpoint must be axis, near, far, or unoriented")
    target, issue = _forward_grid_angle(latitude_deg, longitude_deg, angle, loci.obliquity_deg, signed=True)
    if issue is not None:
        return GeodeticBirthTimeMembership(angle, None, "indeterminate", issue)
    eligible = []
    unresolved = False
    for cell in loci.cells:
        roles = cell.first_ray_witness_roles
        for ray, role, witnesses in (
            (cell.rays[0], cell.first_ray_role, roles),
            (cell.rays[1], _OPPOSITE[cell.first_ray_role], tuple(_OPPOSITE[name] for name in roles)),
        ):
            if endpoint == "axis" or endpoint == role:
                eligible.append(ray)
            elif role == "indeterminate":
                if any(name == endpoint and _matches_forward_point(value, target)
                       for (_, value), name in zip(ray.point_witnesses, witnesses, strict=True)):
                    return GeodeticBirthTimeMembership(angle, _longitude_display(target), "possible", "forward_point")
                unresolved |= _contain(ray.outer_arc_deg, target)
    result = _range_membership(eligible, loci.gaps, angle, target)
    if result.status == "outside" and unresolved:
        return GeodeticBirthTimeMembership(angle, _longitude_display(target), "indeterminate", "midpoint_role_unresolved")
    return result

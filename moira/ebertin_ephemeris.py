"""Ebertin's annual graphic ephemeris in apparent tropical longitude.

Ebertin's Fehling plate in *Kosmopathie* (pp. 115–116, Figs. 3–4) folds
longitude into 45° and overlays horizontal radix lines on the moving
tracks. His Argentina example also reads meetings of two moving tracks.
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from itertools import combinations
from math import ceil, isfinite
from numbers import Real
from typing import Literal

from ._fixed_aspect_search import _ContactBracket, _delta, _FixedPass, _FixedScanPolicy, _FixedScanResult, _scan_fixed_aspects
from .constants import Body
from .ebertin import EbertinCosmogram, _display_longitude
from .midpoints import _midpoint
from .spk_reader import KernelReader, get_reader
from .stations import find_stations
from .transits import _resolve_longitude, find_lunar_phases

__all__ = [
    "EbertinGraphicCrossing", "EbertinGraphicEphemeris", "EbertinGraphicLine",
    "EbertinGraphicLunation", "EbertinGraphicPoint", "EbertinGraphicTrack",
    "ebertin_graphic_ephemeris",
]

_BRANCHES = tuple(range(0, 360, 45))
_AXIS_BRANCHES = tuple(range(0, 360, 90))
_TargetKind = Literal["moving", "moving_midpoint", "natal", "midpoint"]
_PLANETS = tuple(Body.ALL_PLANETS)
_DEFAULT_MOVERS = tuple(body for body in _PLANETS if body != Body.MOON)
_TIME_TOLERANCE = 0.05 / 86400
_ANGLE_TOLERANCE = 1e-7
_APPROACH_DEG = 1.0
_MAX_PLOT_INTERVALS = 20_000
_MAX_SCAN_EVALUATIONS = 2_000_000
_SOURCES = (
    "https://www.imagomundi.biz/wp-content/uploads/2019/10/PPY9-Kosmopathie.pdf#page=142",
    "https://www.astro.com/astrologie/hue150302_g.htm?lang=s&nho2=2&nhor=1",
)
_HALF_SUM_SOURCE = "https://www.scribd.com/document/929959083/The-Combination-of-Stellar-Influences-Ebertin-Reinhold-Z-Library"


def _fold(longitude: float) -> float:
    return longitude % 45


def _finite(value: Real, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be finite")
    try:
        number = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} must be finite") from exc
    if not isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def _plot_interval(
    start_jd_ut1: float, end_jd_ut1: float, plot_step_days: float,
) -> tuple[float, float, float, tuple[float, ...]]:
    """Resolve a closed UT1 interval and its independent plotting grid."""
    start = _finite(start_jd_ut1, "start_jd_ut1")
    end = _finite(end_jd_ut1, "end_jd_ut1")
    step = _finite(plot_step_days, "plot_step_days")
    if not isfinite(end - start) or start + (end - start) / 4 <= start:
        raise ValueError("end_jd_ut1 must leave a representable interval after start_jd_ut1")
    if step <= 0:
        raise ValueError("plot_step_days must be positive")
    ratio = (end - start) / step
    if ratio > _MAX_PLOT_INTERVALS:
        raise ValueError(f"plot_step_days would exceed {_MAX_PLOT_INTERVALS} plot intervals")
    count = max(1, ceil(ratio))
    times = tuple(start + (end - start) * (i / count) for i in range(count)) + (end,)
    return start, end, step, times


def _planet_movers(bodies: Iterable[str] | None, *, allow_empty: bool = False) -> tuple[str, ...]:
    """Select the annual planet tracks, preserving the caller's order."""
    if bodies is not None and not isinstance(bodies, Iterable):
        raise ValueError("bodies must be an iterable of planetary names")
    movers = _DEFAULT_MOVERS if bodies is None else tuple(bodies)
    if ((not movers and not allow_empty) or any(body not in _PLANETS for body in movers)
            or len(set(movers)) != len(movers)):
        raise ValueError("bodies must contain distinct planetary names from Sun through Pluto")
    return movers


@dataclass(frozen=True, slots=True)
class EbertinGraphicPoint:
    """A plotted point. A seam endpoint can use 45° on the display scale."""

    jd_ut1: float
    longitude_deg: float
    dial_45_deg: float


@dataclass(frozen=True, slots=True)
class EbertinGraphicTrack:
    """One apparent body or moving midpoint, split into drawable segments."""

    body: str
    segments: tuple[tuple[EbertinGraphicPoint, ...], ...]
    stations_jd_ut1: tuple[float, ...]
    factors: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class EbertinGraphicLine:
    """A horizontal radix line with its original longitude and factor names."""

    name: str
    kind: Literal["natal", "midpoint"]
    longitude_deg: float
    dial_45_deg: float
    factors: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class EbertinGraphicCrossing:
    """An independently solved meeting of moving tracks or of a track and a radix line.

    The directed branch measures mover minus target on the full zodiac.
    Motion is relative to the target. For a fixed line the approach begins
    at the one-degree ingress, an intervening station, or the study start.
    Moving half-sum contacts also carry the valid full-wheel branches.
    """

    jd_ut1: float
    body: str
    target: str
    target_kind: _TargetKind
    angle_deg: int
    directed_angle_deg: int
    longitude_deg: float
    target_longitude_deg: float
    dial_45_deg: float
    residual_deg: float
    motion: str
    applying_from_jd_ut1: float | None = None
    applying_start_kind: Literal["one_degree", "station", "study_start"] | None = None
    body_factors: tuple[str, ...] = ()
    target_factors: tuple[str, ...] = ()
    directed_angle_branches_deg: tuple[int, ...] = ()


@dataclass(frozen=True, slots=True)
class EbertinGraphicLunation:
    """A new- or full-Moon marker on the folded Sun track."""

    phase: str
    point: EbertinGraphicPoint


@dataclass(frozen=True, slots=True)
class EbertinGraphicEphemeris:
    """Plot tracks, fixed lines and exact contacts on a calendar-time 45° scale."""

    start_jd_ut1: float
    end_jd_ut1: float
    plot_step_days: float
    tracks: tuple[EbertinGraphicTrack, ...]
    natal_lines: tuple[EbertinGraphicLine, ...]
    crossings: tuple[EbertinGraphicCrossing, ...]
    lunations: tuple[EbertinGraphicLunation, ...]
    dial_size_deg: int = 45
    sources: tuple[str, ...] = _SOURCES
    midpoint_tracks: tuple[EbertinGraphicTrack, ...] = ()


def _lines(cosmogram: EbertinCosmogram | None, include_midpoints: bool) -> tuple[EbertinGraphicLine, ...]:
    if cosmogram is None:
        return ()
    lines = [EbertinGraphicLine(p.name, "natal", p.longitude_deg, _fold(p.longitude_deg), (p.name,))
             for p in cosmogram.positions]
    if include_midpoints:
        lines.extend(EbertinGraphicLine(
            f"{p.body1}/{p.body2}", "midpoint", p.longitude_deg, _fold(p.longitude_deg), (p.body1, p.body2),
        ) for p in cosmogram.midpoints)
    return tuple(lines)


def _scan(
    coordinate: Callable[[float], Real],
    targets: tuple[tuple[Real, int, float], ...],
    start: float,
    end: float,
    bodies: tuple[str, ...],
    *,
    linear: bool = False,
    refine_contacts: bool = False,
) -> _FixedScanResult:
    lunar = Body.MOON in bodies
    step = 0.5 if lunar else 2.0
    span = end - start
    # Allow for the reusable phase grid and for refining a root and both orb
    # edges per directed target on each possible sweep. The fast-motion
    # estimates allow 20°/day with the Moon, 5°/day for other phases.
    steps = ceil(min(span / step, _MAX_SCAN_EVALUATIONS))
    sweeps = ceil(span / (18 if lunar else 72)) + 1
    evaluations = min(_MAX_SCAN_EVALUATIONS, max(120_000, 8 * steps + 128 * len(targets) * sweeps))
    policy = _FixedScanPolicy(
        step, _TIME_TOLERANCE, _ANGLE_TOLERANCE, 0.1,
        evaluations, 120_000, 16, 0.01, 2e-6,
    )
    result = _scan_fixed_aspects(
        coordinate, targets, ((start, end, "study_start", "study_end"),), policy, exact_phase=True, linear=linear,
        refine_contacts=refine_contacts,
    )
    if not result.complete:
        raise RuntimeError(f"Ebertin ephemeris scan incomplete for {' / '.join(bodies)}: {', '.join(result.reasons)}")
    return result


def _track_band(
    longitude: Callable[[float], Real], start: float, end: float, cuts: dict[float, _FixedPass],
    band_size: int,
) -> float:
    """Find the unfolded 45° band between consecutive solved seams."""
    for fraction in (0.5, 0.25, 0.75):
        jd = start + (end - start) * fraction
        if start < jd < end:
            value = longitude(jd)
            if value % band_size != 0:
                return (value // band_size) * band_size
    # An extremely short segment may have no representable interior witness.
    # A regular endpoint can still establish its band.
    for jd in (start, end):
        if jd not in cuts:
            value = longitude(jd)
            if value % band_size != 0:
                return (value // band_size) * band_size
    raise RuntimeError("Ebertin ephemeris could not resolve the band between seam endpoints")


def _track(
    body: str,
    longitude: Callable[[float], Real],
    times: tuple[float, ...],
    stations: tuple[float, ...],
    seams: tuple[_FixedPass, ...],
    *,
    band_size: int = 45,
    display_longitude: Callable[[float], float] | None = None,
    factors: tuple[str, ...] = (),
) -> EbertinGraphicTrack:
    cuts = {hit.jd_ut1: hit for hit in seams}
    boundaries = sorted(set(cuts).union((times[0], times[-1])))
    knots = sorted(set(times).union(stations, cuts))
    segments: list[list[EbertinGraphicPoint]] = []
    previous_band = None
    for start, end in zip(boundaries, boundaries[1:]):
        band = _track_band(longitude, start, end, cuts, band_size)
        segment = []
        for jd in knots[bisect_left(knots, start):bisect_right(knots, end)]:
            lon = longitude(jd)
            hit = cuts.get(jd)
            dial = _delta(hit.directed_angle_deg if hit is not None else lon, band)
            if not -_ANGLE_TOLERANCE <= dial <= band_size + _ANGLE_TOLERANCE:
                raise RuntimeError(f"Ebertin ephemeris seam disagrees with the plotted band for {body}")
            # A regular sample can fall between the physical root and its
            # returned epoch. Keep it on this segment's edge.
            full = lon if display_longitude is None else display_longitude(jd)
            if isinstance(dial, Fraction) and 0 < dial < band_size:
                plotted = _display_longitude(dial * 45 / band_size, 45)
            else:
                plotted = min(float(band_size), max(0.0, dial)) * (45 / band_size)
            segment.append(EbertinGraphicPoint(jd, full, plotted))
        if band == previous_band:
            segments[-1].extend(segment[1:])
        else:
            segments.append(segment)
        previous_band = band
    return EbertinGraphicTrack(body, tuple(tuple(segment) for segment in segments), stations, factors)


def _crossing(
    hit: _FixedPass,
    body: str,
    name: str,
    kind: _TargetKind,
    longitude: float | Fraction,
    target_longitude: float | Fraction,
    applying_from: float | None = None,
    applying_kind: Literal["one_degree", "station", "study_start"] | None = None,
    *,
    body_factors: tuple[str, ...] = (),
    target_factors: tuple[str, ...] = (),
    at_opposition: bool = False,
) -> EbertinGraphicCrossing:
    branch = int(hit.directed_angle_deg)
    axis = len(body_factors) == 2 or kind == "moving_midpoint"
    branches = ()
    if axis:
        # The axis solve identifies two equivalent branches 180° apart.
        # Report the one for the full-wheel endpoints returned to the caller.
        branch //= 2
        actual = (longitude - target_longitude) % 360
        branch = min((branch, branch + 180), key=lambda angle: abs(_delta(actual, angle)))
        branches = (branch % 180, branch % 180 + 180) if at_opposition else (branch,)
    dial = _display_longitude(target_longitude, 45) if isinstance(target_longitude, Fraction) else _fold(target_longitude)
    if isinstance(longitude, Fraction):
        longitude = _display_longitude(longitude, 360)
    if isinstance(target_longitude, Fraction):
        target_longitude = _display_longitude(target_longitude, 360)
    return EbertinGraphicCrossing(
        hit.jd_ut1, body, name, kind, min(branch, 360 - branch), branch, longitude,
        target_longitude, dial, hit.residual_deg / 2 if axis else hit.residual_deg, hit.motion,
        applying_from, applying_kind, body_factors, target_factors, branches,
    )


def _longitude_at_contact(position: Callable[[float], float], jd: float, bracket: _ContactBracket | None) -> Fraction:
    """Interpolate on the local zodiac arc without rounding across a seam."""
    if bracket is None:
        return Fraction(position(jd)) % 360
    first = Fraction(position(bracket.low)) % 360
    last = Fraction(position(bracket.high)) % 360
    return (first + bracket.fraction * _delta(last, first)) % 360


@dataclass(frozen=True, slots=True)
class _MidpointMover:
    """A continuously moving axis and its conventional full-wheel endpoint."""

    factors: tuple[str, str]
    longitude: Callable[[str, float], float]

    @property
    def name(self) -> str:
        return "/".join(self.factors)

    def phase(self, jd: float) -> Fraction:
        first, second = self.factors
        return (Fraction(self.longitude(first, jd)) + Fraction(self.longitude(second, jd))) % 360

    def endpoint(self, jd: float, bracket: _ContactBracket | None = None) -> tuple[Fraction, bool]:
        a, b = self.factors
        first = _longitude_at_contact(lambda t: self.longitude(a, t), jd, bracket)
        second = _longitude_at_contact(lambda t: self.longitude(b, t), jd, bracket)
        middle = _midpoint(first, second)
        # Both endpoints are equally valid when the operands are opposite.
        opposing = abs(first - second) == 180
        return (min(middle, (middle + 180) % 360) if opposing else middle), opposing

    def short_arc(self, jd: float) -> float:
        return _display_longitude(self.endpoint(jd)[0], 360)


def _midpoint_pairs(moving_midpoints: Iterable[tuple[str, str]]) -> tuple[tuple[str, str], ...]:
    """Validate distinct, unordered pairs of admitted planets."""
    try:
        supplied = tuple(moving_midpoints)
    except TypeError as exc:
        raise ValueError("moving_midpoints must be an iterable of planetary pairs") from exc
    pairs = []
    seen = set()
    for pair in supplied:
        if not isinstance(pair, (tuple, list)) or len(pair) != 2:
            raise ValueError("each moving midpoint requires two planetary names")
        a, b = pair
        if not all(isinstance(body, str) and body in _PLANETS for body in (a, b)) or a == b:
            raise ValueError("each moving midpoint requires distinct planets from Sun through Pluto")
        key = frozenset((a, b))
        if key in seen:
            raise ValueError("moving_midpoints contains the same pair more than once")
        seen.add(key)
        pairs.append((a, b) if _PLANETS.index(a) < _PLANETS.index(b) else (b, a))
    return tuple(pairs)


def _fixed_crossings(
    result: _FixedScanResult,
    name: str,
    position: Callable[[float], float],
    lines: tuple[EbertinGraphicLine, ...],
    stations: tuple[float, ...],
    branches: tuple[int, ...],
    *,
    axis: _MidpointMover | None = None,
) -> list[EbertinGraphicCrossing]:
    """Read the solved crossings and contiguous approach to each fixed line."""
    windows = defaultdict(list)
    for window in result.windows:
        windows[window.target_index].append(window)
    crossings = []
    for hit in result.passes:
        if hit.target_index < len(branches):
            continue
        line = lines[hit.target_index // len(branches) - 1]
        time = hit.jd_ut1
        window = next((w for w in windows[hit.target_index] if w.start <= time <= w.end), None)
        if window is None:
            raise RuntimeError(f"Ebertin approach could not be resolved for {name} / {line.name}")
        applying_from = window.start
        applying_kind = "one_degree" if window.entry_status == "found" else "study_start"
        index = bisect_left(stations, time - _TIME_TOLERANCE) - 1
        if index >= 0 and stations[index] > applying_from:
            applying_from, applying_kind = stations[index], "station"
        if axis is None:
            crossings.append(_crossing(
                hit, name, line.name, line.kind, position(time), line.longitude_deg, applying_from, applying_kind,
            ))
        else:
            endpoint, opposing = axis.endpoint(time, hit.bracket)
            crossings.append(_crossing(
                hit, name, line.name, line.kind, endpoint, Fraction(line.longitude_deg), applying_from, applying_kind,
                body_factors=axis.factors, target_factors=line.factors, at_opposition=opposing,
            ))
    return crossings


def _moving_midpoint_graph(
    pairs: tuple[tuple[str, str], ...],
    movers: tuple[str, ...],
    longitude: Callable[[str, float], float],
    times: tuple[float, ...],
    lines: tuple[EbertinGraphicLine, ...],
) -> tuple[tuple[EbertinGraphicTrack, ...], list[EbertinGraphicCrossing]]:
    """Solve half-sum tracks and their meetings in doubled longitude."""
    start, end = times[0], times[-1]
    axes = tuple(_MidpointMover(pair, longitude) for pair in pairs)
    seams = tuple((0, branch, 0.0) for branch in _AXIS_BRANCHES)
    targets = seams + tuple(
        (2 * Fraction(line.longitude_deg), branch, 2 * _APPROACH_DEG) for line in lines for branch in _AXIS_BRANCHES
    )
    tracks, crossings = [], []
    for axis in axes:
        result = _scan(axis.phase, targets, start, end, axis.factors, refine_contacts=True)
        stations = result.extrema
        cuts = tuple(hit for hit in result.passes if hit.target_index < len(seams))
        tracks.append(_track(
            axis.name, axis.phase, times, stations, cuts,
            band_size=90, display_longitude=axis.short_arc, factors=axis.factors,
        ))
        crossings.extend(_fixed_crossings(
            result, axis.name, axis.short_arc, lines, stations, _AXIS_BRANCHES, axis=axis,
        ))
        for body in movers:
            result = _scan(lambda jd: 2 * Fraction(longitude(body, jd)) - axis.phase(jd),
                           seams, start, end, (body, *axis.factors), refine_contacts=True)
            for hit in result.passes:
                endpoint, opposing = axis.endpoint(hit.jd_ut1, hit.bracket)
                planet = _longitude_at_contact(lambda t: longitude(body, t), hit.jd_ut1, hit.bracket)
                crossings.append(_crossing(
                    hit, body, axis.name, "moving_midpoint", planet, endpoint,
                    body_factors=(body,), target_factors=axis.factors, at_opposition=opposing,
                ))
    for first, second in combinations(axes, 2):
        result = _scan(lambda jd: first.phase(jd) - second.phase(jd), seams, start, end,
                       (*first.factors, *second.factors), refine_contacts=True)
        for hit in result.passes:
            left, left_opposing = first.endpoint(hit.jd_ut1, hit.bracket)
            right, right_opposing = second.endpoint(hit.jd_ut1, hit.bracket)
            crossings.append(_crossing(
                hit, first.name, second.name, "moving_midpoint", left, right,
                body_factors=first.factors, target_factors=second.factors, at_opposition=left_opposing or right_opposing,
            ))
    return tuple(tracks), crossings


def ebertin_graphic_ephemeris(
    start_jd_ut1: float,
    end_jd_ut1: float,
    *,
    cosmogram: EbertinCosmogram | None = None,
    bodies: Iterable[str] | None = None,
    plot_step_days: float = 1.0,
    include_midpoints: bool = False,
    include_lunations: bool = True,
    moving_midpoints: Iterable[tuple[str, str]] = (),
    reader: KernelReader | None = None,
) -> EbertinGraphicEphemeris:
    """Build Ebertin's 45° graphic ephemeris over a closed UT1 interval.

    The annual set draws Sun through Pluto with the Moon represented by
    lunations. The Moon can also be requested as a moving track. A supplied
    cosmogram adds fixed natal lines, with half-sums available by choice.
    ``moving_midpoints`` selects planetary half-sums to plot and compare
    with the planet tracks, with other moving half-sums, and with fixed lines.
    The plot cadence controls plotting only. The finite, station-aware
    contact search solves the eight directed hard-aspect branches on the
    full zodiac, and an incomplete search raises with its diagnostic.
    """
    start, end, step, times = _plot_interval(start_jd_ut1, end_jd_ut1, plot_step_days)
    if not isinstance(include_midpoints, bool) or not isinstance(include_lunations, bool):
        raise ValueError("include_midpoints and include_lunations must be boolean")
    if cosmogram is not None and not isinstance(cosmogram, EbertinCosmogram):
        raise ValueError("cosmogram must be an EbertinCosmogram")
    pairs = _midpoint_pairs(moving_midpoints)
    movers = _planet_movers(bodies, allow_empty=bool(pairs))

    resolved = get_reader() if reader is None else reader

    @lru_cache(maxsize=64_000)
    def longitude(body: str, jd: float) -> float:
        return _resolve_longitude(body, jd, resolved)

    lines = _lines(cosmogram, include_midpoints)
    targets = tuple((0.0, branch, 0.0) for branch in _BRANCHES) + tuple(
        (line.longitude_deg, branch, _APPROACH_DEG) for line in lines for branch in _BRANCHES
    )
    tracks = []
    crossings = []
    for body in movers:
        def position(jd: float) -> float:
            return longitude(body, jd)

        result = _scan(position, targets, start, end, (body,))
        stations = tuple(station.jd_ut for station in find_stations(body, start, end, reader=resolved))
        seams = tuple(hit for hit in result.passes if hit.target_index < len(_BRANCHES))
        tracks.append(_track(body, position, times, stations, seams))
        crossings.extend(_fixed_crossings(result, body, position, lines, stations, _BRANCHES))

    pair_targets = tuple((0.0, branch, 0.0) for branch in _BRANCHES)
    for body, target in combinations(movers, 2):
        result = _scan(lambda jd: longitude(body, jd) - longitude(target, jd),
                       pair_targets, start, end, (body, target))
        crossings.extend(_crossing(
            hit, body, target, "moving", longitude(body, hit.jd_ut1), longitude(target, hit.jd_ut1),
        ) for hit in result.passes)

    midpoint_tracks, midpoint_crossings = _moving_midpoint_graph(pairs, movers, longitude, times, lines)
    crossings.extend(midpoint_crossings)
    lunations = []
    if include_lunations:
        for phase in find_lunar_phases(start, end, reader=resolved):
            if phase.phase_type in ("New Moon", "Full Moon"):
                lon = longitude(Body.SUN, phase.jd_ut)
                lunations.append(EbertinGraphicLunation(
                    phase.phase_type, EbertinGraphicPoint(phase.jd_ut, lon, _fold(lon)),
                ))
    crossings.sort(key=lambda event: (event.jd_ut1, event.body, event.target_kind, event.target))
    sources = (*_SOURCES, _HALF_SUM_SOURCE) if midpoint_tracks else _SOURCES
    return EbertinGraphicEphemeris(
        start, end, step, tuple(tracks), lines, tuple(crossings), tuple(lunations),
        sources=sources, midpoint_tracks=midpoint_tracks,
    )

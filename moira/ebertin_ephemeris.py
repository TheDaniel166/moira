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
from functools import lru_cache
from itertools import combinations
from math import ceil, isfinite
from numbers import Real
from typing import Literal

from ._fixed_aspect_search import _delta, _FixedPass, _FixedScanPolicy, _FixedScanResult, _scan_fixed_aspects
from .constants import Body
from .ebertin import EbertinCosmogram
from .spk_reader import KernelReader, get_reader
from .stations import find_stations
from .transits import _resolve_longitude, find_lunar_phases

__all__ = [
    "EbertinGraphicCrossing", "EbertinGraphicEphemeris", "EbertinGraphicLine",
    "EbertinGraphicLunation", "EbertinGraphicPoint", "EbertinGraphicTrack",
    "ebertin_graphic_ephemeris",
]

_BRANCHES = tuple(range(0, 360, 45))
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


@dataclass(frozen=True, slots=True)
class EbertinGraphicPoint:
    """A plotted point. A seam endpoint can use 45° on the display scale."""

    jd_ut1: float
    longitude_deg: float
    dial_45_deg: float


@dataclass(frozen=True, slots=True)
class EbertinGraphicTrack:
    """One apparent body track, split into separately drawable segments."""

    body: str
    segments: tuple[tuple[EbertinGraphicPoint, ...], ...]
    stations_jd_ut1: tuple[float, ...]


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
    """

    jd_ut1: float
    body: str
    target: str
    target_kind: Literal["moving", "natal", "midpoint"]
    angle_deg: int
    directed_angle_deg: int
    longitude_deg: float
    target_longitude_deg: float
    dial_45_deg: float
    residual_deg: float
    motion: str
    applying_from_jd_ut1: float | None = None
    applying_start_kind: Literal["one_degree", "station", "study_start"] | None = None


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
    sources: tuple[str, str] = _SOURCES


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
    targets: tuple[tuple[float, int, float], ...],
    start: float,
    end: float,
    bodies: tuple[str, ...],
    *,
    linear: bool = False,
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
    )
    if not result.complete:
        raise RuntimeError(f"Ebertin ephemeris scan incomplete for {' / '.join(bodies)}: {', '.join(result.reasons)}")
    return result


def _track_band(
    longitude: Callable[[float], Real], start: float, end: float, cuts: dict[float, _FixedPass],
) -> float:
    """Find the unfolded 45° band between consecutive solved seams."""
    for fraction in (0.5, 0.25, 0.75):
        jd = start + (end - start) * fraction
        if start < jd < end:
            value = longitude(jd)
            if _fold(value) != 0:
                return (value // 45) * 45
    # An extremely short segment may have no representable interior witness.
    # A regular endpoint can still establish its band.
    for jd in (start, end):
        if jd not in cuts:
            value = longitude(jd)
            if _fold(value) != 0:
                return (value // 45) * 45
    raise RuntimeError("Ebertin ephemeris could not resolve the band between seam endpoints")


def _track(
    body: str,
    longitude: Callable[[float], Real],
    times: tuple[float, ...],
    stations: tuple[float, ...],
    seams: tuple[_FixedPass, ...],
) -> EbertinGraphicTrack:
    cuts = {hit.jd_ut1: hit for hit in seams}
    boundaries = sorted(set(cuts).union((times[0], times[-1])))
    knots = sorted(set(times).union(stations, cuts))
    segments: list[list[EbertinGraphicPoint]] = []
    previous_band = None
    for start, end in zip(boundaries, boundaries[1:]):
        band = _track_band(longitude, start, end, cuts)
        segment = []
        for jd in knots[bisect_left(knots, start):bisect_right(knots, end)]:
            lon = longitude(jd)
            hit = cuts.get(jd)
            dial = _delta(hit.directed_angle_deg if hit is not None else lon, band)
            if not -_ANGLE_TOLERANCE <= dial <= 45 + _ANGLE_TOLERANCE:
                raise RuntimeError(f"Ebertin ephemeris seam disagrees with the plotted band for {body}")
            # A regular sample can fall between the physical root and its
            # returned epoch. Keep it on this segment's edge.
            segment.append(EbertinGraphicPoint(jd, lon, min(45.0, max(0.0, dial))))
        if band == previous_band:
            segments[-1].extend(segment[1:])
        else:
            segments.append(segment)
        previous_band = band
    return EbertinGraphicTrack(body, tuple(tuple(segment) for segment in segments), stations)


def _crossing(
    hit: _FixedPass,
    body: str,
    name: str,
    kind: Literal["moving", "natal", "midpoint"],
    longitude: float,
    target_longitude: float,
    applying_from: float | None = None,
    applying_kind: Literal["one_degree", "station", "study_start"] | None = None,
) -> EbertinGraphicCrossing:
    branch = int(hit.directed_angle_deg)
    return EbertinGraphicCrossing(
        hit.jd_ut1, body, name, kind, min(branch, 360 - branch), branch, longitude,
        target_longitude, _fold(target_longitude), hit.residual_deg, hit.motion,
        applying_from, applying_kind,
    )


def ebertin_graphic_ephemeris(
    start_jd_ut1: float,
    end_jd_ut1: float,
    *,
    cosmogram: EbertinCosmogram | None = None,
    bodies: Iterable[str] | None = None,
    plot_step_days: float = 1.0,
    include_midpoints: bool = False,
    include_lunations: bool = True,
    reader: KernelReader | None = None,
) -> EbertinGraphicEphemeris:
    """Build Ebertin's 45° graphic ephemeris over a closed UT1 interval.

    The annual set draws Sun through Pluto with the Moon represented by
    lunations. The Moon can also be requested as a moving track. A supplied
    cosmogram adds fixed natal lines, with half-sums available by choice.
    The plot cadence controls plotting only. The finite, station-aware
    contact search solves the eight directed hard-aspect branches on the
    full zodiac, and an incomplete search raises with its diagnostic.
    """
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
    if not isinstance(include_midpoints, bool) or not isinstance(include_lunations, bool):
        raise ValueError("include_midpoints and include_lunations must be boolean")
    if cosmogram is not None and not isinstance(cosmogram, EbertinCosmogram):
        raise ValueError("cosmogram must be an EbertinCosmogram")
    movers = _DEFAULT_MOVERS if bodies is None else tuple(bodies)
    if not movers or any(body not in _PLANETS for body in movers) or len(set(movers)) != len(movers):
        raise ValueError("bodies must contain distinct planetary names from Sun through Pluto")

    resolved = get_reader() if reader is None else reader

    @lru_cache(maxsize=64_000)
    def longitude(body: str, jd: float) -> float:
        return _resolve_longitude(body, jd, resolved)

    count = max(1, ceil(ratio))
    times = tuple(start + (end - start) * (i / count) for i in range(count)) + (end,)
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
        windows = defaultdict(list)
        for window in result.windows:
            windows[window.target_index].append(window)
        for hit in result.passes:
            if hit.target_index < len(_BRANCHES):
                continue
            line = lines[hit.target_index // len(_BRANCHES) - 1]
            time = hit.jd_ut1
            window = next((w for w in windows[hit.target_index] if w.start <= time <= w.end), None)
            if window is None:
                raise RuntimeError(f"Ebertin approach could not be resolved for {body} / {line.name}")
            applying_from = window.start
            applying_kind = "one_degree" if window.entry_status == "found" else "study_start"
            index = bisect_left(stations, time - _TIME_TOLERANCE) - 1
            if index >= 0 and stations[index] > applying_from:
                applying_from, applying_kind = stations[index], "station"
            crossings.append(_crossing(
                hit, body, line.name, line.kind, position(time), line.longitude_deg, applying_from, applying_kind,
            ))

    pair_targets = tuple((0.0, branch, 0.0) for branch in _BRANCHES)
    for body, target in combinations(movers, 2):
        result = _scan(lambda jd: longitude(body, jd) - longitude(target, jd),
                       pair_targets, start, end, (body, target))
        crossings.extend(_crossing(
            hit, body, target, "moving", longitude(body, hit.jd_ut1), longitude(target, hit.jd_ut1),
        ) for hit in result.passes)

    lunations = []
    if include_lunations:
        for phase in find_lunar_phases(start, end, reader=resolved):
            if phase.phase_type in ("New Moon", "Full Moon"):
                lon = longitude(Body.SUN, phase.jd_ut)
                lunations.append(EbertinGraphicLunation(
                    phase.phase_type, EbertinGraphicPoint(phase.jd_ut, lon, _fold(lon)),
                ))
    crossings.sort(key=lambda event: (event.jd_ut1, event.body, event.target_kind, event.target))
    return EbertinGraphicEphemeris(start, end, step, tuple(tracks), lines, tuple(crossings), tuple(lunations))

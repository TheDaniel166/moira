"""Reinhold Ebertin's day-for-year and solar-arc life diagrams."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from math import ceil, floor, isfinite
from typing import Literal

from ._fixed_aspect_search import _FixedPass
from .constants import TROPICAL_YEAR, Body
from .ebertin import EbertinCosmogram, _display_longitude, ebertin_cosmogram
from .ebertin_ephemeris import (
    _BRANCHES, _DEFAULT_MOVERS, _MAX_PLOT_INTERVALS, _MAX_SCAN_EVALUATIONS, _finite, _fold, _scan, _track,
)
from .progressions import ProgressionDirectionPolicy
from .spk_reader import KernelReader, get_reader
from .stations import find_stations
from .transits import _resolve_longitude
from .transits_equatorial import _declination

__all__ = [
    "EbertinLifeCrossing", "EbertinLifeDiagram", "EbertinLifeLine", "EbertinLifePoint",
    "EbertinLifeTrack", "ebertin_life_diagram",
]

_Mode = Literal["secondary_longitude", "solar_arc", "progressed_declination"]
_SolarArcKey = Literal["true_sun", "one_degree"]
_Aspect = Literal["longitude", "parallel", "contraparallel"]
_LineKind = Literal["natal", "midpoint"]
_SOURCES = (
    "https://www.imagomundi.biz/wp-content/uploads/2019/10/PPY9-Kosmopathie.pdf#page=144",
    "https://www.astro.com/astrologie/hue150302_g.htm?nho2=1&pa=nmo",
    "https://www.scribd.com/document/810008263/Astrological-Healing-the-History-and-Practice-"
    "of-Ebertin-Reinhold-1989-York-Beach-Me-S-Weiser-9780877287117-A7b8d276081af64ea1a51",
)


@dataclass(frozen=True, slots=True)
class EbertinLifePoint:
    """One plotted sample with its full coordinate and both time scales.

    The zodiac scale increases down the historical page. The end of a zodiac
    segment may use 45° on that scale. Declination keeps its sign in
    ``coordinate_deg`` and uses its magnitude in ``plot_deg``.
    """

    age_years: float
    life_jd_ut1: float
    ephemeris_jd_ut1: float | None
    coordinate_deg: float
    plot_deg: float


@dataclass(frozen=True, slots=True)
class EbertinLifeTrack:
    """One factor's drawable segments and its apparent longitude stations."""

    body: str
    segments: tuple[tuple[EbertinLifePoint, ...], ...]
    station_ages_years: tuple[float, ...] = ()


@dataclass(frozen=True, slots=True)
class EbertinLifeLine:
    """A horizontal radix line with its full coordinate and source factors."""

    name: str
    kind: _LineKind
    coordinate_deg: float
    plot_deg: float
    factors: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class EbertinLifeCrossing:
    """An exact contact between a moving factor and a fixed radix line.

    Full-zodiac angles are present for longitude contacts. Declination
    contacts distinguish same-hemisphere parallels and opposite-hemisphere
    contraparallels. An equator contact with an equatorial line is a parallel.
    """

    body: str
    line: EbertinLifeLine
    point: EbertinLifePoint
    aspect: _Aspect
    angle_deg: int | None
    directed_angle_deg: int | None
    residual_deg: float
    motion: str


@dataclass(frozen=True, slots=True)
class EbertinLifeDiagram:
    """Age-based tracks, fixed reference lines, and solved exact contacts."""

    mode: _Mode
    natal_jd_ut1: float
    age_start_years: float
    age_end_years: float
    plot_step_years: float
    solar_arc_key: _SolarArcKey | None
    radix_source: Literal["ephemeris", "supplied"]
    dial_size_deg: int | None
    tracks: tuple[EbertinLifeTrack, ...]
    radix_lines: tuple[EbertinLifeLine, ...]
    crossings: tuple[EbertinLifeCrossing, ...]
    tropical_year_days: float = TROPICAL_YEAR
    sources: tuple[str, ...] = _SOURCES


def _radix_lines(chart: EbertinCosmogram, declinations: bool, include_midpoints: bool) -> tuple[EbertinLifeLine, ...]:
    """Project the supplied radix positions without substituting missing factors."""
    if declinations:
        return tuple(EbertinLifeLine(p.name, "natal", p.declination_deg, abs(p.declination_deg), (p.name,))
                     for p in chart.positions if p.declination_deg is not None)
    lines = [EbertinLifeLine(p.name, "natal", p.longitude_deg, _fold(p.longitude_deg), (p.name,))
             for p in chart.positions]
    if include_midpoints:
        lines.extend(EbertinLifeLine(
            f"{p.body1}/{p.body2}", "midpoint", p.longitude_deg, _fold(p.longitude_deg), (p.body1, p.body2),
        ) for p in chart.midpoints)
    return tuple(lines)


_PointBuilder = Callable[[float, float | Fraction, float | Fraction], EbertinLifePoint]
_ONE_DEGREE_RATE = Fraction(str(ProgressionDirectionPolicy().one_degree_rate_deg_per_year))


def _symbolic_passes(
    seed: Fraction,
    targets: tuple[tuple[float, int, float], ...],
    first: float,
    last: float,
) -> tuple[_FixedPass, ...]:
    """Solve the linear arc on the closed age interval before rounding ages for output."""
    lower, upper = Fraction(str(first)), Fraction(str(last))
    cycle = 360 / _ONE_DEGREE_RATE
    if ((upper - lower) // cycle + 1) * len(targets) > _MAX_SCAN_EVALUATIONS:
        raise RuntimeError("Ebertin symbolic arc exceeds the crossing budget")
    hits = []
    for index, (target, branch, _) in enumerate(targets):
        first_pass = ((Fraction(str(target)) + branch - seed) % 360) / _ONE_DEGREE_RATE
        earliest = ceil((lower - first_pass) / cycle)
        latest = floor((upper - first_pass) / cycle)
        hits.extend(_FixedPass(index, float(first_pass + i * cycle), branch, "direct", 0.0)
                    for i in range(earliest, latest + 1))
    return tuple(hits)


def _longitude_track(
    body: str,
    position: Callable[[float], float | Fraction],
    times: tuple[float, ...],
    lines: tuple[EbertinLifeLine, ...],
    stations: tuple[float, ...],
    point: _PointBuilder,
    age_at: Callable[[float], float],
    *,
    symbolic_seed: Fraction | None = None,
) -> tuple[EbertinLifeTrack, list[EbertinLifeCrossing]]:
    """Search full-wheel contacts and split the plotted track at dial seams."""
    targets = tuple((0.0, branch, 0.0) for branch in _BRANCHES) + tuple(
        (line.coordinate_deg, branch, 0.0) for line in lines for branch in _BRANCHES
    )
    if symbolic_seed is None:
        hits = _scan(position, targets, times[0], times[-1], (body,)).passes
    else:
        hits = _symbolic_passes(symbolic_seed, targets, times[0], times[-1])
    seams = tuple(hit for hit in hits if hit.target_index < len(_BRANCHES))
    drawable = _track(body, position, times, stations, seams)
    segments = tuple(tuple(point(p.jd_ut1, p.longitude_deg, p.dial_45_deg) for p in segment)
                     for segment in drawable.segments)
    crossings = []
    for hit in hits:
        if hit.target_index < len(_BRANCHES):
            continue
        line = lines[hit.target_index // len(_BRANCHES) - 1]
        branch = int(hit.directed_angle_deg)
        coordinate = (position(hit.jd_ut1) if symbolic_seed is None
                      else (Fraction(str(line.coordinate_deg)) + branch) % 360)
        crossings.append(EbertinLifeCrossing(
            body, line, point(hit.jd_ut1, coordinate, line.plot_deg),
            "longitude", min(branch, 360 - branch), branch, hit.residual_deg, hit.motion,
        ))
    return EbertinLifeTrack(body, segments, tuple(map(age_at, stations))), crossings


def _declination_track(
    body: str,
    position: Callable[[float], float],
    times: tuple[float, ...],
    lines: tuple[EbertinLifeLine, ...],
    point: _PointBuilder,
) -> tuple[EbertinLifeTrack, list[EbertinLifeCrossing]]:
    """Search signed declinations and add equator vertices to the magnitude plot."""
    # The first signed level inserts equator vertices even without a radix
    # line there. A zero natal declination contributes only a parallel.
    references: list[tuple[float, _Aspect, EbertinLifeLine | None]] = [(0.0, "parallel", None)]
    for line in lines:
        references.append((line.coordinate_deg, "parallel", line))
        if line.coordinate_deg != 0:
            references.append((-line.coordinate_deg, "contraparallel", line))
    targets = tuple((coordinate, 0, 0.0) for coordinate, _, _ in references)
    result = _scan(position, targets, times[0], times[-1], (body,), linear=True)
    vertices: dict[float, set[float]] = {}
    crossings = []
    for hit in result.passes:
        _, aspect, line = references[hit.target_index]
        plot = line.plot_deg if line is not None else 0.0
        vertices.setdefault(hit.jd_ut1, set()).add(plot)
        if line is not None:
            motion = {"direct": "northward", "retrograde": "southward"}.get(hit.motion, hit.motion)
            crossings.append(EbertinLifeCrossing(
                body, line, point(hit.jd_ut1, position(hit.jd_ut1), line.plot_deg),
                aspect, None, None, hit.residual_deg, motion,
            ))
    for jd in (*times, *result.extrema):
        if jd not in vertices:
            vertices[jd] = {abs(position(jd))}
    segment = tuple(point(jd, position(jd), plot) for jd, values in sorted(vertices.items()) for plot in sorted(values))
    return EbertinLifeTrack(body, (segment,)), crossings


def ebertin_life_diagram(
    natal_jd_ut1: float,
    *,
    mode: _Mode = "secondary_longitude",
    cosmogram: EbertinCosmogram | None = None,
    bodies: Iterable[str] | None = None,
    age_start_years: float = 0.0,
    age_end_years: float = 60.0,
    plot_step_years: float = 0.25,
    solar_arc_key: _SolarArcKey | None = None,
    include_midpoints: bool = False,
    reader: KernelReader | None = None,
) -> EbertinLifeDiagram:
    """Calculate an Ebertin life diagram with exact crossings of radix lines.

    Secondary longitude and progressed declination advance one ephemeris
    day for one tropical year of life. Solar arc directs all chosen radix
    factors with the progressed Sun's actual motion, or with Ebertin's
    one-degree-per-year approximation when explicitly requested.

    Supply a cosmogram to retain historical radix positions or add angles
    and a node. The two longitude diagrams can display radix half-sums by
    request. Without a cosmogram the engine calculates ten planetary lines.
    Secondary longitude defaults to nine moving planets with the Moon fixed;
    the other modes default to all usable planetary or radix factors.
    Plot cadence controls only the drawing samples. Ephemeris-based modes
    accept a reader explicitly or use the active Moira reader context.
    """
    natal = _finite(natal_jd_ut1, "natal_jd_ut1")
    first = _finite(age_start_years, "age_start_years")
    last = _finite(age_end_years, "age_end_years")
    step = _finite(plot_step_years, "plot_step_years")
    if mode not in ("secondary_longitude", "solar_arc", "progressed_declination"):
        raise ValueError("unknown Ebertin life diagram mode")
    if solar_arc_key not in (None, "true_sun", "one_degree") or (solar_arc_key is not None and mode != "solar_arc"):
        raise ValueError("solar_arc_key must be true_sun or one_degree and is only available in solar_arc mode")
    key = (solar_arc_key or "true_sun") if mode == "solar_arc" else None
    symbolic = key == "one_degree"
    start, end = (first, last) if symbolic else (natal + first, natal + last)
    if (first < 0 or first >= last or not isfinite(natal + last * TROPICAL_YEAR)
            or (not symbolic and start + (end - start) / 4 <= start)):
        raise ValueError("ages must give an increasing, representable postnatal interval")
    if step <= 0 or (last - first) / step > _MAX_PLOT_INTERVALS:
        raise ValueError(f"plot_step_years must be positive and give at most {_MAX_PLOT_INTERVALS} plot intervals")
    if cosmogram is not None and not isinstance(cosmogram, EbertinCosmogram):
        raise ValueError("cosmogram must be an EbertinCosmogram")
    if not isinstance(include_midpoints, bool) or (include_midpoints and mode == "progressed_declination"):
        raise ValueError("include_midpoints must be boolean and is available for longitude diagrams")
    supplied = cosmogram is not None
    is_declination = mode == "progressed_declination"
    if bodies is not None and (isinstance(bodies, str) or not isinstance(bodies, Iterable)):
        raise ValueError("bodies must be an iterable of factor names")
    movers = tuple(bodies) if bodies is not None else None
    if movers is not None and (not movers or any(not isinstance(body, str) for body in movers)
                               or len(set(movers)) != len(movers)):
        raise ValueError("bodies must contain distinct factor names")
    available = (tuple(p.name for p in cosmogram.positions)
                 if key is not None and cosmogram is not None else tuple(Body.ALL_PLANETS))
    if movers is None:
        movers = _DEFAULT_MOVERS if mode == "secondary_longitude" else available
    if any(name not in available for name in movers):
        raise ValueError("bodies must be planets or, for solar arc, factors in the supplied cosmogram")

    @lru_cache(maxsize=1)
    def resolve_reader() -> KernelReader:
        return get_reader() if reader is None else reader

    def planet_coordinate(body: str, jd: float) -> float:
        resolver = _declination if is_declination else _resolve_longitude
        return resolver(body, jd, resolve_reader())

    if cosmogram is None:
        if is_declination:
            declinations = {body: planet_coordinate(body, natal) for body in Body.ALL_PLANETS}
            longitudes = {body: _resolve_longitude(body, natal, resolve_reader()) for body in Body.ALL_PLANETS}
            cosmogram = ebertin_cosmogram(longitudes, declinations=declinations)
        else:
            cosmogram = ebertin_cosmogram({body: planet_coordinate(body, natal) for body in Body.ALL_PLANETS})
    lines = _radix_lines(cosmogram, is_declination, include_midpoints)
    if not lines:
        raise ValueError("the cosmogram must supply at least one signed natal declination")
    natal_coordinates = {line.name: line.coordinate_deg for line in lines if line.kind == "natal"}

    count = max(1, ceil((last - first) / step))
    times = tuple(sorted({start + (end - start) * (i / count) for i in range(count)} | {end}))

    def age_at(jd: float) -> float:
        if symbolic:
            return jd
        return first if jd == start else last if jd == end else jd - natal

    def point(jd: float, coord: float | Fraction, plot: float | Fraction) -> EbertinLifePoint:
        age = age_at(jd)
        coordinate = _display_longitude(coord, 360) if isinstance(coord, Fraction) else coord
        return EbertinLifePoint(age, natal + age * TROPICAL_YEAR, None if symbolic else jd, coordinate, float(plot))

    sun_at_birth = planet_coordinate(Body.SUN, natal) if key == "true_sun" else 0.0

    @lru_cache(maxsize=32_000)
    def solar_arc(jd: float) -> float:
        return (planet_coordinate(Body.SUN, jd) - sun_at_birth) % 360.0

    tracks, crossings = [], []
    for body in movers:
        seed = Fraction(str(natal_coordinates[body])) if symbolic else None

        @lru_cache(maxsize=32_000)
        def position(jd: float) -> float | Fraction:
            if seed is not None:
                return (seed + Fraction(str(jd)) * _ONE_DEGREE_RATE) % 360
            if key is not None:
                return (natal_coordinates[body] + solar_arc(jd)) % 360.0
            return planet_coordinate(body, jd)

        if is_declination:
            track, hits = _declination_track(body, position, times, lines, point)
        else:
            stations = (tuple(event.jd_ut for event in find_stations(body, start, end, reader=resolve_reader()))
                        if key is None else ())
            track, hits = _longitude_track(body, position, times, lines, stations, point, age_at, symbolic_seed=seed)
        tracks.append(track)
        crossings.extend(hits)
        position.cache_clear()
    crossings.sort(key=lambda hit: (hit.point.age_years, hit.body, hit.line.name, hit.aspect))
    return EbertinLifeDiagram(
        mode, natal, first, last, step, key, "supplied" if supplied else "ephemeris",
        None if is_declination else 45, tuple(tracks), lines, tuple(crossings),
    )

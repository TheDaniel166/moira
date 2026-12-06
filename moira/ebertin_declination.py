"""Ebertin's calendar-time graphic ephemeris of signed declinations."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from itertools import combinations
from typing import Literal

from .ebertin import EbertinCosmogram
from .ebertin_ephemeris import _planet_movers, _plot_interval, _scan
from .spk_reader import KernelReader, get_reader
from .transits_equatorial import _declination

__all__ = [
    "EbertinDeclinationCrossing", "EbertinDeclinationEphemeris", "EbertinDeclinationLine",
    "EbertinDeclinationPoint", "EbertinDeclinationTrack", "ebertin_declination_ephemeris",
]

_SOURCE = (
    "https://www.scribd.com/document/810008263/Astrological-Healing-the-History-and-Practice-"
    "of-Ebertin-Reinhold-1989-York-Beach-Me-S-Weiser-9780877287117-A7b8d276081af64ea1a51"
)
_Aspect = Literal["parallel", "contraparallel"]
_Kind = Literal["moving", "natal"]
_ZERO = ((0.0, 0, 0.0),)


@dataclass(frozen=True, slots=True)
class EbertinDeclinationPoint:
    """A signed declination and its shared north/south plot magnitude."""

    jd_ut1: float
    declination_deg: float
    plot_deg: float


@dataclass(frozen=True, slots=True)
class EbertinDeclinationTrack:
    """One calendar-time track including its extrema and contact vertices."""

    body: str
    points: tuple[EbertinDeclinationPoint, ...]
    extrema_jd_ut1: tuple[float, ...]
    equator_jd_ut1: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class EbertinDeclinationLine:
    """A fixed radix line with signed declination and display magnitude."""

    name: str
    declination_deg: float
    plot_deg: float


@dataclass(frozen=True, slots=True)
class EbertinDeclinationCrossing:
    """An independently solved parallel or contraparallel.

    Motion gives the direction of the signed residual at the contact.
    ``plot_deg`` is the common plotted magnitude, with the individual
    signed position witnesses retained for both factors. Moving contacts
    use the final root bracket for these coordinates. ``residual_deg`` is
    measured at the returned representable UT1 Julian day.
    """

    jd_ut1: float
    body: str
    target: str
    target_kind: _Kind
    aspect: _Aspect
    declination_deg: float
    target_declination_deg: float
    plot_deg: float
    residual_deg: float
    motion: str


@dataclass(frozen=True, slots=True)
class EbertinDeclinationEphemeris:
    """Apparent equatorial planet tracks and crossings over a UT1 interval."""

    start_jd_ut1: float
    end_jd_ut1: float
    plot_step_days: float
    tracks: tuple[EbertinDeclinationTrack, ...]
    natal_lines: tuple[EbertinDeclinationLine, ...]
    crossings: tuple[EbertinDeclinationCrossing, ...]
    sources: tuple[str, ...] = (_SOURCE,)


def ebertin_declination_ephemeris(
    start_jd_ut1: float,
    end_jd_ut1: float,
    *,
    cosmogram: EbertinCosmogram | None = None,
    bodies: Iterable[str] | None = None,
    plot_step_days: float = 1.0,
    reader: KernelReader | None = None,
) -> EbertinDeclinationEphemeris:
    """Calculate Ebertin's calendar-time declination diagram and exact contacts.

    The figures use one shared magnitude scale for north and south. Signed
    declinations determine the contact type. A supplied cosmogram contributes
    its available signed natal lines. The Moon can be requested explicitly.
    Plot cadence does not govern the search for exact contacts or extrema.
    """
    start, end, step, times = _plot_interval(start_jd_ut1, end_jd_ut1, plot_step_days)
    movers = _planet_movers(bodies)
    if cosmogram is not None and not isinstance(cosmogram, EbertinCosmogram):
        raise ValueError("cosmogram must be an EbertinCosmogram")
    lines = () if cosmogram is None else tuple(
        EbertinDeclinationLine(p.name, p.declination_deg, abs(p.declination_deg))
        for p in cosmogram.positions if p.declination_deg is not None
    )
    resolved = get_reader() if reader is None else reader

    @lru_cache(maxsize=64_000)
    def declination(body: str, jd: float) -> float:
        return _declination(body, jd, resolved)

    fixed = [(line.declination_deg, "parallel", line) for line in lines]
    fixed.extend((-line.declination_deg, "contraparallel", line) for line in lines if line.declination_deg != 0)
    levels = _ZERO + tuple((coordinate, 0, 0.0) for coordinate, _, _ in fixed)
    vertices: dict[str, dict[float, set[tuple[float, float]]]] = {body: defaultdict(set) for body in movers}
    equators: dict[str, set[float]] = {}
    extrema: dict[str, tuple[float, ...]] = {}
    crossings = []
    for body in movers:
        result = _scan(lambda jd: declination(body, jd), levels, start, end, (body,), linear=True)
        extrema[body] = result.extrema
        equators[body] = {hit.jd_ut1 for hit in result.passes if hit.target_index == 0}
        for jd in equators[body]:
            vertices[body][jd].add((0.0, 0.0))
        for hit in result.passes:
            if hit.target_index == 0:
                continue
            _, aspect, line = fixed[hit.target_index - 1]
            jd = hit.jd_ut1
            vertices[body][jd].add((line.plot_deg, declination(body, jd)))
            crossings.append(EbertinDeclinationCrossing(
                jd, body, line.name, "natal", aspect, declination(body, jd), line.declination_deg,
                line.plot_deg, hit.residual_deg, hit.motion,
            ))

    for body, target in combinations(movers, 2):
        for sense, aspect in ((1, "parallel"), (-1, "contraparallel")):
            result = _scan(lambda jd: Fraction(declination(body, jd)) - sense * Fraction(declination(target, jd)),
                           _ZERO, start, end, (body, target), linear=True)
            for hit in result.passes:
                jd = hit.jd_ut1
                bracket = hit.bracket
                assert bracket is not None  # The linear solver always returns its root bracket.
                first, second = (
                    bracket.interpolate(declination(name, bracket.low), declination(name, bracket.high))
                    for name in (body, target)
                )
                if sense == -1 and first == second == 0:
                    continue
                plot, first, second = float(abs(first)), float(first), float(second)
                vertices[body][jd].add((plot, first))
                vertices[target][jd].add((plot, second))
                crossings.append(EbertinDeclinationCrossing(
                    jd, body, target, "moving", aspect, first, second, plot, hit.residual_deg, hit.motion,
                ))

    tracks = []
    for body in movers:
        knots = vertices[body]
        for jd in (*times, *extrema[body]):
            if jd not in knots:
                value = declination(body, jd)
                knots[jd].add((abs(value), value))
        points = tuple(EbertinDeclinationPoint(jd, value, plot)
                       for jd, values in sorted(knots.items()) for plot, value in sorted(values))
        tracks.append(EbertinDeclinationTrack(body, points, extrema[body], tuple(sorted(equators[body]))))
    crossings.sort(key=lambda event: (event.jd_ut1, event.body, event.target_kind, event.target, event.aspect))
    return EbertinDeclinationEphemeris(start, end, step, tuple(tracks), lines, tuple(crossings))

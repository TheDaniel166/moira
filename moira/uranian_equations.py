"""Static witnesses and bounded event-time search of Witte's longitude pictures."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from typing import Literal

from ._fixed_aspect_search import _FixedScanPolicy, _scan_fixed_aspects
from .constants import Body
from .julian import greenwich_mean_sidereal_time
from .spk_reader import KernelReader, get_reader
from .uranian_lunar import _life_year
from .uranian_pictures import (
    UranianFactor, _CIRCLE, _Layer, _degrees, _display_longitude, _signed_offset, _weighted_phase_motion,
)
from .uranian_rectification import UranianRectificationOperand, _DIALS
from .uranian_timing import UranianActivationWindow, _index_epoch, _location, _midnight, _observed

__all__ = [
    "UranianLongitudeExpression", "UranianLongitudeEquation", "UranianLongitudeEquationResult",
    "UranianEquationPass", "UranianEquationSearch", "uranian_evaluate_longitude_equation", "uranian_equation_search",
]

_WITTE_EQUATIONS = "https://www.astrax.de/pdf/44_Direktionen%20und%20Planetenbilder.pdf#page=4"
_Clock = Literal["witte_birthday", "kroncke_index"]
_Key = tuple[_Layer, str]


@dataclass(frozen=True, slots=True)
class UranianLongitudeExpression:
    """One signed longitude sum, or one two-ended midpoint axis."""

    add: tuple[UranianRectificationOperand, ...]
    subtract: tuple[UranianRectificationOperand, ...] = ()
    midpoint: bool = False

    def __post_init__(self) -> None:
        add, subtract = tuple(self.add), tuple(self.subtract)
        if not (add or subtract) or any(not isinstance(op, UranianRectificationOperand) for op in (*add, *subtract)):
            raise ValueError("longitude expressions require typed operands")
        if type(self.midpoint) is not bool or (self.midpoint and (len(add) != 2 or subtract)):
            raise ValueError("a midpoint requires two addends")
        object.__setattr__(self, "add", add)
        object.__setattr__(self, "subtract", subtract)


@dataclass(frozen=True, slots=True)
class UranianLongitudeEquation:
    """A dial equality between two expressions with an optional angular offset."""

    label: str
    left: UranianLongitudeExpression
    right: UranianLongitudeExpression | None = None
    angle_deg: float | Fraction = 0.0
    dial_deg: float = 360.0
    orb_deg: float | Fraction = 1.0

    def __post_init__(self) -> None:
        if not isinstance(self.label, str) or not self.label.strip():
            raise ValueError("longitude equation needs a label")
        if not isinstance(self.left, UranianLongitudeExpression) or (
            self.right is not None and not isinstance(self.right, UranianLongitudeExpression)
        ):
            raise ValueError("longitude equation requires typed expressions")
        _degrees(self.angle_deg, "equation angle")
        if _degrees(self.dial_deg, "equation dial") not in _DIALS:
            raise ValueError("equation dial must be 360°, 180°, 90°, 45°, or 22.5°")
        if not 0 <= _degrees(self.orb_deg, "equation orb") <= _period(self) / 2:
            raise ValueError("equation orb must be between zero and half the contact period")
        object.__setattr__(self, "label", self.label.strip())


@dataclass(frozen=True, slots=True)
class UranianLongitudeEquationResult:
    """Operand positions and the signed residual of one folded equation."""

    equation: UranianLongitudeEquation
    factors: tuple[UranianFactor, ...]
    left_longitudes_deg: tuple[float, ...]
    right_longitudes_deg: tuple[float, ...]
    signed_residual_deg: float
    within_orb: bool
    period_deg: float


@dataclass(frozen=True, slots=True)
class UranianEquationPass:
    """An isolated event-time equality with its equivalent branch and motion."""

    jd_ut1: float
    branch_deg: float
    motion: str
    result: UranianLongitudeEquationResult
    progressed_jd_ut1: float | None


@dataclass(frozen=True, slots=True)
class UranianEquationSearch:
    """Finite event-time coverage for a fixed birth and one equation."""

    equation: UranianLongitudeEquation
    natal_jd_ut1: float
    start_jd_ut1: float
    end_jd_ut1: float
    natal_location: tuple[float, float]
    event_location: tuple[float, float]
    progression_clock: _Clock
    passes: tuple[UranianEquationPass, ...]
    windows: tuple[UranianActivationWindow, ...]
    constant_result: UranianLongitudeEquationResult | None
    complete: bool
    reasons: tuple[str, ...]
    evaluations: int
    scanned_intervals: tuple[tuple[float, float], ...]
    source: str = _WITTE_EQUATIONS


def _phase_scale(equation: UranianLongitudeEquation) -> int:
    return 2 if equation.left.midpoint or (equation.right is not None and equation.right.midpoint) else 1


def _period(equation: UranianLongitudeEquation) -> Fraction:
    return min(Fraction(equation.dial_deg), _CIRCLE / _phase_scale(equation))


def _key(op: UranianRectificationOperand) -> _Key:
    return op.layer, op.name


def _coefficients(equation: UranianLongitudeEquation) -> Counter[_Key]:
    coeffs: Counter[_Key] = Counter()
    for expression, sign in ((equation.left, 1), (equation.right, -1)):
        if expression is not None:
            weight = sign * (1 if expression.midpoint else _phase_scale(equation))
            for operand in expression.add:
                coeffs[_key(operand)] += weight
            for operand in expression.subtract:
                coeffs[_key(operand)] -= weight
    return coeffs


def _total(expr: UranianLongitudeExpression | None, values: Mapping[_Key, Fraction]) -> Fraction:
    if expr is None:
        return Fraction()
    result = sum((values[_key(op)] for op in expr.add), Fraction()) - sum(
        (values[_key(op)] for op in expr.subtract), Fraction(),
    )
    return result / 2 if expr.midpoint else result


def _measure(equation: UranianLongitudeEquation, values: Mapping[_Key, Fraction]) -> UranianLongitudeEquationResult:
    left, right = _total(equation.left, values), _total(equation.right, values)
    period = _period(equation)
    residual = _signed_offset(left - right - Fraction(equation.angle_deg), period)

    def ends(value: Fraction, expr: UranianLongitudeExpression | None) -> tuple[float, ...]:
        if expr is not None and expr.midpoint:
            first = value % 180
            return _display_longitude(first, _CIRCLE), _display_longitude(first + 180, _CIRCLE)
        return (_display_longitude(value, _CIRCLE),)

    return UranianLongitudeEquationResult(
        equation, tuple(UranianFactor(name, _display_longitude(value, _CIRCLE), layer) for (layer, name), value in values.items()),
        ends(left, equation.left), ends(right, equation.right), float(residual),
        abs(residual) <= Fraction(equation.orb_deg), float(period),
    )


def uranian_evaluate_longitude_equation(
    equation: UranianLongitudeEquation, factors: Iterable[UranianFactor],
) -> UranianLongitudeEquationResult:
    """Evaluate a mixed-layer picture against a supplied longitude snapshot."""
    if not isinstance(equation, UranianLongitudeEquation):
        raise ValueError("provide a typed longitude equation")
    values = {}
    for factor in factors:
        if not isinstance(factor, UranianFactor):
            raise ValueError("supply typed Uranian factor positions")
        key = factor.layer, UranianRectificationOperand(factor.name, factor.layer).name
        if key in values:
            raise ValueError(f"duplicate equation factor {key}")
        values[key] = Fraction(factor.longitude_deg)
    keys = _coefficients(equation)
    if not keys.keys() <= values.keys():
        raise ValueError(f"missing equation factors: {sorted(keys.keys() - values.keys())}")
    return _measure(equation, {key: values[key] for key in keys})


def _event_weights(coefficients: Counter[_Key]) -> tuple[tuple[_Key, int], ...]:
    moving: Counter[_Key] = Counter()
    for (layer, name), weight in coefficients.items():
        if layer == "directed":
            # A directed factor is radix + progressed Sun - radix Sun.
            moving["progressed", Body.SUN] += weight
        elif layer != "natal" and name != "Aries Point":
            moving[layer, name] += weight
    return tuple((key, weight) for key, weight in moving.items() if weight)


def uranian_equation_search(
    equation: UranianLongitudeEquation, start_jd_ut1: float, end_jd_ut1: float, *,
    natal_jd_ut1: float, latitude_deg: float, longitude_deg: float,
    event_location: tuple[float, float] | None = None, progression_clock: _Clock = "witte_birthday",
    max_evaluations: int = 20000, reader: KernelReader | None = None,
) -> UranianEquationSearch:
    """Find when a fixed birth's mixed-layer equation holds over an event interval.

    Witte's birthday key and Kröncke's interpolated index are explicit
    alternatives. Completeness describes the finite scan under its budget.
    """
    if not isinstance(equation, UranianLongitudeEquation):
        raise ValueError("provide a typed longitude equation")
    natal = float(_degrees(natal_jd_ut1, "natal UT1 Julian date"))
    start = float(_degrees(start_jd_ut1, "start UT1 Julian date"))
    end = float(_degrees(end_jd_ut1, "end UT1 Julian date"))
    if not natal <= start < end:
        raise ValueError("equation search bounds must be ordered and at or after birth")
    if progression_clock not in ("witte_birthday", "kroncke_index"):
        raise ValueError("unsupported Uranian progression clock")
    if type(max_evaluations) is not int or max_evaluations < 1:
        raise ValueError("max_evaluations must be a positive integer")
    birth_place = _location(latitude_deg, longitude_deg)
    place = birth_place if event_location is None else _location(*event_location)
    reader = reader if reader is not None else get_reader()
    coefficients = _coefficients(equation)
    moving = _event_weights(coefficients)
    operands = {
        layer: tuple(name for operand_layer, name in coefficients if operand_layer == layer)
        for layer in ("natal", "progressed", "directed", "transiting")
    }
    directed = operands["directed"]
    needs_arc = bool(directed)
    birth_names = tuple(dict.fromkeys((*operands["natal"], *directed, *((Body.SUN,) if needs_arc else ()))))
    progress_names = tuple(dict.fromkeys((*operands["progressed"], *((Body.SUN,) if needs_arc else ()))))
    birth = _observed(natal, birth_place, birth_names, reader) if birth_names else {}
    birth_day = _midnight(natal)
    birth_clock = natal - birth_day
    sidereal = greenwich_mean_sidereal_time(birth_day) if progression_clock == "kroncke_index" and progress_names else 0.0

    def progress_epoch(event: float) -> float:
        if progression_clock == "kroncke_index":
            day = _midnight(event - birth_clock)
            before = _index_epoch(natal, day, sidereal)
            after = _index_epoch(natal, day + 1, sidereal)
            return before + (after - before) * (event - day - birth_clock)
        age, birthday, next_birthday = _life_year(natal, event)
        return natal + age + (event - birthday) / (next_birthday - birthday)

    @lru_cache(maxsize=max_evaluations)
    def sample(event: float) -> tuple[dict[_Key, Fraction], tuple[Fraction, ...], float | None]:
        epoch = progress_epoch(event) if progress_names else None
        progress_place = place if progression_clock == "kroncke_index" else birth_place
        progressed = _observed(epoch, progress_place, progress_names, reader) if epoch is not None else {}
        transiting = _observed(event, place, operands["transiting"], reader) if operands["transiting"] else {}
        arc = Fraction(progressed[Body.SUN]) - Fraction(birth[Body.SUN]) if needs_arc else Fraction()
        positions = {"natal": birth, "progressed": progressed, "transiting": transiting, "directed": birth}
        values = {
            key: Fraction(positions[key[0]][key[1]]) + (arc if key[0] == "directed" else 0)
            for key in coefficients
        }
        physical = tuple(Fraction(positions[layer][name]) for (layer, name), _ in moving)
        return values, physical, epoch

    if not moving:
        result = _measure(equation, sample(start)[0])
        windows = (UranianActivationWindow(start, end, "clipped", "clipped"),) if result.within_orb else ()
        return UranianEquationSearch(
            equation, natal, start, end, birth_place, place, progression_clock,
            (), windows, result, True, (), 1, ((start, end),),
        )

    def phase(event: float) -> Fraction:
        values, _, _ = sample(event)
        return sum((weight * values[key] for key, weight in coefficients.items()), Fraction())

    weights = tuple(weight for _, weight in moving)

    def motion(before: float, after: float) -> tuple[Fraction, Fraction]:
        return _weighted_phase_motion(sample(before)[1], sample(after)[1], weights)

    scale = _phase_scale(equation)
    period = _period(equation)
    phase_period = period * scale
    angle = Fraction(equation.angle_deg) * scale % phase_period
    orb = Fraction(equation.orb_deg)
    full_orb = orb == period / 2
    targets = tuple((angle + i * phase_period, 0, 0 if full_orb else orb * scale) for i in range(int(_CIRCLE / phase_period)))
    fast = any(layer == "transiting" and name in ("ASC", "MC") for (layer, name), _ in moving)
    policy = _FixedScanPolicy(
        step_days=1 / 48 if fast else 0.5, time_tolerance_days=0.25 / 86400,
        angular_tolerance_deg=2e-5 * scale, curvature_tolerance_deg=0.1 * scale,
        max_evaluations=max_evaluations, max_subdivisions=max_evaluations, max_depth=18,
        velocity_step_days=1 / 1440, stationary_rate_tolerance=2e-5 * scale,
    )
    scan = _scan_fixed_aspects(
        phase, targets, ((start, end, "clipped", "clipped"),), policy, exact_phase=True, phase_motion=motion,
    )
    windows = (UranianActivationWindow(start, end, "clipped", "clipped"),) if full_orb else tuple(
        UranianActivationWindow(window.start, window.end, window.entry_status, window.exit_status)
        for window in scan.windows
    )
    return UranianEquationSearch(
        equation, natal, start, end, birth_place, place, progression_clock,
        tuple(UranianEquationPass(
            hit.jd_ut1, float(targets[hit.target_index][0] / scale), hit.motion,
            _measure(equation, sample(hit.jd_ut1)[0]), sample(hit.jd_ut1)[2],
        ) for hit in scan.passes),
        windows, None, scan.complete, scan.reasons, scan.evaluations, scan.scanned_intervals,
    )

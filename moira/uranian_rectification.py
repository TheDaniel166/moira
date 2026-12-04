"""Witte's birth-time search against caller-selected planetary equations."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache

from ._fixed_aspect_search import _FixedScanPolicy, _scan_fixed_aspects
from .spk_reader import KernelReader, get_reader
from .uranian_lunar import _life_year
from .uranian_pictures import _CIRCLE, _Layer, _degrees, _display_longitude, _signed_offset
from .uranian_timing import UranianActivationWindow, _factor_names, _location, _observed

__all__ = [
    "UranianRectificationOperand", "UranianRectificationEquation", "UranianRectificationContact",
    "UranianRectificationRow", "UranianRectificationCandidate", "UranianRectificationResult",
    "UranianRectificationSolarWitness", "UranianRectificationSolarEstimate",
    "uranian_birth_time_rectification", "uranian_rectification_solar_estimate",
]

_ALTONA = "https://www.astrax.de/pdf/11_Die%20Bestimmung%20der%20unbekannten%20Geburtszeit.pdf#page=3"
_HAMBURG = "https://astrologiewslforum.astrax.de/viewtopic.php?t=464#p982"
_DIALS = (360, 180, 90, 45, 22.5)
_FIXED_NATAL_FACTORS = ("Moon", "ASC", "MC")
# Resolve individual factor motion on short stencils before folding a sum.
_MAX_SCAN_STEP_MINUTES = 5.0


@dataclass(frozen=True, slots=True)
class UranianRectificationOperand:
    """One canonically named factor and its chart layer in an equation."""

    name: str
    layer: _Layer = "natal"

    def __post_init__(self) -> None:
        if self.layer not in ("natal", "progressed", "directed", "transiting"):
            raise ValueError("Rectification operand layer must be natal, progressed, directed, or transiting")
        object.__setattr__(self, "name", _factor_names((self.name,))[0])


@dataclass(frozen=True, slots=True)
class UranianRectificationEquation:
    """An event hypothesis in which the left sum meets the right sum plus an angle."""

    label: str
    event_jd_ut1: float
    left: tuple[UranianRectificationOperand, ...]
    right: tuple[UranianRectificationOperand, ...] = ()
    angle_deg: float = 0.0
    dial_deg: float = 360.0
    orb_deg: float = 1.0
    event_location: tuple[float, float] | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.label, str) or not self.label.strip():
            raise ValueError("Rectification equation label must be nonempty")
        _degrees(self.event_jd_ut1, "event UT1 Julian date")
        if any(not isinstance(side, (list, tuple)) for side in (self.left, self.right)):
            raise ValueError("Rectification equation sides must contain typed operands")
        left, right = tuple(self.left), tuple(self.right)
        if not (left or right) or any(not isinstance(item, UranianRectificationOperand) for item in (*left, *right)):
            raise ValueError("Rectification equation sides must contain typed operands")
        _degrees(self.angle_deg, "equation angle")
        dial = _degrees(self.dial_deg, "equation dial")
        orb = _degrees(self.orb_deg, "equation orb")
        if dial not in _DIALS:
            raise ValueError("Rectification dial must be 360°, 180°, 90°, 45°, or 22.5°")
        if not 0 <= orb <= dial / 2:
            raise ValueError("Rectification orb must be between zero and half the dial")
        if self.event_location is not None:
            if not isinstance(self.event_location, (tuple, list)) or len(self.event_location) != 2:
                raise ValueError("Event location must contain latitude and longitude")
            object.__setattr__(self, "event_location", _location(*self.event_location))
        object.__setattr__(self, "label", self.label.strip())
        object.__setattr__(self, "left", left)
        object.__setattr__(self, "right", right)


@dataclass(frozen=True, slots=True)
class UranianRectificationContact:
    """Exact times, inclusive orb windows, and scan evidence for one equation."""

    equation: UranianRectificationEquation
    exact_jd_ut1: tuple[float, ...]
    windows: tuple[UranianActivationWindow, ...]
    evaluations: int
    complete: bool
    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class UranianRectificationRow:
    """How well a candidate birth satisfies a single selected event equation."""

    label: str
    left_longitude_deg: float
    right_longitude_deg: float
    signed_offset_deg: float
    within_orb: bool
    progressed_jd_ut1: float | None
    solar_arc_deg: float | None


@dataclass(frozen=True, slots=True)
class UranianRectificationCandidate:
    """One trial birth epoch and its cross-event comparison."""

    birth_jd_ut1: float
    moon_deg: float
    ascendant_deg: float
    midheaven_deg: float
    rows: tuple[UranianRectificationRow, ...]


@dataclass(frozen=True, slots=True)
class UranianRectificationResult:
    """A bounded rectification search with equation-wise and candidate evidence."""

    birth_start_jd_ut1: float
    birth_end_jd_ut1: float
    latitude_deg: float
    longitude_deg: float
    step_minutes: float
    contacts: tuple[UranianRectificationContact, ...]
    candidates: tuple[UranianRectificationCandidate, ...]
    sources: tuple[str, str] = (_ALTONA, _HAMBURG)

    @property
    def complete(self) -> bool:
        """Whether each declared finite equation scan completed."""
        return all(contact.complete for contact in self.contacts)


@dataclass(frozen=True, slots=True)
class UranianRectificationSolarWitness:
    """A selected group of progressed Sun positions and event solar arcs."""

    label: str
    progressed_suns_deg: tuple[float, ...]
    solar_arcs_deg: tuple[float, ...]

    def __post_init__(self) -> None:
        if not isinstance(self.label, str) or not self.label.strip():
            raise ValueError("Solar witness label must be nonempty")
        for field in ("progressed_suns_deg", "solar_arcs_deg"):
            values = getattr(self, field)
            if not isinstance(values, (tuple, list)) or not values:
                raise ValueError("Solar witnesses need progressed Suns and event solar arcs")
            for value in values:
                _degrees(value, field)
            object.__setattr__(self, field, tuple(values))
        object.__setattr__(self, "label", self.label.strip())


@dataclass(frozen=True, slots=True)
class UranianRectificationSolarEstimate:
    """Per-witness natal Suns and their combined estimate in witness order."""

    witnesses: tuple[UranianRectificationSolarWitness, ...]
    natal_sun_estimates_deg: tuple[float, ...]
    mean_natal_sun_deg: float


def _unwrapped_mean(values: Iterable[Fraction]) -> Fraction:
    first, *rest = values
    offsets = (Fraction(0), *(_signed_offset(value - first, _CIRCLE) for value in rest))
    if max(offsets) - min(offsets) >= 180:
        raise ValueError("Solar witness means require an arc shorter than 180°")
    return (first + sum(offsets) / len(offsets)) % _CIRCLE


def uranian_rectification_solar_estimate(
    witnesses: Iterable[UranianRectificationSolarWitness],
) -> UranianRectificationSolarEstimate:
    """Infer Witte's natal Sun from selected progressed aspects and event arcs.

    For each witness group, subtract the mean event solar arc from the mean
    progressed Sun. Average the resulting natal Suns with equal group weight
    and unwrap groups through Aries when needed. The selected progressions and
    arcs can come from computed or historical ephemerides.
    """
    witnesses = tuple(witnesses)
    if not witnesses or any(not isinstance(w, UranianRectificationSolarWitness) for w in witnesses):
        raise ValueError("Provide typed solar witnesses")
    if len({w.label for w in witnesses}) != len(witnesses):
        raise ValueError("Solar witness labels must be unique")
    estimates = tuple(
        _unwrapped_mean(map(Fraction, w.progressed_suns_deg)) - _unwrapped_mean(map(Fraction, w.solar_arcs_deg))
        for w in witnesses
    )
    return UranianRectificationSolarEstimate(
        witnesses, tuple(_display_longitude(value, _CIRCLE) for value in estimates),
        _display_longitude(_unwrapped_mean(estimates), _CIRCLE),
    )


@dataclass(frozen=True, slots=True)
class _EquationSample:
    """Unfolded sums and solar direction geometry at a sampled birth instant."""

    left: Fraction
    right: Fraction
    progressed_jd: float | None
    arc: Fraction | None
    variable_longitudes: tuple[Fraction, ...]


def _variable_terms(equation: UranianRectificationEquation) -> tuple[tuple[_Layer, str, int], ...]:
    counts = Counter(equation.left)
    counts.subtract(equation.right)
    coefficients: Counter[tuple[_Layer, str]] = Counter()
    for op, count in counts.items():
        if op.layer == "transiting" or op.name == "Aries Point":
            continue
        if op.layer == "directed":
            coefficients["natal", op.name] += count
            coefficients["progressed", "Sun"] += count
            coefficients["natal", "Sun"] -= count
        else:
            coefficients[op.layer, op.name] += count
    return tuple((layer, name, count) for (layer, name), count in coefficients.items() if count)


def _equation_sampler(
    equation: UranianRectificationEquation, natal_at: Callable[[float], dict[str, float]],
    birthplace: tuple[float, float], reader: KernelReader, terms: tuple[tuple[_Layer, str, int], ...],
) -> Callable[[float], _EquationSample]:
    operands = (*equation.left, *equation.right)
    event = float(equation.event_jd_ut1)
    transit_names = tuple(dict.fromkeys(op.name for op in operands if op.layer == "transiting"))
    progress_names = tuple(dict.fromkeys(op.name for op in operands if op.layer == "progressed"))
    uses_arc = any(op.layer == "directed" and op.name != "Aries Point" for op in operands)
    if uses_arc and "Sun" not in progress_names:
        progress_names = (*progress_names, "Sun")
    transits = _observed(event, equation.event_location or birthplace, transit_names, reader)

    @lru_cache(maxsize=4096)
    def sample(birth: float) -> _EquationSample:
        natal = natal_at(birth)
        epoch = None
        progressed = {}
        arc = None
        if progress_names:
            age, start, end = _life_year(birth, event)
            epoch = birth + age + (event - start) / (end - start)
            progressed = _observed(epoch, birthplace, progress_names, reader)
            if uses_arc:
                arc = (Fraction(progressed["Sun"]) - Fraction(natal["Sun"])) % _CIRCLE

        layers = {"natal": natal, "progressed": progressed, "transiting": transits, "directed": natal}

        def total(side: tuple[UranianRectificationOperand, ...]) -> Fraction:
            values = []
            for item in side:
                longitude = Fraction(layers[item.layer][item.name])
                if item.layer == "directed" and item.name != "Aries Point" and arc is not None:
                    longitude += arc
                values.append(longitude)
            return sum(values, Fraction())

        variable_longitudes = tuple(Fraction(layers[layer][name]) for layer, name, _ in terms)
        return _EquationSample(total(equation.left), total(equation.right), epoch, arc, variable_longitudes)

    return sample


def _row(equation: UranianRectificationEquation, sample: _EquationSample) -> UranianRectificationRow:
    residual = _signed_offset(sample.left - sample.right - Fraction(equation.angle_deg), Fraction(equation.dial_deg))
    return UranianRectificationRow(
        equation.label, _display_longitude(sample.left, _CIRCLE), _display_longitude(sample.right, _CIRCLE),
        float(residual), abs(residual) <= Fraction(equation.orb_deg), sample.progressed_jd,
        None if sample.arc is None else _display_longitude(sample.arc, _CIRCLE),
    )


def _search_equation(
    equation: UranianRectificationEquation, start: float, end: float,
    sample: Callable[[float], _EquationSample], policy: _FixedScanPolicy, weights: tuple[int, ...],
) -> UranianRectificationContact:
    varies = bool(weights)
    if start == end or not varies:
        row = _row(equation, sample(start))
        exact = (start,) if varies and row.signed_offset_deg == 0 else ()
        windows = (UranianActivationWindow(start, end, "clipped", "clipped"),) if row.within_orb else ()
        return UranianRectificationContact(equation, exact, windows, 1, True, ())

    def phase(jd: float) -> Fraction:
        parts = sample(jd)
        return parts.left - parts.right

    def phase_motion(before: float, after: float) -> tuple[Fraction, Fraction]:
        start_angles = sample(before).variable_longitudes
        end_angles = sample(after).variable_longitudes
        increments = tuple(
            weight * _signed_offset(b - a, _CIRCLE)
            for a, b, weight in zip(start_angles, end_angles, weights, strict=True)
        )
        return sum(increments, Fraction()), sum(map(abs, increments), Fraction())

    dial = Fraction(equation.dial_deg)
    start_phase = Fraction(equation.angle_deg) % dial
    orb = Fraction(equation.orb_deg)
    full_orb = orb == dial / 2
    targets = tuple((start_phase + i * dial, 0, 0 if full_orb else orb) for i in range(int(_CIRCLE / dial)))
    scan = _scan_fixed_aspects(
        phase, targets, ((start, end, "clipped", "clipped"),), policy, exact_phase=True, phase_motion=phase_motion,
    )
    windows = (
        (UranianActivationWindow(start, end, "clipped", "clipped"),) if full_orb
        else tuple(UranianActivationWindow(w.start, w.end, w.entry_status, w.exit_status) for w in scan.windows)
    )
    return UranianRectificationContact(
        equation, tuple(p.jd_ut1 for p in scan.passes), windows, scan.evaluations, scan.complete, scan.reasons,
    )


def uranian_birth_time_rectification(
    birth_start_jd_ut1: float, birth_end_jd_ut1: float, latitude_deg: float, longitude_deg: float,
    equations: Iterable[UranianRectificationEquation], *, step_minutes: float = 5.0,
    max_evaluations: int = 5000, reader: KernelReader | None = None,
) -> UranianRectificationResult:
    """Test Witte-style Moon and angle hypotheses over a bounded birth window.

    Each equation tests left minus right against its target angle. The orb
    and dial apply to the sums. Progression uses one ephemeris day per UT1
    birthday year, with the fraction of the actual year; directions use
    the resulting solar arc. Return every witnessed contact and compare the
    hypotheses at their exact times, window edges and window midpoints.
    The finite scan limits the initial sampling step to five minutes and
    subdivides based on the unfolded motion of the equation's operands.
    Each equation retains its coverage status.
    """
    start = float(_degrees(birth_start_jd_ut1, "birth start UT1 Julian date"))
    end = float(_degrees(birth_end_jd_ut1, "birth end UT1 Julian date"))
    if not 0 <= end - start <= 1:
        raise ValueError("Rectification birth window must be ordered and span at most one UT1 day")
    birthplace = _location(latitude_deg, longitude_deg)
    step = float(_degrees(step_minutes, "rectification step"))
    if step <= 0 or start + step / 1440 == start:
        raise ValueError("Rectification step must be positive at the Julian date resolution")
    if type(max_evaluations) is not int or max_evaluations < 1:
        raise ValueError("Rectification evaluation budget must be a positive integer per equation")

    equations = tuple(equations)
    if not equations or any(not isinstance(item, UranianRectificationEquation) for item in equations):
        raise ValueError("Provide typed rectification equations")
    if len({eq.label for eq in equations}) != len(equations):
        raise ValueError("Rectification equation labels must be unique")
    if any(eq.event_jd_ut1 < end for eq in equations):
        raise ValueError("Rectification events must be at or after the end of the birth window")

    reader = reader if reader is not None else get_reader()
    natal_names = (
        op.name for eq in equations for op in (*eq.left, *eq.right) if op.layer in ("natal", "directed")
    )
    names = tuple(dict.fromkeys(("Sun", *_FIXED_NATAL_FACTORS, *natal_names)))

    @lru_cache(maxsize=8192)
    def natal_at(birth: float) -> dict[str, float]:
        return _observed(birth, birthplace, names, reader)

    terms = tuple(_variable_terms(eq) for eq in equations)
    samplers = tuple(
        _equation_sampler(eq, natal_at, birthplace, reader, variables)
        for eq, variables in zip(equations, terms, strict=True)
    )
    policy = _FixedScanPolicy(
        step_days=min(step, _MAX_SCAN_STEP_MINUTES) / 1440,
        time_tolerance_days=0.25 / 86400, angular_tolerance_deg=2e-5,
        curvature_tolerance_deg=0.1, max_evaluations=max_evaluations, max_subdivisions=max_evaluations,
        max_depth=18, velocity_step_days=1 / 1440, stationary_rate_tolerance=2e-5,
    )
    contacts = tuple(
        _search_equation(eq, start, end, sample, policy, tuple(count for _, _, count in variables))
        for eq, sample, variables in zip(equations, samplers, terms, strict=True)
    )
    trials = {start, end}
    for contact in contacts:
        trials.update(contact.exact_jd_ut1)
        for window in contact.windows:
            trials.update((window.start_jd_ut1, window.end_jd_ut1, (window.start_jd_ut1 + window.end_jd_ut1) / 2))

    candidates = []
    for birth in sorted(trials):
        natal = natal_at(birth)
        rows = tuple(_row(eq, sample(birth)) for eq, sample in zip(equations, samplers, strict=True))
        candidates.append(UranianRectificationCandidate(birth, natal["Moon"], natal["ASC"], natal["MC"], rows))
    return UranianRectificationResult(start, end, *birthplace, step, contacts, tuple(candidates))

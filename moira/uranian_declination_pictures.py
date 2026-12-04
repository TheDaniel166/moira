"""Witte's planetary-picture equations on the signed declination line."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from .uranian_declination import UranianSolarArcDeclinationProfile, _orb, _signed_latitude

__all__ = [
    "UranianDeclinationOperand", "UranianDeclinationValue", "UranianDeclinationExpression",
    "UranianDeclinationEquation", "UranianDeclinationEquationResult", "UranianDeclinationPictureProfile",
    "uranian_declination_picture_profile",
]

_WITTE_SIGNED = "https://www.astrax.de/pdf/46_Ein%20Beitrag%20zur%20kriminalistischen%20Studie%2C%20Deklinationen.%201%2B2.pdf#page=4"
_DeclinationLayer = Literal["natal", "progressed", "directed", "transiting", "reference"]


@dataclass(frozen=True, slots=True)
class UranianDeclinationOperand:
    """Name and layer of a physical or geographic declination witness."""

    name: str
    layer: _DeclinationLayer = "natal"

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("declination operand needs a name")
        if self.layer not in ("natal", "progressed", "directed", "transiting", "reference"):
            raise ValueError("invalid declination operand layer")
        object.__setattr__(self, "name", self.name.strip())


@dataclass(frozen=True, slots=True)
class UranianDeclinationValue:
    """One signed physical input, preserving a supplied rational value."""

    operand: UranianDeclinationOperand
    declination_deg: float | Fraction

    def __post_init__(self) -> None:
        if not isinstance(self.operand, UranianDeclinationOperand):
            raise ValueError("declination requires a typed operand")
        value = _signed_latitude(self.declination_deg, "declination")
        normalized = value if isinstance(self.declination_deg, Fraction) else float(value)
        object.__setattr__(self, "declination_deg", normalized)


@dataclass(frozen=True, slots=True)
class UranianDeclinationExpression:
    """A signed sum, difference, or two-factor midpoint."""

    add: tuple[UranianDeclinationOperand, ...]
    subtract: tuple[UranianDeclinationOperand, ...] = ()
    midpoint: bool = False

    def __post_init__(self) -> None:
        add, subtract = tuple(self.add), tuple(self.subtract)
        if not (add or subtract) or any(not isinstance(op, UranianDeclinationOperand) for op in (*add, *subtract)):
            raise ValueError("declination expressions require typed operands")
        if type(self.midpoint) is not bool or (self.midpoint and (len(add) != 2 or subtract)):
            raise ValueError("a midpoint requires two addends")
        object.__setattr__(self, "add", add)
        object.__setattr__(self, "subtract", subtract)


@dataclass(frozen=True, slots=True)
class UranianDeclinationEquation:
    """Two expressions to compare along the same linear axis."""

    label: str
    left: UranianDeclinationExpression
    right: UranianDeclinationExpression

    def __post_init__(self) -> None:
        if not isinstance(self.label, str) or not self.label.strip():
            raise ValueError("declination equation needs a label")
        if not all(isinstance(expr, UranianDeclinationExpression) for expr in (self.left, self.right)):
            raise ValueError("declination equation requires typed expressions")
        object.__setattr__(self, "label", self.label.strip())


@dataclass(frozen=True, slots=True)
class UranianDeclinationEquationResult:
    """Signed totals, residual, and admission for one equation."""

    equation: UranianDeclinationEquation
    left_deg: float
    right_deg: float
    signed_residual_deg: float
    within_orb: bool


@dataclass(frozen=True, slots=True)
class UranianDeclinationPictureProfile:
    """Input witnesses and evaluated declination pictures."""

    values: tuple[UranianDeclinationValue, ...]
    latitude_deg: float | None
    orb_deg: float
    equations: tuple[UranianDeclinationEquationResult, ...]
    solar_arc_profile: UranianSolarArcDeclinationProfile | None = None
    source: str = _WITTE_SIGNED


def _from_solar_directions(profile: UranianSolarArcDeclinationProfile) -> tuple[UranianDeclinationValue, ...]:
    values = []
    for position in profile.positions:
        supplied = position.natal.natal_declination_deg
        values.extend((
            UranianDeclinationValue(
                UranianDeclinationOperand(position.natal.name),
                position.natal_declination_deg if supplied is None else supplied,
            ),
            UranianDeclinationValue(
                UranianDeclinationOperand(position.natal.name, "directed"), position.directed_declination_deg,
            ),
        ))
    return tuple(values)


def uranian_declination_picture_profile(
    values: Iterable[UranianDeclinationValue] | UranianSolarArcDeclinationProfile,
    equations: Iterable[UranianDeclinationEquation], *, latitude_deg: float | Fraction | None = None,
    orb_deg: float | Fraction = 1.0,
) -> UranianDeclinationPictureProfile:
    """Evaluate exact signed sums, differences, and midpoints without zodiac wrapping.

    The reference layer provides Equator, North Pole, and South Pole.
    Supplying latitude adds Zenith and Nadir under Witte's convention.
    A solar-arc profile supplies its natal and directed witnesses.
    """
    profile = values if isinstance(values, UranianSolarArcDeclinationProfile) else None
    if profile is not None and latitude_deg is None and profile.natal_location is not None:
        latitude_deg = profile.natal_location[0]
    latitude = None if latitude_deg is None else _signed_latitude(latitude_deg, "geographic latitude")
    orb = _orb(orb_deg)
    physical = _from_solar_directions(profile) if profile is not None else tuple(values)
    if any(not isinstance(value, UranianDeclinationValue) or value.operand.layer == "reference" for value in physical):
        raise ValueError("supply physical declination values and select geographic references by name")
    references = [("Equator", 0), ("North Pole", 90), ("South Pole", -90)]
    if latitude is not None:
        references.extend((("Zenith", latitude), ("Nadir", -latitude)))
    witnesses = (*physical, *(
        UranianDeclinationValue(UranianDeclinationOperand(name, "reference"), value)
        for name, value in references
    ))
    index = {(v.operand.layer, v.operand.name.casefold()): Fraction(v.declination_deg) for v in witnesses}
    if len(index) != len(witnesses):
        raise ValueError("duplicate declination operand in the same layer")
    formulas = tuple(equations)
    if not formulas or any(not isinstance(e, UranianDeclinationEquation) for e in formulas):
        raise ValueError("provide typed declination equations")

    def value(operand: UranianDeclinationOperand) -> Fraction:
        key = operand.layer, operand.name.casefold()
        if key not in index:
            raise ValueError(f"missing declination for {operand.name!r} in {operand.layer!r}")
        return index[key]

    def total(expr: UranianDeclinationExpression) -> Fraction:
        result = sum(map(value, expr.add), Fraction()) - sum(map(value, expr.subtract), Fraction())
        return result / 2 if expr.midpoint else result

    results = []
    for equation in formulas:
        left, right = total(equation.left), total(equation.right)
        residual = left - right
        results.append(UranianDeclinationEquationResult(
            equation, float(left), float(right), float(residual), abs(residual) <= orb,
        ))
    return UranianDeclinationPictureProfile(
        witnesses, None if latitude is None else float(latitude), float(orb), tuple(results), profile,
    )

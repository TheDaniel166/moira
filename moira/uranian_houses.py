"""Witte's and Lefeldt's six aligned Hamburg School house charts."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from .coordinates import ecliptic_to_equatorial
from .houses import _meridian
from .uranian_pictures import (
    UranianDiscoveredAxis, UranianFactor, UranianPictureProfile, _CIRCLE, _degrees, _display_longitude,
    uranian_discover_axes, uranian_picture_profile,
)

__all__ = [
    "UranianHousePlacement", "UranianHouseFrame", "UranianHousePicture", "UranianHouseProfile",
    "uranian_house_profile",
]

_WITTE_MERIDIAN = "https://www.astrax.de/pdf/38_Die%20Haeuser%20des%20Geburtsmeridians_1924_AstrBlaetter_55-60.pdf#page=3"
_LEFELDT = "https://www.astrax.de/pdf/WSL_Anleitg_Haeuser-Ordnung.pdf"
_MeridianMethod = Literal["equatorial", "equal_ecliptic"]


def _house_factor_key(name: str) -> str:
    key = name.strip().casefold()
    return "asc" if key == "ascendant" else key


@dataclass(frozen=True, slots=True)
class UranianHousePlacement:
    """A factor's original longitude and position in one aligned house frame."""

    frame: str
    factor: str
    longitude_deg: float
    house: int
    aligned_longitude_deg: float


@dataclass(frozen=True, slots=True)
class UranianHouseFrame:
    """One house wheel, with both zodiacal cusps and the Cancer-aligned cusps."""

    name: str
    anchor_longitude_deg: float
    anchor_house: int
    cusps_deg: tuple[float, ...]
    aligned_cusps_deg: tuple[float, ...]
    placements: tuple[UranianHousePlacement, ...]


@dataclass(frozen=True, slots=True)
class UranianHousePicture:
    """A complete equation with the house placements that admit its operands."""

    house: int
    axis: UranianDiscoveredAxis
    placements: tuple[UranianHousePlacement, ...]
    meridian_method: _MeridianMethod
    source: str = _LEFELDT


@dataclass(frozen=True, slots=True)
class UranianHouseProfile:
    """Lefeldt's six wheels and the policy used for the Meridian column."""

    frames: tuple[UranianHouseFrame, ...]
    meridian_method: _MeridianMethod
    sources: tuple[str, str] = (_LEFELDT, _WITTE_MERIDIAN)

    def placements_in_house(self, house: int) -> tuple[UranianHousePlacement, ...]:
        """Collect the factors in one numbered house across all six wheels."""
        if type(house) is not int or not 1 <= house <= 12:
            raise ValueError("house must be an integer from 1 through 12")
        return tuple(p for frame in self.frames for p in frame.placements if p.house == house)

    def picture_profile(self, house: int, axis_deg: float, *, dial_deg: float = 22.5,
                        orb_deg: float = 1.0) -> UranianPictureProfile:
        """Form pictures from unique factors in the selected numbered houses."""
        positions = {
            placement.factor: placement.longitude_deg for placement in self.placements_in_house(house)
        }
        return uranian_picture_profile(
            axis_deg, (UranianFactor(name, longitude) for name, longitude in positions.items()),
            dial_deg=dial_deg, orb_deg=orb_deg,
        )

    def discover_pictures(
        self,
        house: int,
        *,
        pairs: Iterable[tuple[str, str]] | None = None,
        dial_deg: float = 22.5,
        orb_deg: float = 1.0,
        min_terms: int = 2,
    ) -> tuple[UranianHousePicture, ...]:
        """Discover complete equations across wheels for one numbered house.

        Use the original zodiacal longitudes of its occupants. Every result
        carries all placements in that house for each participating factor,
        including placements on different wheels. Supply name pairs to
        restrict discovery to specific terms or replay a published equation.
        """
        placements_by_factor: dict[str, list[UranianHousePlacement]] = {}
        for placement in self.placements_in_house(house):
            placements_by_factor.setdefault(_house_factor_key(placement.factor), []).append(placement)
        factors = {
            key: UranianFactor(placements[0].factor, placements[0].longitude_deg)
            for key, placements in placements_by_factor.items()
        }

        def factor_for(name: str) -> UranianFactor:
            if not isinstance(name, str) or _house_factor_key(name) not in factors:
                raise ValueError(f"Unknown Uranian operand {name!r} in house {house}")
            return factors[_house_factor_key(name)]

        selected = None if pairs is None else ((factor_for(a), factor_for(b)) for a, b in pairs)
        axes = uranian_discover_axes(
            factors.values(), pairs=selected, dial_deg=dial_deg, orb_deg=orb_deg, min_terms=min_terms,
        )
        pictures = []
        for axis in axes:
            occupants = sorted({_house_factor_key(factor.name) for term in axis.terms for factor in term.factors})
            placements = tuple(p for key in occupants for p in placements_by_factor[key])
            pictures.append(UranianHousePicture(house, axis, placements, self.meridian_method))
        return tuple(pictures)


def uranian_house_profile(
    longitudes: Mapping[str, float],
    *,
    obliquity_deg: float,
    node_name: str = "Mean Node",
    meridian_method: _MeridianMethod = "equatorial",
) -> UranianHouseProfile:
    """Align the Earth, Meridian, Sun, Ascendant, Moon and Node house charts.

    Supply tropical ecliptic longitudes for MC, ASC (or Ascendant), Sun, Moon,
    the selected node and any other factors. Aries Point is automatically 0°.
    Witte's Meridian cusps project 30° divisions of right ascension onto the
    ecliptic. The explicit equal-ecliptic option reproduces the WSL example's
    MC column. The other five frames use 30° ecliptic houses in either case.
    Cusps start their houses. The overlays rotate each tenth cusp to 0° Cancer.
    """
    obliquity = float(_degrees(obliquity_deg, "obliquity"))
    if not 0 < obliquity < 90:
        raise ValueError("obliquity must lie strictly between 0° and 90°")
    if meridian_method not in ("equatorial", "equal_ecliptic"):
        raise ValueError("meridian_method must be equatorial or equal_ecliptic")
    if not isinstance(node_name, str) or not node_name.strip():
        raise ValueError("node_name must be a nonempty factor name")

    positions = {}
    for name, longitude in longitudes.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError("house factor names must be nonempty strings")
        key = _house_factor_key(name)
        if key in positions:
            raise ValueError(f"duplicate house factor {name!r}")
        positions[key] = (name.strip(), _degrees(longitude, name) % _CIRCLE)
    aries = positions.setdefault("aries point", ("Aries Point", _degrees(0, "Aries Point")))
    if aries[1] != 0:
        raise ValueError("Aries Point must be 0° tropical longitude")
    node_key = node_name.strip().casefold()
    required = ("mc", "sun", "asc", "moon", node_key)
    if len(set(required)) != len(required) or node_key == "aries point":
        raise ValueError("the lunar node must be a separate factor")
    for key in required:
        if key not in positions:
            raise ValueError(f"missing required Uranian house factor {key!r}")

    frames = []
    for frame, anchor, cusp_number in (
        ("earth", aries[1] + 90, 10), ("meridian", positions["mc"][1], 10),
        ("sun", positions["sun"][1], 4), ("ascendant", positions["asc"][1], 1),
        ("moon", positions["moon"][1], 10), ("node", positions[node_key][1], 1),
    ):
        anchor_deg = _display_longitude(anchor, _CIRCLE)
        if frame == "meridian" and meridian_method == "equatorial":
            armc, _ = ecliptic_to_equatorial(anchor_deg, 0, obliquity)
            computed = _meridian(armc, obliquity)
            computed[9] = anchor_deg
            computed[3] = _display_longitude(anchor + 180, _CIRCLE)
            cusps = tuple(computed)
        else:
            cusps = tuple(_display_longitude(anchor + 30 * (i - cusp_number), _CIRCLE) for i in range(1, 13))

        ordered = sorted((cusp, i) for i, cusp in enumerate(cusps, 1))
        boundaries, numbers = zip(*ordered)
        rotation = 90 - Fraction(cusps[9])
        placements = []
        for name, longitude in positions.values():
            lon = _display_longitude(longitude, _CIRCLE)
            house = numbers[bisect_right(boundaries, lon) - 1]
            aligned = _display_longitude(longitude + rotation, _CIRCLE)
            placements.append(UranianHousePlacement(frame, name, lon, house, aligned))
        frames.append(UranianHouseFrame(
            frame, anchor_deg, cusp_number, cusps,
            tuple(_display_longitude(Fraction(cusp) + rotation, _CIRCLE) for cusp in cusps), tuple(placements),
        ))
    return UranianHouseProfile(tuple(frames), meridian_method)

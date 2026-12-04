"""Hamburg School house charts, house reflections, and house-seeded pictures."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, fields
from fractions import Fraction
from itertools import combinations_with_replacement
from typing import Literal

from .coordinates import ecliptic_to_equatorial
from .houses import _meridian
from .midpoints import _VALID_DIALS, _midpoint
from .uranian_pictures import (
    UranianAxisTerm, UranianDiscoveredAxis, UranianFactor, UranianPictureProfile, _CIRCLE, _degrees,
    _discover_axes, _display_longitude, _evidence, _midpoint_axis_match, _signed_offset,
    uranian_picture_profile,
)

__all__ = [
    "UranianHousePlacement", "UranianHouseFrame", "UranianHousePicture", "UranianHouseProfile",
    "UranianHouseAxis", "UranianHouseAxisMatch", "UranianHouseReflection", "uranian_house_profile",
]

_WITTE_MERIDIAN = "https://www.astrax.de/pdf/38_Die%20Haeuser%20des%20Geburtsmeridians_1924_AstrBlaetter_55-60.pdf#page=3"
_LEFELDT = "https://www.astrax.de/pdf/WSL_Anleitg_Haeuser-Ordnung.pdf"
_LEFELDT_REFLECTIONS = "https://www.astrax.de/pdf/AstrologieGrundstrukturen.pdf#page=75"
_WITTE_PLANET_HOUSES = "https://www.astrax.de/pdf/41_Die%20Haeuser%20der%20Planeten_1924%20AstrBlaetter%20119-121.pdf#page=3"
_MeridianMethod = Literal["equatorial", "equal_ecliptic"]
_FIXED_HOUSE_WHEELS = {
    "aries point": "earth", "mc": "meridian", "sun": "sun", "asc": "ascendant", "moon": "moon",
}
_AMBIGUOUS_NODE = "The selected node is ambiguous in this older house profile. Rebuild it with the original node_name."

# Active to receiving house, including the self-arrows in Lefeldt's plate.
_MERIDIAN_REFLECTIONS = ((1, 12), (2, 11), (3, 10), (4, 9), (5, 8), (6, 7))
_ASCENDANT_REFLECTIONS = ((2, 2), (3, 1), (4, 12), (5, 11), (6, 10), (7, 9), (8, 8))
_HOUSE_REFLECTIONS = {
    "earth": ((1, 9), (2, 8), (3, 7), (4, 6), (5, 5), (11, 11), (12, 10)),
    "meridian": _MERIDIAN_REFLECTIONS,
    "sun": ((1, 6), (2, 5), (3, 4), (10, 9), (11, 8), (12, 7)),
    "ascendant": _ASCENDANT_REFLECTIONS,
    "moon": _MERIDIAN_REFLECTIONS,
    "node": _ASCENDANT_REFLECTIONS,
}


def _house_factor_key(name: str) -> str:
    key = name.strip().casefold()
    return "asc" if key == "ascendant" else key


def _named_pairs(
    pairs: Iterable[Sequence[str]], factors: Mapping[str, object], context: str,
) -> Iterable[tuple[str, str]]:
    """Resolve pair names in caller order, retaining the left-hand anchor."""
    error = "pairs must contain sequences of two nonempty factor names"
    if not isinstance(pairs, Iterable) or isinstance(pairs, (str, bytes, bytearray)):
        raise ValueError(error)
    for pair in pairs:
        if not isinstance(pair, Sequence) or isinstance(pair, (str, bytes, bytearray)) or len(pair) != 2:
            raise ValueError(error)
        keys = []
        for name in pair:
            if not isinstance(name, str) or not name.strip():
                raise ValueError(error)
            key = _house_factor_key(name)
            if key not in factors:
                raise ValueError(f"Unknown Uranian operand {name!r} {context}")
            keys.append(key)
        yield keys[0], keys[1]


def _restore_house_state(
    instance: UranianHouseAxisMatch | UranianHouseProfile, state: Sequence[object],
) -> None:
    """Fill appended slots with their defaults when reading older pickles."""
    for index, attribute in enumerate(fields(instance)):
        value = state[index] if index < len(state) else attribute.default
        object.__setattr__(instance, attribute.name, value)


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
class UranianHouseReflection:
    """A directed Lefeldt house pair with both houses' original wheel placements."""

    frame: str
    active_house: int
    receiving_house: int
    active_placements: tuple[UranianHousePlacement, ...]
    receiving_placements: tuple[UranianHousePlacement, ...]
    meridian_method: _MeridianMethod
    source: str = _LEFELDT_REFLECTIONS


@dataclass(frozen=True, slots=True)
class UranianHousePicture:
    """A complete equation with the house placements that admit its operands."""

    house: int
    axis: UranianDiscoveredAxis
    placements: tuple[UranianHousePlacement, ...]
    meridian_method: _MeridianMethod
    source: str = _LEFELDT


@dataclass(frozen=True, slots=True)
class UranianHouseAxisMatch:
    """An ordered half-sum, its house evidence, and its matched seed longitude."""

    term: UranianAxisTerm
    relative_placement: UranianHousePlacement
    placements: tuple[UranianHousePlacement, ...]
    seed_longitude_deg: float | None = field(default=None, kw_only=True)

    def __setstate__(self, state: Sequence[object]) -> None:
        _restore_house_state(self, state)


@dataclass(frozen=True, slots=True)
class UranianHouseAxis:
    """One house-seeded axis and the chart-wide half-sums it admits."""

    house: int
    seed: UranianAxisTerm
    seed_placements: tuple[UranianHousePlacement, ...]
    matches: tuple[UranianHouseAxisMatch, ...]
    dial_deg: float
    orb_deg: float
    meridian_method: _MeridianMethod
    sources: tuple[str, str] = (f"{_LEFELDT}#page=4", _WITTE_PLANET_HOUSES)


def _placements_by_factor(
    placements: Iterable[UranianHousePlacement],
) -> dict[str, list[UranianHousePlacement]]:
    indexed: dict[str, list[UranianHousePlacement]] = {}
    for placement in placements:
        indexed.setdefault(_house_factor_key(placement.factor), []).append(placement)
    return indexed


def _pair_placements(
    pair: tuple[str, str], indexed: Mapping[str, Sequence[UranianHousePlacement]],
) -> tuple[UranianHousePlacement, ...]:
    """Keep all wheel placements for each operand, once for a self-pair."""
    return tuple(placement for key in dict.fromkeys(pair) for placement in indexed[key])


def _house_frame(
    name: str,
    anchor: Fraction,
    anchor_house: int,
    positions: Mapping[str, tuple[str, Fraction]],
    *,
    cusps: Sequence[Fraction] | None = None,
) -> UranianHouseFrame:
    """Classify exact boundaries and then project the frame for display."""
    if cusps is None:
        cusps = [(anchor + 30 * (i - anchor_house)) % _CIRCLE for i in range(1, 13)]
    boundaries, numbers = zip(*sorted((cusp, i) for i, cusp in enumerate(cusps, 1)))
    rotation = 90 - cusps[9]
    placements = tuple(
        UranianHousePlacement(
            name, factor, _display_longitude(longitude, _CIRCLE),
            numbers[bisect_right(boundaries, longitude) - 1],
            _display_longitude(longitude + rotation, _CIRCLE),
        )
        for factor, longitude in positions.values()
    )
    return UranianHouseFrame(
        name, _display_longitude(anchor, _CIRCLE), anchor_house,
        tuple(_display_longitude(cusp, _CIRCLE) for cusp in cusps),
        tuple(_display_longitude(cusp + rotation, _CIRCLE) for cusp in cusps), placements,
    )


def _meridian_cusps(anchor: Fraction, obliquity: float) -> tuple[Fraction, ...]:
    """Project Witte's equatorial divisions and retain the exact meridian axis."""
    armc, _ = ecliptic_to_equatorial(_display_longitude(anchor, _CIRCLE), 0, obliquity)
    cusps = [Fraction(cusp) for cusp in _meridian(armc, obliquity)]
    cusps[9] = anchor
    cusps[3] = (anchor + 180) % _CIRCLE
    return tuple(cusps)


@dataclass(frozen=True, slots=True)
class UranianHouseProfile:
    """Lefeldt's six wheels and the policy used for the Meridian column."""

    frames: tuple[UranianHouseFrame, ...]
    meridian_method: _MeridianMethod
    sources: tuple[str, str] = (_LEFELDT, _WITTE_MERIDIAN)
    # Factor key, numerator and denominator for coordinates rounded for display.
    _longitude_ratios: tuple[tuple[str, int, int], ...] = field(default=(), repr=False, kw_only=True)
    _node_key: str | None = field(default=None, repr=False, kw_only=True)

    def __setstate__(self, state: Sequence[object]) -> None:
        _restore_house_state(self, state)

    def placements_in_house(self, house: int) -> tuple[UranianHousePlacement, ...]:
        """Collect the factors in one numbered house across all six wheels."""
        if type(house) is not int or not 1 <= house <= 12:
            raise ValueError("house must be an integer from 1 through 12")
        return tuple(p for frame in self.frames for p in frame.placements if p.house == house)

    def house_reflections(self, frame: str | None = None) -> tuple[UranianHouseReflection, ...]:
        """Return Lefeldt's active-to-receiving house pairs in profile order.

        Specify a wheel name to select a single wheel. Each row retains its
        existing occupants, including empty houses and houses paired with
        themselves. The numbered pairings apply to both Meridian methods.
        """
        if frame is not None:
            if not isinstance(frame, str):
                raise ValueError("frame must name one of the six Hamburg house wheels")
            frame = frame.strip().casefold()
            if frame not in _HOUSE_REFLECTIONS:
                raise ValueError("frame must name one of the six Hamburg house wheels")

        reflections = []
        for wheel in self.frames:
            if frame is not None and wheel.name != frame:
                continue
            pairs = _HOUSE_REFLECTIONS.get(wheel.name)
            if pairs is None:
                continue
            occupants: dict[int, list[UranianHousePlacement]] = {}
            for placement in wheel.placements:
                occupants.setdefault(placement.house, []).append(placement)
            by_house = {house: tuple(placements) for house, placements in occupants.items()}
            reflections.extend(
                UranianHouseReflection(
                    wheel.name, active, receiving, by_house.get(active, ()),
                    by_house.get(receiving, ()), self.meridian_method,
                )
                for active, receiving in pairs
            )
        if frame is not None and not reflections:
            raise ValueError(f"This Uranian house profile has no {frame!r} wheel")
        return tuple(reflections)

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
        placements_by_factor = _placements_by_factor(self.placements_in_house(house))
        factors = {
            key: UranianFactor(placements[0].factor, placements[0].longitude_deg)
            for key, placements in placements_by_factor.items()
        }

        selected = None if pairs is None else (
            (factors[a], factors[b]) for a, b in _named_pairs(pairs, factors, f"in house {house}")
        )
        exact_longitudes = {
            factors[key]: longitude for key, longitude in self._exact_longitudes().items()
            if key in factors
        }
        axes = _discover_axes(
            factors.values(), pairs=selected, dial_deg=dial_deg, orb_deg=orb_deg, min_terms=min_terms,
            exact_longitudes=exact_longitudes,
        )
        pictures = []
        for axis in axes:
            occupants = sorted({_house_factor_key(factor.name) for term in axis.terms for factor in term.factors})
            placements = tuple(p for key in occupants for p in placements_by_factor[key])
            pictures.append(UranianHousePicture(house, axis, placements, self.meridian_method))
        return tuple(pictures)

    def _exact_longitudes(self) -> dict[str, Fraction]:
        return {
            key: Fraction(numerator, denominator)
            for key, numerator, denominator in getattr(self, "_longitude_ratios", ())
        }

    def _positions(
        self, chart: Mapping[str, Sequence[UranianHousePlacement]],
    ) -> dict[str, tuple[str, Fraction]]:
        exact = self._exact_longitudes()
        return {
            key: (placements[0].factor, exact.get(key, Fraction(placements[0].longitude_deg) % _CIRCLE))
            for key, placements in chart.items()
        }

    def _node_anchor_candidates(self) -> tuple[str, ...]:
        """Read the configured node or recover its identity from the saved cusp."""
        if self._node_key is not None:
            return (self._node_key,)
        node_wheel = next((frame for frame in self.frames if frame.name == "node"), None)
        if node_wheel is None:
            return ()
        return tuple(
            key for placement in node_wheel.placements
            if placement.house == node_wheel.anchor_house
            and placement.longitude_deg == node_wheel.anchor_longitude_deg
            and (key := _house_factor_key(placement.factor)) not in _FIXED_HOUSE_WHEELS
        )

    def _centered_frame(
        self, key: str, positions: Mapping[str, tuple[str, Fraction]], node_candidates: tuple[str, ...],
    ) -> UranianHouseFrame:
        factor, anchor = positions[key]
        existing = _FIXED_HOUSE_WHEELS.get(key)
        if key in node_candidates:
            if len(node_candidates) != 1:
                raise ValueError(_AMBIGUOUS_NODE)
            existing = "node"
        for frame in self.frames:
            if frame.name == existing:
                return frame
        return _house_frame(f"planet:{factor}", anchor, 4, positions)

    def planet_house_frame(self, planet: str) -> UranianHouseFrame:
        """Place a factor on cusp four of a 30° planet-centered house wheel.

        The six established chart anchors reuse their corresponding wheels,
        including the selected node and the profile's Meridian method.
        """
        if not isinstance(planet, str) or not planet.strip():
            raise ValueError("planet must be a nonempty factor name")
        chart = _placements_by_factor(p for frame in self.frames for p in frame.placements)
        key = _house_factor_key(planet)
        if key not in chart:
            raise ValueError(f"Unknown Uranian house anchor {planet!r}")
        return self._centered_frame(key, self._positions(chart), self._node_anchor_candidates())

    def search_cross_house_axes(
        self,
        house: int,
        *,
        seed_pairs: Iterable[Sequence[str]] | None = None,
        pairs: Iterable[Sequence[str]] | None = None,
        dial_deg: float = 22.5,
        orb_deg: float = 1.0,
    ) -> tuple[UranianHouseAxis, ...]:
        """Search the whole chart around the half-sums of a numbered house.

        Both seed factors must occupy the requested house. Compare each
        chart-wide term with the fixed seed axis using the inclusive orb.
        A full-wheel pair of distinct seed factors supplies both axis ends.
        The first factor of a match defines the wheel in which the second
        factor is placed. Automatic pairs follow WSL factor order. Supply
        ordered name pairs to select seeds or restrict the chart-wide terms.
        """
        occupants = _placements_by_factor(self.placements_in_house(house))
        dial = _degrees(dial_deg, "Uranian dial")
        if dial not in _VALID_DIALS:
            raise ValueError("Uranian dial must be 360°, 90°, 45°, or 22.5°")
        orb = _degrees(orb_deg, "Uranian orb")
        if orb < 0:
            raise ValueError("Uranian orb must be nonnegative")

        chart = _placements_by_factor(p for frame in self.frames for p in frame.placements)
        selected_seeds = None if seed_pairs is None else dict.fromkeys(
            _named_pairs(seed_pairs, occupants, f"in house {house}")
        )
        selected_pairs = None if pairs is None else dict.fromkeys(_named_pairs(pairs, chart, "in the chart"))
        if not (occupants if selected_seeds is None else selected_seeds):
            return ()
        node_candidates = self._node_anchor_candidates()
        if len(node_candidates) > 1 and (
            selected_pairs is None or (selected_seeds is None and any(key in occupants for key in node_candidates))
        ):
            raise ValueError(_AMBIGUOUS_NODE)

        positions = self._positions(chart)
        factors = {
            key: UranianFactor(name, _display_longitude(longitude, _CIRCLE))
            for key, (name, longitude) in positions.items()
        }
        node_order = node_candidates if len(node_candidates) == 1 else ()
        order = (
            "mc", "aries point", "sun", "asc", "moon", *node_order,
            "mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "pluto",
            "cupido", "hades", "zeus", "kronos", "apollon", "admetos", "vulkanus", "poseidon",
        )
        ranks = {key: index for index, key in enumerate(order)}
        ranks["vulcanus"] = ranks["vulkanus"]
        ordered = sorted(chart, key=lambda key: (ranks.get(key, len(ranks)), key))
        seeds = (
            combinations_with_replacement((key for key in ordered if key in occupants), 2)
            if selected_seeds is None else selected_seeds
        )
        candidates = combinations_with_replacement(ordered, 2) if selected_pairs is None else selected_pairs

        def half_sum(first: str, second: str) -> Fraction:
            return _midpoint(positions[first][1], positions[second][1])

        terms = [(first, second, half_sum(first, second)) for first, second in candidates]
        centered: dict[str, dict[str, UranianHousePlacement]] = {}
        axes = []
        for first, second in seeds:
            focus = half_sum(first, second)
            seed = UranianAxisTerm((factors[first], factors[second]), _evidence(focus, focus, focus, dial))
            matches = []
            for left, right, longitude in terms:
                matched = _midpoint_axis_match(longitude, focus, dial) if left != right else longitude
                seed_end = _midpoint_axis_match(focus, matched, dial) if first != second else focus
                if abs(_signed_offset(matched - seed_end, dial)) > orb:
                    continue
                if left not in centered:
                    frame = self._centered_frame(left, positions, node_candidates)
                    centered[left] = {_house_factor_key(p.factor): p for p in frame.placements}
                term = UranianAxisTerm((factors[left], factors[right]), _evidence(longitude, matched, seed_end, dial))
                matches.append(UranianHouseAxisMatch(
                    term, centered[left][right], _pair_placements((left, right), chart),
                    seed_longitude_deg=_display_longitude(seed_end, _CIRCLE),
                ))
            axes.append(UranianHouseAxis(
                house, seed, _pair_placements((first, second), occupants), tuple(matches),
                float(dial), float(orb), self.meridian_method,
            ))
        return tuple(axes)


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
        cusps = None
        if frame == "meridian" and meridian_method == "equatorial":
            cusps = _meridian_cusps(anchor, obliquity)
        frames.append(_house_frame(frame, anchor, cusp_number, positions, cusps=cusps))
    longitude_ratios = tuple(
        (key, longitude.numerator, longitude.denominator)
        for key, (_, longitude) in positions.items()
        if longitude != _display_longitude(longitude, _CIRCLE)
    )
    return UranianHouseProfile(
        tuple(frames), meridian_method, _longitude_ratios=longitude_ratios, _node_key=node_key,
    )

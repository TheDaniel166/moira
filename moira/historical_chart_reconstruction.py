"""Reconstruct historical Ascendants from source times and local geometry.

The seasonal-hour calculation follows Ptolemy, Almagest II.9. L419 and L431
apply Valens, Anthologies VIII.1 and VIII.5, using their respective source
readings and fourth-climate table entries. The Cairo case replays the Arabic
Table of Life example and compares its recorded Ascendant with a spherical
calculation at the same oblique ascension.
"""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Sequence
from dataclasses import dataclass, replace
from fractions import Fraction
from math import asin, degrees, radians, tan
from numbers import Real
from typing import Literal

from .constants import SIGNS, HouseSystem
from .coordinates import ecliptic_to_equatorial
from .houses import houses_from_armc

__all__ = [
    "RisingTimeRow",
    "HistoricalAscendant",
    "HistoricalRisingTimeTable",
    "HistoricalSphericalGeometry",
    "HistoricalSeasonalHours",
    "HistoricalEquatorialArc",
    "HistoricalAscendantReconstruction",
    "ValensL419Reconstruction",
    "ValensL431Reconstruction",
    "CairoTableOfLifeReconstruction",
    "reconstruct_historical_ascendant",
    "reconstruct_ascendant_from_seasonal_hour",
    "valens_first_table_coefficient",
    "replay_valens_l419",
    "replay_valens_l431",
    "replay_cairo_table_of_life",
]

_CIRCLE_ARCMINUTES = 360 * 60
_Phase = Literal["day", "night"]


def _require_angle(value: Real, label: str) -> None:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{label} requires a real angle in degrees")


def _validate_observation_source(source: str, phase: _Phase) -> None:
    if not isinstance(source, str) or not source.strip():
        raise ValueError("a time observation requires a source locator")
    if phase not in ("day", "night"):
        raise ValueError("phase must be 'day' (from sunrise) or 'night' (from sunset)")


def _elapsed_seasonal_hours(value: int | Fraction) -> Fraction:
    if type(value) is not int and not isinstance(value, Fraction):
        raise TypeError("elapsed seasonal hours require an integer or Fraction")
    if not 0 <= value <= 12:
        raise ValueError("elapsed seasonal hours must be within one day or night interval")
    return Fraction(value)


def _exact_arcminutes(value: int | Fraction, label: str, *, allow_full_circle: bool = False) -> Fraction:
    if type(value) is not int and not isinstance(value, Fraction):
        raise TypeError(f"{label} requires integer or Fraction arcminutes")
    if not 0 <= value <= _CIRCLE_ARCMINUTES or (value == _CIRCLE_ARCMINUTES and not allow_full_circle):
        raise ValueError(f"{label} must lie within one circle")
    return Fraction(value)


def _zodiac_degree(sign: str, degree: int) -> int:
    if sign not in SIGNS:
        raise ValueError(f"unknown zodiac sign {sign!r}")
    if type(degree) is not int or not 1 <= degree <= 30:
        raise ValueError("historical table degrees must be integers from 1 to 30")
    return SIGNS.index(sign) * 30 + degree


@dataclass(frozen=True, slots=True)
class RisingTimeRow:
    """One labelled degree in a historical rising-time table and its witness."""

    sign: str
    degree: int
    oblique_ascension_arcminutes: int
    seasonal_hour_arcminutes: int
    source: str

    def __post_init__(self) -> None:
        _zodiac_degree(self.sign, self.degree)
        ascension = self.oblique_ascension_arcminutes
        if type(ascension) is not int or not 0 <= ascension <= _CIRCLE_ARCMINUTES:
            raise ValueError("oblique ascension must be in integer arcminutes within one circle")
        hour = self.seasonal_hour_arcminutes
        if type(hour) is not int or not 0 < hour < _CIRCLE_ARCMINUTES // 12:
            raise ValueError("seasonal hour must be a positive integer arcminute value below 30 degrees")
        if not isinstance(self.source, str) or not self.source.strip():
            raise ValueError("a rising-time row requires a source locator")


@dataclass(frozen=True, slots=True)
class HistoricalRisingTimeTable:
    """A named witness and the transcribed rows available for inverse lookup."""

    name: str
    source: str
    rows: tuple[RisingTimeRow, ...]

    def __post_init__(self) -> None:
        if not all(isinstance(text, str) and text.strip() for text in (self.name, self.source)):
            raise ValueError("a rising-time table requires a name and source locator")
        rows = tuple(self.rows)
        if not rows:
            raise ValueError("a rising-time table requires at least one inverse row")
        if not all(isinstance(row, RisingTimeRow) for row in rows):
            raise TypeError("a rising-time table requires RisingTimeRow entries")
        object.__setattr__(self, "rows", rows)


@dataclass(frozen=True, slots=True)
class HistoricalSphericalGeometry:
    """The source, north-positive latitude, and obliquity for a spherical replay."""

    source: str
    latitude_deg: float
    obliquity_deg: float

    def __post_init__(self) -> None:
        if not isinstance(self.source, str) or not self.source.strip():
            raise ValueError("spherical geometry requires a source locator")
        _require_angle(self.latitude_deg, "latitude")
        _require_angle(self.obliquity_deg, "obliquity")
        if not -90 < self.latitude_deg < 90:
            raise ValueError("spherical geometry requires a latitude strictly between -90 and 90 degrees")
        if not 0 < self.obliquity_deg < 90:
            raise ValueError("spherical geometry requires obliquity strictly between 0 and 90 degrees")


@dataclass(frozen=True, slots=True)
class HistoricalSeasonalHours:
    """Elapsed hours since sunrise (day) or sunset (night), with their source.

    Supply a row for the Sun by day or its opposite by night for a table
    replay. For a spherical replay supply the Sun's longitude in degrees.
    An observation may preserve both inputs for use with different models.
    """

    source: str
    phase: _Phase
    elapsed_hours: int | Fraction
    anchor_row: RisingTimeRow | None = None
    solar_longitude_deg: float | Fraction | None = None

    def __post_init__(self) -> None:
        _validate_observation_source(self.source, self.phase)
        _elapsed_seasonal_hours(self.elapsed_hours)
        if self.anchor_row is not None and not isinstance(self.anchor_row, RisingTimeRow):
            raise TypeError("a seasonal-hour anchor must be a RisingTimeRow")
        if self.solar_longitude_deg is not None:
            _require_angle(self.solar_longitude_deg, "solar longitude")
            if not 0 <= self.solar_longitude_deg < 360:
                raise ValueError("solar longitude must be in [0, 360) degrees")


@dataclass(frozen=True, slots=True)
class HistoricalEquatorialArc:
    """Exact equatorial arcminutes elapsed from a recorded sunrise or sunset."""

    source: str
    phase: _Phase
    anchor_oblique_ascension_arcminutes: int | Fraction
    elapsed_arcminutes: int | Fraction

    def __post_init__(self) -> None:
        _validate_observation_source(self.source, self.phase)
        _exact_arcminutes(self.anchor_oblique_ascension_arcminutes, "anchor oblique ascension", allow_full_circle=True)
        _exact_arcminutes(self.elapsed_arcminutes, "elapsed equatorial arc")


@dataclass(frozen=True, slots=True)
class HistoricalAscendantReconstruction:
    """Source observation, chosen model, calculated time arcs, and Ascendant.

    The recorded longitude is in zodiacal arcminutes from Aries 0°. Table
    inversions give an exact longitude, an adjacent row bracket, or a coverage
    gap. Spherical inversions give a longitude and ARMC in degrees. Time arcs
    remain exact fractions wherever the source supplies the anchor and rate.
    """

    observation: HistoricalSeasonalHours | HistoricalEquatorialArc
    model: HistoricalRisingTimeTable | HistoricalSphericalGeometry
    recorded_ascendant_longitude_arcminutes: Fraction | None
    anchor_oblique_ascension_arcminutes: Fraction | float
    seasonal_hour_arcminutes: int | float | None
    elapsed_arcminutes: Fraction | float
    oblique_ascension_arcminutes: Fraction | float
    status: Literal["exact_row", "bracketed", "outside_table_coverage", "spherical"]
    recomputed_ascendant_longitude_deg: int | float | None
    lower_row: RisingTimeRow | None = None
    upper_row: RisingTimeRow | None = None
    armc_deg: float | None = None


def _spherical_seasonal_anchor(
    observation: HistoricalSeasonalHours,
    model: HistoricalSphericalGeometry,
) -> tuple[float, float]:
    longitude = observation.solar_longitude_deg
    if longitude is None:
        raise ValueError("spherical seasonal hours require the Sun's longitude")
    anchor_longitude = (float(longitude) + (180 if observation.phase == "night" else 0)) % 360
    ra, dec = ecliptic_to_equatorial(anchor_longitude, 0.0, model.obliquity_deg)
    term = tan(radians(model.latitude_deg)) * tan(radians(dec))
    if abs(term) >= 1:
        raise ValueError("spherical seasonal hours require sunrise and sunset at the supplied latitude")
    ascensional_difference = degrees(asin(term))
    return ((ra - ascensional_difference) % 360) * 60, (180 + 2 * ascensional_difference) * 5


def reconstruct_historical_ascendant(
    observation: HistoricalSeasonalHours | HistoricalEquatorialArc,
    model: HistoricalRisingTimeTable | HistoricalSphericalGeometry,
    *,
    recorded_ascendant_longitude_arcminutes: int | Fraction | None = None,
) -> HistoricalAscendantReconstruction:
    """Advance a source's sunrise or sunset anchor and recover the rising degree.

    Seasonal hours use the supplied day or night hour length from a table row,
    or the spherical rise and set arc of the Sun or its opposite (Almagest II.9).
    An equatorial observation supplies the anchor and elapsed arc directly.
    Table inversion uses only adjacent source rows and does not interpolate.
    The recorded Ascendant is carried as evidence and does not affect either
    inversion. Invalid types raise TypeError. Invalid values and undefined
    geometry raise ValueError.
    """
    recorded = recorded_ascendant_longitude_arcminutes
    if recorded is not None:
        recorded = _exact_arcminutes(recorded, "recorded Ascendant longitude")

    hour: int | float | None = None
    anchor: Fraction | float
    elapsed: Fraction | float
    if isinstance(observation, HistoricalEquatorialArc):
        anchor = Fraction(observation.anchor_oblique_ascension_arcminutes)
        elapsed = Fraction(observation.elapsed_arcminutes)
    elif isinstance(observation, HistoricalSeasonalHours):
        if isinstance(model, HistoricalRisingTimeTable):
            if observation.anchor_row is None:
                raise ValueError("table seasonal hours require an explicit anchor row")
            anchor = Fraction(observation.anchor_row.oblique_ascension_arcminutes)
            hour = observation.anchor_row.seasonal_hour_arcminutes
        elif isinstance(model, HistoricalSphericalGeometry):
            anchor, hour = _spherical_seasonal_anchor(observation, model)
        else:
            raise TypeError("expected a rising-time table or spherical geometry")
        elapsed = Fraction(observation.elapsed_hours) * hour
    else:
        raise TypeError("expected seasonal hours or an equatorial arc")
    ascension = (anchor + elapsed) % _CIRCLE_ARCMINUTES

    if isinstance(model, HistoricalRisingTimeTable):
        lower, upper = _rising_time_bounds(ascension, model.rows)
        if lower is None:
            status = "outside_table_coverage"
            longitude = None
        elif lower == upper:
            status = "exact_row"
            longitude = _zodiac_degree(lower.sign, lower.degree) % 360
        else:
            status = "bracketed"
            longitude = None
        return HistoricalAscendantReconstruction(
            observation, model, recorded, anchor, hour, elapsed, ascension, status, longitude,
            lower_row=lower, upper_row=upper,
        )
    if not isinstance(model, HistoricalSphericalGeometry):
        raise TypeError("expected a rising-time table or spherical geometry")
    armc = float(ascension / 60 - 90) % 360
    # The horizon and ecliptic coincide when the zenith is an ecliptic pole.
    pole_armc = 270 if model.latitude_deg > 0 else 90
    if abs(abs(model.latitude_deg) + model.obliquity_deg - 90) < 1e-12 and abs(armc - pole_armc) < 1e-12:
        raise ValueError("spherical inversion requires a unique rising ecliptic intersection")
    axes = houses_from_armc(armc, model.obliquity_deg, model.latitude_deg, system=HouseSystem.WHOLE_SIGN)
    return HistoricalAscendantReconstruction(
        observation, model, recorded, anchor, hour, elapsed, ascension, "spherical", axes.asc, armc_deg=armc,
    )


@dataclass(frozen=True, slots=True)
class HistoricalAscendant:
    """Exact time arc and matching or bracketing rows of the source table.

    For an exact lookup both bounds are the same row. A missing bound pair
    indicates that no adjacent source rows bracket the computed value.
    """

    anchor: RisingTimeRow
    elapsed_seasonal_hours: Fraction
    elapsed_arcminutes: Fraction
    oblique_ascension_arcminutes: Fraction
    lower_row: RisingTimeRow | None
    upper_row: RisingTimeRow | None


def reconstruct_ascendant_from_seasonal_hour(
    anchor: RisingTimeRow,
    elapsed_seasonal_hours: int | Fraction,
    rows: Sequence[RisingTimeRow],
) -> HistoricalAscendant:
    """Advance from the Sun at sunrise or its opposite at sunset.

    The caller supplies that degree's source row as the anchor. The rows for
    the inverse lookup use the same climate and equinoctial origin. Supply a
    fractional elapsed hour as an exact Fraction. No interpolation is applied
    between discrete rows.
    """
    if not isinstance(anchor, RisingTimeRow):
        raise TypeError("a seasonal-hour anchor must be a RisingTimeRow")
    hours = _elapsed_seasonal_hours(elapsed_seasonal_hours)
    elapsed_arc = hours * anchor.seasonal_hour_arcminutes
    ascension = (anchor.oblique_ascension_arcminutes + elapsed_arc) % _CIRCLE_ARCMINUTES
    lower, upper = _rising_time_bounds(ascension, rows)
    return HistoricalAscendant(anchor, hours, elapsed_arc, ascension, lower, upper)


def _rising_time_bounds(
    ascension: Fraction | float,
    rows: Sequence[RisingTimeRow],
) -> tuple[RisingTimeRow | None, RisingTimeRow | None]:
    if not all(isinstance(row, RisingTimeRow) for row in rows):
        raise TypeError("inverse lookup requires RisingTimeRow entries")
    by_ascension = {row.oblique_ascension_arcminutes % _CIRCLE_ARCMINUTES: row for row in rows}
    zodiac_degrees = {_zodiac_degree(row.sign, row.degree) for row in rows}
    if len(by_ascension) != len(rows) or len(zodiac_degrees) != len(rows):
        raise ValueError("inverse lookup requires unique ascensions and zodiac degrees")

    lower = upper = by_ascension.get(ascension)
    if lower is None and len(by_ascension) >= 2:
        ascensions = sorted(by_ascension)
        position = bisect_left(ascensions, ascension)
        before = by_ascension[ascensions[position - 1]]
        after = by_ascension[ascensions[position % len(ascensions)]]
        if (_zodiac_degree(after.sign, after.degree) - _zodiac_degree(before.sign, before.degree)) % 360 == 1:
            lower, upper = before, after

    return lower, upper


def _replay_table_hours(
    anchor: RisingTimeRow,
    hours: Fraction,
    table: HistoricalRisingTimeTable,
    *,
    source: str,
    phase: _Phase,
    recorded_row: RisingTimeRow,
) -> HistoricalAscendant:
    recorded = 60 * (_zodiac_degree(recorded_row.sign, recorded_row.degree) % 360)
    result = reconstruct_historical_ascendant(
        HistoricalSeasonalHours(source, phase, hours, anchor_row=anchor),
        table,
        recorded_ascendant_longitude_arcminutes=recorded,
    )
    return HistoricalAscendant(
        anchor, hours, Fraction(result.elapsed_arcminutes), Fraction(result.oblique_ascension_arcminutes),
        result.lower_row, result.upper_row,
    )


def valens_first_table_coefficient(sign: str, degree: int) -> int:
    """Return the coefficient for a labelled degree in Anthologies VIII.1."""
    zodiac_degree = _zodiac_degree(sign, degree)
    signs_from_libra = ((zodiac_degree - 1) // 30 - SIGNS.index("Libra")) % 12
    n = 2 * degree + 12 * ((degree - 1) // 6) + 12 * signs_from_libra
    return (n - 1) % 30 + 1


def _first_table_values(sign: str, degree: int, diurnal_arcminutes: int) -> tuple[int, Fraction]:
    """Return the coefficient and symbolic years for a supplied diurnal arc."""
    coefficient = valens_first_table_coefficient(sign, degree)
    return coefficient, Fraction(coefficient * diurnal_arcminutes, 60 * 60)


_VATICAN_FOURTH_CLIMATE = "BAV, Vat. gr. 1291, f. 30v, fourth climate (Rhodes)"
_FOURTH_CLIMATE_NAME = "Ptolemy's Handy Tables, fourth climate"
_GREEK_L419 = "Valens, Additamenta, ed. Kroll, pp. 365–366 (L419)"
_L419_TABLE_ROWS = (
    RisingTimeRow("Cancer", 7, 79 * 60 + 7, 18 * 60 + 5, _VATICAN_FOURTH_CLIMATE),
    RisingTimeRow("Cancer", 11, 83 * 60 + 41, 18 * 60 + 4, _VATICAN_FOURTH_CLIMATE),
    RisingTimeRow("Cancer", 12, 84 * 60 + 51, 18 * 60 + 2, _VATICAN_FOURTH_CLIMATE),
    RisingTimeRow("Cancer", 14, 87 * 60 + 12, 18 * 60, _VATICAN_FOURTH_CLIMATE),
    RisingTimeRow("Cancer", 15, 88 * 60 + 23, 17 * 60 + 59, _VATICAN_FOURTH_CLIMATE),
)


@dataclass(frozen=True, slots=True)
class ValensL419Reconstruction:
    """L419's two angle calculations and its attested First Table step."""

    source: str
    printed_anchor_replay: HistoricalAscendant
    handy_tables_replay: HistoricalAscendant
    reported_oblique_ascension_arcminutes: int
    reported_ascendant_row: RisingTimeRow
    coefficient: int
    local_diurnal_arcminutes: int
    historical_table_years: Fraction


def replay_valens_l419() -> ValensL419Reconstruction:
    """Replay L419 from its attested half seasonal hour after sunrise.

    The reported Cancer 14 row governs the historical First Table step.
    Both inverse lookups retain the bracket supported by the fourth-climate
    rows. The exact products preserve the arithmetic before source rounding.
    """
    anchor, _, _, reported_row, _ = _L419_TABLE_ROWS
    printed_anchor = replace(anchor, oblique_ascension_arcminutes=75 * 60 + 7, source=_GREEK_L419)
    hours = Fraction(1, 2)
    table = HistoricalRisingTimeTable(_FOURTH_CLIMATE_NAME, _VATICAN_FOURTH_CLIMATE, _L419_TABLE_ROWS)
    local_arc = 12 * reported_row.seasonal_hour_arcminutes
    coefficient, years = _first_table_values(reported_row.sign, reported_row.degree, local_arc)
    return ValensL419Reconstruction(
        source=_GREEK_L419,
        printed_anchor_replay=_replay_table_hours(
            printed_anchor, hours, table, source=_GREEK_L419, phase="day", recorded_row=reported_row,
        ),
        handy_tables_replay=_replay_table_hours(
            anchor, hours, table, source=_GREEK_L419, phase="day", recorded_row=reported_row,
        ),
        reported_oblique_ascension_arcminutes=88 * 60,
        reported_ascendant_row=reported_row,
        coefficient=coefficient,
        local_diurnal_arcminutes=local_arc,
        historical_table_years=years,
    )


_GREEK_L431 = "Valens, Additamenta, ed. Kroll, p. 365, lines 3–28 (L431)"
_L431_OPPOSITE_SUN = RisingTimeRow("Cancer", 19, 93 * 60 + 7, 17 * 60 + 55, _VATICAN_FOURTH_CLIMATE)
_L431_TABLE_ROWS = (
    RisingTimeRow("Leo", 22, 133 * 60 + 41, 16 * 60 + 48, _VATICAN_FOURTH_CLIMATE),
    RisingTimeRow("Leo", 23, 134 * 60 + 55, 16 * 60 + 45, _VATICAN_FOURTH_CLIMATE),
    RisingTimeRow("Leo", 24, 136 * 60 + 9, 16 * 60 + 42, _VATICAN_FOURTH_CLIMATE),
)


@dataclass(frozen=True, slots=True)
class ValensL431Reconstruction:
    """L431's night-time replays, attested intermediate values and First Table step.

    The printed-hour replay carries the preliminary 17°53′ forward through
    the adjusted elapsed time. The Handy Tables replay uses the 17°55′ already
    printed later in the example. The reported arc and Kroll's proposed
    emendation are preserved independently of the exact recomputations.
    """

    source: str
    printed_hour_replay: HistoricalAscendant
    handy_tables_replay: HistoricalAscendant
    reported_initial_seasonal_hours: int
    reported_night_arcminutes: int
    reported_elapsed_arcminutes: int
    kroll_apparatus_elapsed_arcminutes: int
    reported_oblique_ascension_arcminutes: int
    reported_ascendant_row: RisingTimeRow
    coefficient: int
    local_diurnal_arcminutes: int
    historical_table_years: Fraction


def replay_valens_l431() -> ValensL431Reconstruction:
    """Replay L431 from its reported adjustment to 2⅓ hours after sunset.

    Use Cancer 19, opposite the recorded Sun, as the fourth-climate anchor.
    Keep both hour lengths and the bracket for each exact result. The reported
    Leo 23 row governs the historical First Table step.
    """
    anchor = _L431_OPPOSITE_SUN
    printed_anchor = replace(anchor, seasonal_hour_arcminutes=17 * 60 + 53, source=_GREEK_L431)
    hours = Fraction(7, 3)
    reported_row = _L431_TABLE_ROWS[1]
    table = HistoricalRisingTimeTable(_FOURTH_CLIMATE_NAME, _VATICAN_FOURTH_CLIMATE, _L431_TABLE_ROWS)
    local_arc = 12 * reported_row.seasonal_hour_arcminutes
    coefficient, years = _first_table_values(reported_row.sign, reported_row.degree, local_arc)
    return ValensL431Reconstruction(
        source=_GREEK_L431,
        printed_hour_replay=_replay_table_hours(
            printed_anchor, hours, table, source=_GREEK_L431, phase="night", recorded_row=reported_row,
        ),
        handy_tables_replay=_replay_table_hours(
            anchor, hours, table, source=_GREEK_L431, phase="night", recorded_row=reported_row,
        ),
        reported_initial_seasonal_hours=3,
        reported_night_arcminutes=215 * 60,
        reported_elapsed_arcminutes=41 * 60 + 48,
        kroll_apparatus_elapsed_arcminutes=41 * 60 + 42,
        reported_oblique_ascension_arcminutes=134 * 60 + 55,
        reported_ascendant_row=reported_row,
        coefficient=coefficient,
        local_diurnal_arcminutes=local_arc,
        historical_table_years=years,
    )


@dataclass(frozen=True, slots=True)
class CairoTableOfLifeReconstruction:
    """Cairo MS G's recorded angles and Moira's spherical comparison.

    Manuscript angles are exact arcminutes. The comparison uses King's
    historical Cairo parameters and the reconstructed oblique ascension.
    The table calculation follows the manuscript's recorded degree and arc.
    """

    source: str
    reported_date: str
    geometry_source: str
    geographic_latitude_deg: float
    obliquity_arcminutes: int
    reported_sunrise_oblique_ascension_arcminutes: int
    reported_elapsed_arcminutes: int
    reported_birth_oblique_ascension_arcminutes: int
    recomputed_birth_oblique_ascension_arcminutes: int
    armc_deg: float
    reported_ascendant_longitude_arcminutes: int
    recomputed_ascendant_longitude_deg: float
    table_sign: str
    table_degree: int
    coefficient: int
    reported_diurnal_arcminutes: int
    historical_table_years: Fraction

    @property
    def ascendant_difference_arcminutes(self) -> float:
        """Return the spherical longitude minus the recorded longitude."""
        return self.recomputed_ascendant_longitude_deg * 60 - self.reported_ascendant_longitude_arcminutes


def replay_cairo_table_of_life() -> CairoTableOfLifeReconstruction:
    """Replay the marginal example in Cairo, Dār al-Kutub, mīqāt 1108, f. 20v.

    Elapsed time since sunrise is already expressed in equatorial degrees.
    Reconstruct the Ascendant from the sum of that arc and the recorded
    sunrise ascension, using the historical parameters stated by King.
    """
    sunrise_ascension = 57 * 60 + 50
    elapsed_arc = 63 * 60 + 13
    recorded = 129 * 60 + 20
    source = "Cairo, Dār al-Kutub, mīqāt 1108, f. 20v, marginal example (King 2004, fig. 3e)"
    obliquity = 23 * 60 + 35
    model = HistoricalSphericalGeometry(
        "King (2004), p. 699, Cairo parameters attributed to Ibn Yūnus", 30.0, obliquity / 60,
    )
    result = reconstruct_historical_ascendant(
        HistoricalEquatorialArc(source, "day", sunrise_ascension, elapsed_arc),
        model,
        recorded_ascendant_longitude_arcminutes=recorded,
    )
    assert result.armc_deg is not None and result.recomputed_ascendant_longitude_deg is not None

    table_sign, table_degree = "Leo", 9
    diurnal_arc = 201 * 60 + 44
    coefficient, years = _first_table_values(table_sign, table_degree, diurnal_arc)
    return CairoTableOfLifeReconstruction(
        source=source,
        reported_date="Wednesday, 29 Shawwāl 1006 AH",
        geometry_source=model.source,
        geographic_latitude_deg=model.latitude_deg,
        obliquity_arcminutes=obliquity,
        reported_sunrise_oblique_ascension_arcminutes=sunrise_ascension,
        reported_elapsed_arcminutes=elapsed_arc,
        reported_birth_oblique_ascension_arcminutes=121 * 60 + 3,
        recomputed_birth_oblique_ascension_arcminutes=int(result.oblique_ascension_arcminutes),
        armc_deg=result.armc_deg,
        reported_ascendant_longitude_arcminutes=recorded,
        recomputed_ascendant_longitude_deg=float(result.recomputed_ascendant_longitude_deg),
        table_sign=table_sign,
        table_degree=table_degree,
        coefficient=coefficient,
        reported_diurnal_arcminutes=diurnal_arc,
        historical_table_years=years,
    )

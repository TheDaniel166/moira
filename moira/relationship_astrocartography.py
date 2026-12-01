"""Geometry-only maps of independent natal, Davison, and composite charts."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from itertools import islice
from typing import Literal

from .aspect_angle_lines import _equatorial_ray_terms, _zodiacal_target_terms
from .astrocartography import ACGLine, _acg_lines, acg_from_chart
from .chart import ChartContext
from .julian import _require_representable_time_jd, utc_to_tt, utc_to_ut1
from .spk_reader import KernelReader
from .synastry import CompositeChart, DavisonChart

__all__ = [
    "RelationshipAstrocartographyLayer", "SynastryAstrocartographyResult",
    "DavisonAstrocartographyResult", "CompositeAstrocartographyFrame",
    "CompositeAstrocartographyResult", "synastry_astrocartography",
    "davison_astrocartography", "composite_astrocartography",
]

_MAX_LATITUDE_SAMPLES = 500_000


@dataclass(frozen=True, slots=True)
class RelationshipAstrocartographyLayer:
    """One independently named physical map with its UT1, TT, and observer chart."""

    layer_id: str
    chart: ChartContext
    lines: tuple[ACGLine, ...]


@dataclass(frozen=True, slots=True)
class SynastryAstrocartographyResult:
    """Two natal map layers in caller order with common sampling settings."""

    layers: tuple[RelationshipAstrocartographyLayer, RelationshipAstrocartographyLayer]
    lat_step: float
    refraction: bool


@dataclass(frozen=True, slots=True)
class DavisonAstrocartographyResult:
    """Physical map with the selected Davison construction and resolved chart."""

    source: DavisonChart
    layer: RelationshipAstrocartographyLayer
    lat_step: float
    refraction: bool


@dataclass(frozen=True, slots=True)
class CompositeAstrocartographyFrame:
    """Caller-supplied Greenwich orientation and tilt for a tropical symbolic map.

    ``greenwich_sidereal_deg`` is the right ascension on the Greenwich
    meridian of the chosen frame. All targets have zero ecliptic latitude.
    """

    greenwich_sidereal_deg: float
    obliquity_deg: float
    policy: Literal["explicit_tropical_zero_latitude"] = field(
        default="explicit_tropical_zero_latitude", init=False,
    )

    def __post_init__(self) -> None:
        greenwich = _finite(self.greenwich_sidereal_deg, "greenwich_sidereal_deg")
        obliquity = _finite(self.obliquity_deg, "obliquity_deg")
        if not 0.0 <= obliquity < 90.0:
            raise ValueError("obliquity_deg must lie in [0, 90)")
        object.__setattr__(self, "greenwich_sidereal_deg", math.remainder(greenwich, 360.0))
        object.__setattr__(self, "obliquity_deg", obliquity)


@dataclass(frozen=True, slots=True)
class CompositeAstrocartographyResult:
    """Fixed symbolic ray loci with their composite inputs and explicit frame."""

    source: CompositeChart
    frame: CompositeAstrocartographyFrame
    lines: tuple[ACGLine, ...]
    lat_step: float
    refraction: bool


def _finite(value: float, name: str) -> float:
    if not isinstance(value, bool) and isinstance(value, (int, float)):
        try:
            if math.isfinite(value):
                return float(value)
        except OverflowError:
            pass
    raise ValueError(f"{name} must be finite")


def _map_options(lat_step: float, refraction: bool, body_count: int) -> float:
    step = _finite(lat_step, "lat_step")
    if not 0.0 < step <= 178.0:
        raise ValueError("lat_step must lie in (0, 178]")
    if not isinstance(refraction, bool):
        raise ValueError("refraction must be bool")
    if 178.0 / step >= _MAX_LATITUDE_SAMPLES // body_count:
        raise ValueError(f"lat_step exceeds the {_MAX_LATITUDE_SAMPLES:,} latitude-sample budget")
    return step


def _bodies(positions: Mapping[str, object], selected: Sequence[str] | None) -> tuple[str, ...]:
    if isinstance(selected, (str, bytes)):
        raise ValueError("bodies must be a sequence of chart body names")
    try:
        names = tuple(positions) if selected is None else tuple(islice(selected, len(positions) + 1))
    except TypeError as exc:
        raise ValueError("bodies must be a sequence of chart body names") from exc
    if not names or any(not isinstance(name, str) or not name for name in names):
        raise ValueError("select at least one named chart body")
    if len(set(names)) != len(names):
        raise ValueError("body names must be distinct within each layer")
    if missing := tuple(name for name in names if name not in positions):
        raise ValueError(f"bodies absent from chart: {', '.join(missing)}")
    return names


def _validate_physical_chart(chart: ChartContext) -> None:
    _require_representable_time_jd("jd_ut1", _finite(chart.jd_ut, "jd_ut1"))
    _require_representable_time_jd("jd_tt", _finite(chart.jd_tt, "jd_tt"))
    if not -90.0 <= _finite(chart.latitude, "latitude") <= 90.0:
        raise ValueError("latitude must lie in [-90, 90]")
    if not -180.0 <= _finite(chart.longitude, "longitude") <= 180.0:
        raise ValueError("longitude must lie in [-180, 180]")


def _physical_layer(
    layer_id: str, chart: ChartContext, bodies: tuple[str, ...], lat_step: float,
    refraction: bool, reader: KernelReader | None,
) -> RelationshipAstrocartographyLayer:
    lines = acg_from_chart(chart, bodies=list(bodies), lat_step=lat_step, refraction=refraction, reader=reader)
    return RelationshipAstrocartographyLayer(layer_id, chart, tuple(lines))


def synastry_astrocartography(
    chart_a: ChartContext, chart_b: ChartContext, *, layer_ids: tuple[str, str] = ("A", "B"),
    bodies_a: Sequence[str] | None = None, bodies_b: Sequence[str] | None = None,
    lat_step: float = 2.0, refraction: bool = False, reader: KernelReader | None = None,
) -> SynastryAstrocartographyResult:
    """Compose two ordinary maps, each in its own UT1/TT and observer frame.

    Layer IDs identify the charts independently of any overlapping body names.
    Each selection defaults to the planets present in that chart.
    """
    if not isinstance(chart_a, ChartContext) or not isinstance(chart_b, ChartContext):
        raise TypeError("synastry_astrocartography requires two ChartContext inputs")
    if (not isinstance(layer_ids, tuple) or len(layer_ids) != 2
            or any(not isinstance(label, str) or not label.strip() for label in layer_ids)
            or layer_ids[0] == layer_ids[1]):
        raise ValueError("layer_ids must contain two distinct nonempty labels")
    for chart in (chart_a, chart_b):
        _validate_physical_chart(chart)
    selected_a = _bodies(chart_a.planets, bodies_a)
    selected_b = _bodies(chart_b.planets, bodies_b)
    step = _map_options(lat_step, refraction, len(selected_a) + len(selected_b))
    layers = (
        _physical_layer(layer_ids[0], chart_a, selected_a, step, refraction, reader),
        _physical_layer(layer_ids[1], chart_b, selected_b, step, refraction, reader),
    )
    return SynastryAstrocartographyResult(layers, step, refraction)


def davison_astrocartography(
    source: DavisonChart, *, bodies: Sequence[str] | None = None, lat_step: float = 2.0,
    refraction: bool = False, reader: KernelReader | None = None,
) -> DavisonAstrocartographyResult:
    """Map the actual chart selected by the caller's Davison construction.

    The Davison chart's legacy JD field holds its civil epoch. Resolve it to
    UT1 and TT at the chart boundary, using the same converters as its caster.
    """
    if not isinstance(source, DavisonChart):
        raise TypeError("davison_astrocartography requires a DavisonChart")
    jd_utc = _finite(source.chart.jd_ut, "Davison chart epoch")
    if jd_utc != source.info.jd_midpoint:
        raise ValueError("Davison chart epoch must match the resolved Davison epoch")
    selected = _bodies(source.chart.planets, bodies)
    step = _map_options(lat_step, refraction, len(selected))
    chart = ChartContext(
        jd_ut=utc_to_ut1(jd_utc), jd_tt=utc_to_tt(jd_utc),
        latitude=source.info.latitude_midpoint, longitude=source.info.longitude_midpoint,
        planets=source.chart.planets, nodes=source.chart.nodes, houses=source.houses,
    )
    _validate_physical_chart(chart)
    layer = _physical_layer("davison", chart, selected, step, refraction, reader)
    return DavisonAstrocartographyResult(source, layer, step, refraction)


def composite_astrocartography(
    source: CompositeChart, *, frame: CompositeAstrocartographyFrame,
    bodies: Sequence[str] | None = None, lat_step: float = 2.0, refraction: bool = False,
) -> CompositeAstrocartographyResult:
    """Map symbolic tropical midpoints with the explicitly supplied orientation.

    Targets default to the stored planetary longitudes. Stored nodes may be
    selected explicitly. Every target is a zero-ecliptic-latitude fixed ray.
    """
    if not isinstance(source, CompositeChart):
        raise TypeError("composite_astrocartography requires a CompositeChart")
    if not isinstance(frame, CompositeAstrocartographyFrame):
        raise TypeError("frame must be a CompositeAstrocartographyFrame")
    longitudes = source.longitudes(include_nodes=bodies is not None)
    selected = _bodies(longitudes, bodies)
    if ambiguous := tuple(body for body in selected if body in source.planets and body in source.nodes):
        raise ValueError(f"ambiguous composite body names: {', '.join(ambiguous)}")
    step = _map_options(lat_step, refraction, len(selected))
    rays, ra_offsets = {}, {}
    for body in selected:
        longitude = _finite(longitudes[body], f"{body} composite longitude")
        _, terms, _ = _zodiacal_target_terms(Fraction(longitude))
        (cardinal, offset), dec = _equatorial_ray_terms(terms, frame.obliquity_deg)
        rays[body] = cardinal, dec
        ra_offsets[body] = offset
    lines = tuple(_acg_lines(rays, frame.greenwich_sidereal_deg, step, refraction=refraction, ra_offsets=ra_offsets))
    return CompositeAstrocartographyResult(source, frame, lines, step, refraction)

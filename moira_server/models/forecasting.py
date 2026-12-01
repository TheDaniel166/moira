"""Transport contracts for bounded relationship and locational forecasting.

These vessels expose geometry and computation receipts only.  They do not
carry interpretation, location ranking, travel advice, or progressed/directed
relationship-chart policy.
"""

from __future__ import annotations

from datetime import datetime
import math
from typing import Annotated, Any, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from moira.constants import HouseSystem
from moira.aspect_registry import resolve_aspect, ASPECT_DEFINITIONS, _select_aspects

from .astrocartography import (
    AstrocartographyLineResponse,
    AstrocartographySubplanetaryPointResponse,
)
from .chart import HousePolicyRequest, HousesResponse, NodePositionResponse
from .positions import PlanetPositionResponse
from .relationship import (
    AspectMotionInputValue, OptionalAspectSetValue, _OptionalAspectSetsRequest,
    CompositeChartRequest,
    CompositeComputationTruthResponse,
    DavisonChartRequest,
    DavisonComputationTruthResponse,
)
from .transits import TransitEventResponse


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


# 6.9.9: each moving body is scanned once for all of its perfection
# longitudes (moira.transits._find_transits_to_targets), so the mover cap
# rises from 4 to the ten planets.  The canonical-search and scan-sample
# budgets in services/forecasting.py still bound the total work.
RELATIONSHIP_TRANSIT_MAX_MOVING_BODIES = 10


class _RelationshipTransitRequest(_OptionalAspectSetsRequest):
    moving_bodies: list[str] = Field(
        min_length=1, max_length=RELATIONSHIP_TRANSIT_MAX_MOVING_BODIES
    )
    jd_start: float
    jd_end: float
    tier: Literal[0, 1, 2] = 0
    aspect_names: list[AspectMotionInputValue] | None = Field(
        default=None, min_length=1, max_length=len(ASPECT_DEFINITIONS),
        description="Canonical longitude aspects or registered aliases; unique after resolution.",
    )
    include_nodes: bool = True
    include_angles: bool = False
    include_cusps: bool = False
    target_names: list[str] | None = Field(default=None, min_length=1, max_length=16)
    direction: Literal["direct", "retrograde", "either"] = "either"
    search_motion: Literal["forward", "backward"] = "forward"
    step_days: float | None = Field(default=None, ge=0.01)
    solver_tolerance_days: float | None = Field(default=None, gt=0.0)

    @field_validator(
        "jd_start",
        "jd_end",
        "step_days",
        "solver_tolerance_days",
        mode="before",
    )
    @classmethod
    def _finite_numbers(cls, value: Any) -> Any:
        if value is None:
            return value
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("forecast search values must be finite numbers")
        parsed = float(value)
        if not math.isfinite(parsed):
            raise ValueError("forecast search values must be finite numbers")
        return parsed

    @field_validator("tier", mode="before")
    @classmethod
    def _strict_tier(cls, value: Any) -> Any:
        if isinstance(value, bool):
            raise ValueError("tier must be 0, 1, or 2")
        return value

    @field_validator(
        "include_nodes",
        "include_angles",
        "include_cusps",
        mode="before",
    )
    @classmethod
    def _strict_relationship_flags(cls, value: Any) -> bool:
        if not isinstance(value, bool):
            raise ValueError("relationship target inclusion flags must be booleans")
        return value

    @field_validator("aspect_names", mode="before")
    @classmethod
    def _canonical_aspects(cls, value: Any) -> Any:
        if value is None:
            return value
        if not isinstance(value, (list, tuple)):
            raise ValueError("forecast aspect names must be a list or tuple")
        names = [resolve_aspect(item).name for item in value]
        if len(set(names)) != len(names):
            raise ValueError("forecast aspect names must be unique after alias resolution")
        return names

    @field_validator("moving_bodies", "target_names", "aspect_names")
    @classmethod
    def _unique_names(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        if any(not isinstance(item, str) or not item.strip() or item != item.strip() for item in value):
            raise ValueError("forecast names must be non-empty trimmed strings")
        if len(set(value)) != len(value):
            raise ValueError("forecast names must be unique")
        return value

    @model_validator(mode="after")
    def _bounded_window(self) -> "_RelationshipTransitRequest":
        if self.jd_end <= self.jd_start:
            raise ValueError("jd_end must be greater than jd_start")
        if self.jd_end - self.jd_start > 36_525.0:
            raise ValueError("relationship transit windows may not exceed 36525 days")
        _select_aspects(self.tier, self.aspect_names, self.optional_sets)
        return self


class CompositeTransitRequest(_RelationshipTransitRequest):
    chart: CompositeChartRequest


class DavisonTransitRequest(_RelationshipTransitRequest):
    chart: DavisonChartRequest


class RelationshipChartIdentityResponse(_StrictModel):
    chart_id: str
    chart_kind: str
    method: str
    epoch_jd_ut: float
    includes_house_frame: bool
    relation_basis: str
    geometry_sha256: str
    construction_truth: (
        CompositeComputationTruthResponse | DavisonComputationTruthResponse
    )
    reference_latitude: float | None = None
    reference_longitude: float | None = None
    correction_mode: str | None = None
    reference_frame: str
    timescale: str


class RelationshipTransitTargetResponse(_StrictModel):
    chart_id: str
    name: str
    target_kind: str
    longitude: float
    source_path: str


class RelationshipChartTargetSetResponse(_StrictModel):
    identity: RelationshipChartIdentityResponse
    targets: list[RelationshipTransitTargetResponse]
    target_count: int


class RelationshipTransitEventResponse(_StrictModel):
    chart_id: str
    target: RelationshipTransitTargetResponse
    moving_body: str
    aspect_name: str
    aspect_symbol: str
    aspect_angle_deg: float
    directional_offset_deg: float
    jd_exact: float
    direction: str
    perfection_longitude: float
    transit: TransitEventResponse
    event_source: str
    orb_boundaries_computed: bool
    interpretation: str


class RelationshipTransitSearchTruthResponse(_StrictModel):
    optional_sets: list[OptionalAspectSetValue] = Field(default_factory=list)
    chart_id: str
    moving_bodies: list[str]
    target_names: list[str]
    tier: int
    aspect_names: list[str]
    jd_start: float
    jd_end: float
    step_days: float | None = None
    policy_step_days_override: float | None = None
    solver_tolerance_days: float
    step_policy: str
    transit_policy_source: str
    direction: str
    search_motion: str
    search_call_count: int
    event_count: int
    event_source: str
    target_motion: str
    event_kind: str
    orb_window_policy: str
    interpretation: str


class RelationshipTransitSearchResponse(_StrictModel):
    target_set: RelationshipChartTargetSetResponse
    events: list[RelationshipTransitEventResponse]
    computation_truth: RelationshipTransitSearchTruthResponse
    event_count: int


class FixedStarAstrocartographyRequest(_StrictModel):
    star_names: list[str] = Field(min_length=1, max_length=16)
    jd_ut: float
    jd_tt: float
    lat_step: float = Field(default=2.0, ge=0.5, le=178.0)
    refraction: bool = False

    @field_validator("star_names")
    @classmethod
    def _unique_star_names(cls, value: list[str]) -> list[str]:
        if any(not name.strip() or name != name.strip() for name in value):
            raise ValueError("star names must be non-empty trimmed strings")
        if len(set(value)) != len(value):
            raise ValueError("star names must be unique")
        return value

    @field_validator("jd_ut", "jd_tt", "lat_step", mode="before")
    @classmethod
    def _finite_values(cls, value: Any) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("fixed-star ACG values must be finite numbers")
        parsed = float(value)
        if not math.isfinite(parsed):
            raise ValueError("fixed-star ACG values must be finite numbers")
        return parsed

    @field_validator("refraction", mode="before")
    @classmethod
    def _strict_fixed_star_refraction(cls, value: Any) -> bool:
        if not isinstance(value, bool):
            raise ValueError("refraction must be a boolean")
        return value


class FixedStarAstrocartographySubjectResponse(_StrictModel):
    requested_name: str
    canonical_name: str
    nomenclature: str
    constellation: str | None = None
    source_kind: str
    lookup_kind: str
    hipparcos_name: str | None = None
    source_mode: str
    gaia_match_status: str
    gaia_source_index: int | None = None
    merge_state: str
    observer_mode: str
    relation_kind: str
    relation_basis: str
    true_position: bool
    dedup_applied: bool
    is_topocentric: bool
    longitude: float
    latitude: float
    right_ascension: float
    declination: float
    magnitude: float
    position_source: str


class FixedStarAstrocartographyTruthResponse(_StrictModel):
    requested_names: list[str]
    canonical_names: list[str]
    jd_ut: float
    jd_tt: float
    apparent_sidereal_time_deg: float
    true_obliquity_deg: float
    nutation_longitude_deg: float
    lat_step: float
    refraction: bool
    coordinate_frame: str
    star_position_source: str
    equatorial_conversion_source: str
    line_geometry_source: str
    point_geometry_source: str
    interpretation: str


class FixedStarAstrocartographyResponse(_StrictModel):
    subjects: list[FixedStarAstrocartographySubjectResponse]
    lines: list[AstrocartographyLineResponse]
    subplanetary_points: list[AstrocartographySubplanetaryPointResponse]
    computation_truth: FixedStarAstrocartographyTruthResponse


class DynamicAstrocartographyRequest(_StrictModel):
    epochs_jd_ut: list[float] = Field(min_length=1, max_length=32)
    bodies: list[str] = Field(min_length=1, max_length=4)
    observer_latitude: float | None = Field(default=None, ge=-90.0, le=90.0, description="Required in the event frame.")
    observer_longitude: float | None = Field(default=None, ge=-180.0, le=180.0, description="Required in the event frame.")
    observer_elevation_m: float = 0.0
    natal_jd_ut1: float | None = Field(default=None, description="Selects the fixed natal frame with a geocentric origin.")
    lat_step: float = Field(default=2.0, ge=0.5, le=178.0)
    refraction: bool = False

    @field_validator(
        "epochs_jd_ut",
        "observer_latitude",
        "observer_longitude",
        "observer_elevation_m",
        "natal_jd_ut1",
        "lat_step",
        mode="before",
    )
    @classmethod
    def _finite_dynamic_values(cls, value: Any) -> Any:
        if value is None:
            return None
        values = value if isinstance(value, list) else [value]
        try:
            parsed = [
                float(item) for item in values
                if isinstance(item, (int, float)) and not isinstance(item, bool)
            ]
        except OverflowError as exc:
            raise ValueError("dynamic ACG values must be finite numbers") from exc
        if len(parsed) != len(values) or not all(math.isfinite(item) for item in parsed):
            raise ValueError("dynamic ACG values must be finite numbers")
        return parsed if isinstance(value, list) else parsed[0]

    @field_validator("bodies")
    @classmethod
    def _unique_bodies(cls, value: list[str]) -> list[str]:
        if any(not body.strip() or body != body.strip() for body in value):
            raise ValueError("dynamic ACG bodies must be non-empty trimmed strings")
        if len(set(value)) != len(value):
            raise ValueError("dynamic ACG bodies must be unique")
        return value

    @field_validator("refraction", mode="before")
    @classmethod
    def _strict_dynamic_refraction(cls, value: Any) -> bool:
        if not isinstance(value, bool):
            raise ValueError("refraction must be a boolean")
        return value

    @model_validator(mode="after")
    def _increasing_epochs(self) -> "DynamicAstrocartographyRequest":
        if any(
            later <= earlier
            for earlier, later in zip(self.epochs_jd_ut, self.epochs_jd_ut[1:])
        ):
            raise ValueError("dynamic ACG epochs must be strictly increasing")
        if self.natal_jd_ut1 is None:
            if self.observer_latitude is None or self.observer_longitude is None:
                raise ValueError("event frame requires observer_latitude and observer_longitude")
        elif self.observer_latitude is not None or self.observer_longitude is not None or self.observer_elevation_m != 0.0:
            raise ValueError("natal frame uses a geocentric origin; omit observer options")
        return self


class DynamicAstrocartographyPositionResponse(_StrictModel):
    body: str
    right_ascension: float
    declination: float
    position_source: str


class DynamicAstrocartographySnapshotTruthResponse(_StrictModel):
    jd_ut: float
    jd_tt: float
    bodies: list[str]
    observer_latitude: float | None
    observer_longitude: float | None
    observer_elevation_m: float | None
    apparent_sidereal_time_deg: float
    true_obliquity_deg: float
    nutation_longitude_deg: float
    lat_step: float
    refraction: bool
    mode: str
    coordinate_frame: str
    timescale: str
    line_geometry_source: str
    interpretation: str
    natal_jd_ut1: float | None = None
    natal_jd_tt: float | None = None


class DynamicAstrocartographySnapshotResponse(_StrictModel):
    positions: list[DynamicAstrocartographyPositionResponse]
    lines: list[AstrocartographyLineResponse]
    computation_truth: DynamicAstrocartographySnapshotTruthResponse
    jd_ut: float


class AstrocartographyCurvePointShiftResponse(_StrictModel):
    latitude: float
    source_longitude: float
    target_longitude: float
    signed_delta_deg: float


class DynamicAstrocartographyLineTransitionResponse(_StrictModel):
    body: str
    line_type: str
    source_jd_ut: float
    target_jd_ut: float
    source_meridian_longitude: float | None = None
    target_meridian_longitude: float | None = None
    meridian_signed_delta_deg: float | None = None
    curve_point_shifts: list[AstrocartographyCurvePointShiftResponse]
    source_only_latitudes: list[float]
    target_only_latitudes: list[float]


class DynamicAstrocartographySeriesTruthResponse(_StrictModel):
    mode: str
    epochs_jd_ut: list[float]
    bodies: list[str]
    snapshot_count: int
    transition_count: int
    epoch_policy: str
    comparison_policy: str
    progressed_mode: str
    directed_mode: str
    interpretation: str
    natal_jd_ut1: float | None = None
    natal_jd_tt: float | None = None


class DynamicAstrocartographyResponse(_StrictModel):
    snapshots: list[DynamicAstrocartographySnapshotResponse]
    transitions: list[DynamicAstrocartographyLineTransitionResponse]
    computation_truth: DynamicAstrocartographySeriesTruthResponse


class RelocatedReturnRequest(_StrictModel):
    return_kind: Literal["solar_return", "lunar_return", "planetary_return"]
    natal_longitude: float
    body: str | None = None
    year: int | None = None
    jd_start: float | None = None
    direction: Literal["direct", "retrograde", "either"] = "direct"
    source_latitude: float = Field(ge=-90.0, le=90.0)
    source_longitude: float = Field(ge=-180.0, le=180.0)
    relocated_latitude: float = Field(ge=-90.0, le=90.0)
    relocated_longitude: float = Field(ge=-180.0, le=180.0)
    source_house_system: str = HouseSystem.PLACIDUS
    relocated_house_system: str | None = None
    bodies: list[str] | None = Field(default=None, min_length=1, max_length=16)
    step_days: float | None = Field(default=None, ge=0.01)
    solver_tolerance_days: float | None = Field(default=None, gt=0.0)
    house_policy: HousePolicyRequest | None = None

    @field_validator(
        "natal_longitude",
        "jd_start",
        "source_latitude",
        "source_longitude",
        "relocated_latitude",
        "relocated_longitude",
        "step_days",
        "solver_tolerance_days",
        mode="before",
    )
    @classmethod
    def _finite_return_values(cls, value: Any) -> Any:
        if value is None:
            return value
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("relocated-return values must be finite numbers")
        parsed = float(value)
        if not math.isfinite(parsed):
            raise ValueError("relocated-return values must be finite numbers")
        return parsed

    @field_validator("year", mode="before")
    @classmethod
    def _strict_year(cls, value: Any) -> Any:
        if value is not None and (isinstance(value, bool) or not isinstance(value, int)):
            raise ValueError("year must be an integer")
        return value

    @field_validator("body")
    @classmethod
    def _trimmed_body(cls, value: str | None) -> str | None:
        if value is not None and (not value.strip() or value != value.strip()):
            raise ValueError("body must be a non-empty trimmed string")
        return value

    @field_validator("source_house_system", "relocated_house_system")
    @classmethod
    def _trimmed_house_system(cls, value: str | None) -> str | None:
        if value is not None and (not value.strip() or value != value.strip()):
            raise ValueError("house systems must be non-empty trimmed strings")
        return value

    @field_validator("bodies")
    @classmethod
    def _unique_chart_bodies(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        if any(not body.strip() or body != body.strip() for body in value):
            raise ValueError("chart bodies must be non-empty trimmed strings")
        if len(set(value)) != len(value):
            raise ValueError("chart bodies must be unique")
        return value

    @model_validator(mode="after")
    def _return_selector(self) -> "RelocatedReturnRequest":
        if self.return_kind == "solar_return":
            if self.year is None or self.jd_start is not None:
                raise ValueError("solar_return requires year and forbids jd_start")
            if self.body not in (None, "Sun") or self.direction != "direct":
                raise ValueError("solar_return is a direct Sun return")
        elif self.return_kind == "lunar_return":
            if self.jd_start is None or self.year is not None:
                raise ValueError("lunar_return requires jd_start and forbids year")
            if self.body not in (None, "Moon") or self.direction != "direct":
                raise ValueError("lunar_return is a direct Moon return")
        else:
            if self.body is None or self.jd_start is None or self.year is not None:
                raise ValueError("planetary_return requires body and jd_start and forbids year")
        return self


class NatalRelocationRequest(_StrictModel):
    """Recast a chart from one timezone-aware natal instant at a second site."""

    dt: AwareDatetime
    source_latitude: float = Field(strict=True, ge=-90, le=90, allow_inf_nan=False)
    source_longitude: float = Field(strict=True, ge=-180, le=180, allow_inf_nan=False)
    relocated_latitude: float = Field(strict=True, ge=-90, le=90, allow_inf_nan=False)
    relocated_longitude: float = Field(strict=True, ge=-180, le=180, allow_inf_nan=False)
    source_house_system: str = Field(default=HouseSystem.PLACIDUS, min_length=1, max_length=128)
    relocated_house_system: str | None = Field(default=None, min_length=1, max_length=128)
    bodies: list[Annotated[str, Field(min_length=1, max_length=128)]] | None = Field(
        default=None, min_length=1, max_length=16,
    )
    house_policy: HousePolicyRequest | None = None

    @field_validator("dt", mode="before")
    @classmethod
    def _require_civil_datetime(cls, value: Any) -> datetime:
        if isinstance(value, datetime):
            return value
        if isinstance(value, str):
            iso = value[:-1] + "+00:00" if value.endswith("Z") else value
            try:
                return datetime.fromisoformat(iso)
            except ValueError as exc:
                raise ValueError("dt must be an ISO 8601 datetime with a UTC offset") from exc
        raise ValueError("dt must be an ISO 8601 datetime with a UTC offset")

    @field_validator("bodies")
    @classmethod
    def _require_unique_bodies(cls, value: list[str] | None) -> list[str] | None:
        if value is not None:
            if any(body != body.strip() for body in value):
                raise ValueError("chart bodies must be non-empty trimmed strings")
            if len(set(value)) != len(value):
                raise ValueError("chart bodies must be unique")
        return value


class ChartContextResponse(_StrictModel):
    jd_ut: float
    jd_tt: float
    latitude: float
    longitude: float
    planets: dict[str, PlanetPositionResponse]
    nodes: dict[str, NodePositionResponse]
    houses: HousesResponse
    is_day: bool


class NatalRelocationTruthResponse(_StrictModel):
    """Source epoch and preserved-snapshot receipt for natal relocation."""

    datetime_utc: AwareDatetime
    chart_source: Literal["moira.chart.create_chart"] = "moira.chart.create_chart"
    relocation_source: Literal["moira.chart.relocated_chart"] = "moira.chart.relocated_chart"
    same_epoch: Literal[True] = True
    same_celestial_snapshot: Literal[True] = True


class NatalRelocationResponse(_StrictModel):
    source_chart: ChartContextResponse
    relocated_chart: ChartContextResponse
    relocation_truth: NatalRelocationTruthResponse


class ReturnMomentTruthResponse(_StrictModel):
    return_kind: str
    body: str
    natal_longitude: float
    jd_return_ut: float
    direction: str
    timing_source: str
    search_policy: "ReturnSearchPolicyTruthResponse"
    year: int | None = None
    search_start_jd_ut: float | None = None
    reference_frame: str
    timescale: str


class ReturnSearchPolicyTruthResponse(_StrictModel):
    step_days_override: float | None = None
    default_max_days: float | None = None
    per_body_max_days: list[tuple[str, float]]
    solver_tolerance_days: float
    policy_source: str


class ReturnRelocationTruthResponse(_StrictModel):
    source_latitude: float
    source_longitude: float
    relocated_latitude: float
    relocated_longitude: float
    source_requested_house_system: str
    source_effective_house_system: str
    source_house_fallback: bool
    relocated_requested_house_system: str
    relocated_effective_house_system: str
    relocated_house_fallback: bool
    same_epoch: bool
    same_celestial_snapshot: bool
    chart_source: str
    relocation_source: str
    interpretation: str


class RelocatedReturnResponse(_StrictModel):
    source_chart: ChartContextResponse
    relocated_chart: ChartContextResponse
    return_truth: ReturnMomentTruthResponse
    relocation_truth: ReturnRelocationTruthResponse


__all__ = [
    "AstrocartographyCurvePointShiftResponse",
    "ChartContextResponse",
    "CompositeTransitRequest",
    "DavisonTransitRequest",
    "DynamicAstrocartographyLineTransitionResponse",
    "DynamicAstrocartographyPositionResponse",
    "DynamicAstrocartographyRequest",
    "DynamicAstrocartographyResponse",
    "DynamicAstrocartographySeriesTruthResponse",
    "DynamicAstrocartographySnapshotResponse",
    "DynamicAstrocartographySnapshotTruthResponse",
    "FixedStarAstrocartographyRequest",
    "FixedStarAstrocartographyResponse",
    "FixedStarAstrocartographySubjectResponse",
    "FixedStarAstrocartographyTruthResponse",
    "NatalRelocationRequest",
    "NatalRelocationResponse",
    "RelocatedReturnRequest",
    "RelocatedReturnResponse",
    "RelationshipChartIdentityResponse",
    "RelationshipChartTargetSetResponse",
    "RelationshipTransitEventResponse",
    "RelationshipTransitSearchResponse",
    "RelationshipTransitSearchTruthResponse",
    "RelationshipTransitTargetResponse",
    "ReturnMomentTruthResponse",
    "ReturnSearchPolicyTruthResponse",
    "ReturnRelocationTruthResponse",
]


ReturnMomentTruthResponse.model_rebuild()

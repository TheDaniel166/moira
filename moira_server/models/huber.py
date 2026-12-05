"""Transport models for Huber chart construction and house-frame analysis."""

from __future__ import annotations

import math
from datetime import date
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, field_validator, model_validator

from moira.constants import HouseSystem
from moira.geodetic_analysis import GeodeticHouseChart
from moira.houses import HouseCusps
from moira.huber import CYCLE_YEARS, AgePointPosition, HouseZone
from moira.huber_charts import HuberChart
from moira.huber_clicks import HuberClickContact, HuberClickMode
from moira.huber_dynamics import (
    HuberCountingContribution, HuberCountingTotals, HuberDynamicQuadrants, HuberPartnerQuadrantPhase,
    HuberQuadrant, HuberQuadrantPosition,
)
from moira.huber_family import HuberFamilyPlacement, HuberFamilyRelationship
from moira.huber_local import HuberLocalPlacement
from moira.huber_patterns import HuberAspectLink
from moira.lifeclock import LifeClockEvent
from moira.nodes import NodeData
from moira.planets import PlanetData

from .relationship import HuberAspectLinkResponse


HUBER_MAX_POINTS = 64
HUBER_MAX_CONTACT_SPAN_YEARS = 144.0
HUBER_MIN_CONTACT_STEP_YEARS = 1.0 / 52.0
HUBER_MAX_ORB = 15.0
HUBER_MAX_POINT_NAME_LENGTH = 64
HUBER_KOCH_SYSTEM = HouseSystem.KOCH


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _finite(value: float, field_name: str) -> float:
    parsed = float(value)
    if not math.isfinite(parsed):
        raise ValueError(f"{field_name} must be finite")
    return parsed


def _clean_points(value: dict[str, float]) -> dict[str, float]:
    if not value:
        raise ValueError("points must contain at least one entry")
    if len(value) > HUBER_MAX_POINTS:
        raise ValueError(f"points may contain at most {HUBER_MAX_POINTS} entries")

    cleaned: dict[str, float] = {}
    for raw_name, longitude in value.items():
        name = str(raw_name).strip()
        if not name:
            raise ValueError("point names must be non-empty")
        if len(name) > HUBER_MAX_POINT_NAME_LENGTH:
            raise ValueError(
                f"point names may contain at most {HUBER_MAX_POINT_NAME_LENGTH} characters"
            )
        if name in cleaned:
            raise ValueError("point names must be unique after trimming")
        if not math.isfinite(longitude):
            raise ValueError("point longitudes must be finite")
        cleaned[name] = longitude
    return cleaned


def _reject_boolean_longitude(value: object) -> object:
    if isinstance(value, bool):
        raise ValueError("Boolean point longitudes are invalid")
    return value


_PointLongitude = Annotated[float, BeforeValidator(_reject_boolean_longitude)]


class HuberDirectHouseFrameRequest(_StrictModel):
    cusps: list[float] = Field(min_length=12, max_length=12)
    asc: float
    mc: float
    armc: float
    system: str = Field(default=HUBER_KOCH_SYSTEM, min_length=1, max_length=8)
    effective_system: str | None = Field(default=None, min_length=1, max_length=8)
    fallback: bool = False
    fallback_reason: str | None = None

    @field_validator("cusps")
    @classmethod
    def _valid_cusps(cls, value: list[float]) -> list[float]:
        if len(value) != 12:
            raise ValueError("house_frame.cusps must contain exactly 12 longitudes")
        for longitude in value:
            if not math.isfinite(longitude):
                raise ValueError("house_frame.cusps must be finite")
        return value

    @field_validator("asc", "mc", "armc")
    @classmethod
    def _valid_anchor(cls, value: float, info) -> float:
        return _finite(value, f"house_frame.{info.field_name}")

    @field_validator("system", "effective_system")
    @classmethod
    def _valid_system(cls, value: str | None, info) -> str | None:
        if value is None:
            return value
        stripped = value.strip()
        if not stripped:
            raise ValueError(f"house_frame.{info.field_name} must be non-empty")
        return stripped

    @field_validator("fallback", mode="before")
    @classmethod
    def _strict_fallback_boolean(cls, value: bool) -> bool:
        if not isinstance(value, bool):
            raise ValueError("house_frame.fallback must be a boolean")
        return value

    @model_validator(mode="after")
    def _valid_fallback_truth(self) -> "HuberDirectHouseFrameRequest":
        if self.fallback and not self.fallback_reason:
            raise ValueError("house_frame.fallback_reason is required when fallback is true")
        if not self.fallback and self.fallback_reason is not None:
            raise ValueError("house_frame.fallback_reason must be null when fallback is false")
        return self


class HuberHouseFrameRequest(_StrictModel):
    source: str = Field(default="direct_cusps")
    direct: HuberDirectHouseFrameRequest

    @field_validator("source")
    @classmethod
    def _direct_only(cls, value: str) -> str:
        if value != "direct_cusps":
            raise ValueError("only source='direct_cusps' is admitted for P12-07")
        return value


class HuberDynamicIntensityRequest(_StrictModel):
    house: int = Field(ge=1, le=12)
    fraction: float = Field(ge=0.0, le=1.0)

    @field_validator("fraction", mode="before")
    @classmethod
    def _finite_fraction(cls, value: float) -> float:
        return _finite(value, "fraction")


class HuberHouseZonesRequest(_StrictModel):
    house_frame: HuberHouseFrameRequest


class HuberAgePointRequest(_StrictModel):
    age_years: float = Field(ge=0.0)
    house_frame: HuberHouseFrameRequest
    include_intensity: bool = Field(
        default=False,
        description=(
            "Opt in to the unverified Moira editorial intensity curve value. "
            "Off by default: no published Huber formula has been verified."
        ),
    )

    @field_validator("age_years", mode="before")
    @classmethod
    def _finite_age(cls, value: float) -> float:
        return _finite(value, "age_years")

    @field_validator("include_intensity", mode="before")
    @classmethod
    def _strict_include_intensity(cls, value: object) -> object:
        if not isinstance(value, bool):
            raise ValueError("include_intensity must be a boolean")
        return value


class HuberIntensityAtRequest(HuberHouseZonesRequest):
    longitude: float

    @field_validator("longitude")
    @classmethod
    def _finite_longitude(cls, value: float) -> float:
        return _finite(value, "longitude")


class HuberChartIntensityProfileRequest(HuberHouseZonesRequest):
    points: dict[str, float]

    @field_validator("points")
    @classmethod
    def _valid_points(cls, value: dict[str, float]) -> dict[str, float]:
        return _clean_points(value)


class HuberHouseChartRequest(HuberChartIntensityProfileRequest):
    """The direct Koch frame and tropical natal planet and optional node positions."""


class HuberDynamicsRequest(HuberChartIntensityProfileRequest):
    """The direct Koch frame and tropical natal planets or True North Node."""

    points: dict[str, _PointLongitude]


class HuberClickSubjectRequest(HuberHouseChartRequest):
    """One Click subject's direct Koch frame and natal planet longitudes."""

    points: dict[str, _PointLongitude]


class HuberClickHoroscopeRequest(_StrictModel):
    first: HuberClickSubjectRequest
    second: HuberClickSubjectRequest | None = None
    mode: HuberClickMode = "house_house"


_FiniteNumber = Annotated[float, Field(strict=True, allow_inf_nan=False)]
_Age = Annotated[_FiniteNumber, Field(ge=0)]


def _civil_date(value: object) -> date:
    if type(value) is date:
        return value
    if isinstance(value, str):
        try:
            parsed = date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("birth_date must be a calendar date in YYYY-MM-DD format") from exc
        if parsed.isoformat() == value:
            return parsed
    raise ValueError("birth_date must be a calendar date in YYYY-MM-DD format")


class HuberNumericDirectHouseFrameRequest(HuberDirectHouseFrameRequest):
    """A direct house frame expressed in JSON numbers."""

    cusps: list[_FiniteNumber] = Field(min_length=12, max_length=12)
    asc: _FiniteNumber
    mc: _FiniteNumber
    armc: _FiniteNumber


class HuberNumericHouseFrameRequest(HuberHouseFrameRequest):
    """Caller-supplied geometry with numeric cusps and angle anchors."""

    direct: HuberNumericDirectHouseFrameRequest


class HuberNatalGeometryRequest(_StrictModel):
    """One natal Koch frame and a map of numeric tropical longitudes."""

    house_frame: HuberNumericHouseFrameRequest
    points: Annotated[dict[str, _FiniteNumber], AfterValidator(_clean_points)]


class HuberPartnerDynamicQuadrantsRequest(_StrictModel):
    """Two direct Koch subjects on a shared nine-phase comparison scale."""

    first: HuberNatalGeometryRequest
    second: HuberNatalGeometryRequest


class HuberLocalHoroscopeRequest(_StrictModel):
    """Natal UT1 epoch and geographic coordinates for birth and destination."""

    natal_jd_ut1: _FiniteNumber
    natal_latitude_deg: Annotated[_FiniteNumber, Field(ge=-90, le=90)]
    natal_longitude_deg: Annotated[_FiniteNumber, Field(ge=-180, le=180)]
    latitude_deg: Annotated[_FiniteNumber, Field(ge=-90, le=90)]
    longitude_deg: Annotated[_FiniteNumber, Field(ge=-180, le=180)]


class HuberLocalAgePointRequest(HuberLocalHoroscopeRequest):
    """A local horoscope input with the optional age sample and civil date basis."""

    age_years: _Age | None = None
    start_age: _Age = 0.0
    end_age: _Age = CYCLE_YEARS
    birth_date: Annotated[date, BeforeValidator(_civil_date)] | None = None


class HuberLocalNatalResponse(_StrictModel):
    """The geocentric natal data and Koch frame used for the Local Horoscope."""

    model_config = ConfigDict(from_attributes=True, extra="forbid")

    jd_ut1: float = Field(validation_alias="jd_ut")
    jd_tt: float
    latitude: float
    longitude: float
    houses: HouseCusps
    planets: dict[str, PlanetData]
    nodes: dict[str, NodeData]
    is_day: bool


class HuberLocalHoroscopeResponse(_StrictModel):
    """Both Koch frames, paired placements, and shared natal aspect evidence."""

    model_config = ConfigDict(from_attributes=True, extra="forbid")

    natal: HuberLocalNatalResponse
    local: GeodeticHouseChart
    placements: tuple[HuberLocalPlacement, ...]
    aspects: tuple[HuberAspectLink, ...]
    source: str


class HuberSevenRaysRequest(_StrictModel):
    """The natal angles and points used to calculate the eight rays."""

    natal_ascendant_deg: _FiniteNumber
    natal_midheaven_deg: _FiniteNumber
    points: Annotated[dict[str, _FiniteNumber], AfterValidator(_clean_points)]


class HuberNodalAgePointRequest(_StrictModel):
    """One age and the natal True North Node longitude."""

    age_years: _Age
    true_north_node_deg: _FiniteNumber


class HuberTemperamentAgePointRequest(HuberHouseZonesRequest):
    """One age and the Koch frame for the temperament spiral."""

    age_years: _Age
    house_frame: HuberNumericHouseFrameRequest


class _StrictResponse(_StrictModel):
    """Read the engine vessel into a closed REST response model."""

    model_config = ConfigDict(from_attributes=True)


class HuberIntegrationChartResponse(_StrictResponse):
    """The two aligned chart layers and their Integration aspects."""

    house_chart: HuberChart
    moon_node_chart: HuberChart
    aspects: tuple[HuberAspectLink, ...]
    source: str
    orb_source: str


class HuberFamilyModelResponse(_StrictResponse):
    """The three family roles and their original natal aspect paths."""

    father: HuberFamilyPlacement
    mother: HuberFamilyPlacement
    child: HuberFamilyPlacement
    relationships: tuple[HuberFamilyRelationship, ...]
    source: str
    orb_source: str


class HuberPartnerDynamicQuadrantsResponse(_StrictResponse):
    """Both Huber quadrant sequences and their aligned phases."""

    first: HuberDynamicQuadrants
    second: HuberDynamicQuadrants
    phases: tuple[HuberPartnerQuadrantPhase, ...]
    source: str


class HuberLocalAgePointResponse(_StrictResponse):
    """The two age samples and their natal and destination events."""

    natal: AgePointPosition | None
    local: AgePointPosition | None
    natal_events: tuple[LifeClockEvent, ...]
    local_events: tuple[LifeClockEvent, ...]
    start_age: float
    end_age: float
    birth_date: date | None
    date_basis: Literal["civil_birth_anniversaries"] | None
    source: str


class HuberAgePointPositionResponse(_StrictResponse):
    """One position on the requested Age Point track."""

    age_years: float
    cycle: int
    house: int
    fraction_through_house: float
    longitude: float
    zone: HouseZone
    years_into_house: float
    intensity: float | None = None


class HuberLifeClockRequest(HuberHouseZonesRequest):
    points: dict[str, float] = Field(default_factory=dict)
    start_age: float = Field(default=0.0, ge=0.0)
    end_age: float = Field(default=CYCLE_YEARS, ge=0.0)
    age_years: float | None = Field(default=None, ge=0.0)
    birth_date: date | None = None

    @field_validator("points")
    @classmethod
    def _valid_points(cls, value: dict[str, float]) -> dict[str, float]:
        return _clean_points(value) if value else value

    @field_validator("start_age", "end_age", "age_years")
    @classmethod
    def _finite_age(cls, value: float | None, info) -> float | None:
        return _finite(value, info.field_name) if value is not None else None


class HuberMoonNodeChartRequest(_StrictModel):
    natal_ascendant_deg: float
    true_north_node_deg: float
    points: dict[str, float]

    @field_validator("natal_ascendant_deg", "true_north_node_deg")
    @classmethod
    def _finite_anchor(cls, value: float, info) -> float:
        return _finite(value, info.field_name)

    @field_validator("points")
    @classmethod
    def _valid_points(cls, value: dict[str, float]) -> dict[str, float]:
        return _clean_points(value)


class HuberAgePointContactsRequest(HuberChartIntensityProfileRequest):
    orb: float = Field(default=2.0, ge=0.0, le=HUBER_MAX_ORB)
    start_age: float = Field(default=0.0, ge=0.0)
    end_age: float = Field(default=72.0, ge=0.0)
    step_years: float = Field(default=1.0 / 12.0, ge=HUBER_MIN_CONTACT_STEP_YEARS)

    @field_validator("orb", "start_age", "end_age", "step_years")
    @classmethod
    def _finite_scan_value(cls, value: float, info) -> float:
        return _finite(value, info.field_name)

    @model_validator(mode="after")
    def _valid_scan_window(self) -> "HuberAgePointContactsRequest":
        if self.end_age < self.start_age:
            raise ValueError("end_age must be greater than or equal to start_age")
        if self.end_age - self.start_age > HUBER_MAX_CONTACT_SPAN_YEARS:
            raise ValueError(
                f"contact scan span may not exceed {HUBER_MAX_CONTACT_SPAN_YEARS:g} years"
            )
        return self


class HuberBoundsResponse(_StrictModel):
    max_points: int = HUBER_MAX_POINTS
    max_contact_span_years: float = HUBER_MAX_CONTACT_SPAN_YEARS
    min_contact_step_years: float = HUBER_MIN_CONTACT_STEP_YEARS
    max_orb: float = HUBER_MAX_ORB
    max_point_name_length: int = HUBER_MAX_POINT_NAME_LENGTH


class HuberHouseFrameProvenanceResponse(_StrictModel):
    house_frame_source: str
    cusp_derivation_owner: str
    system: str
    requested_system: str
    effective_system: str
    fallback: bool
    fallback_reason: str | None
    is_koch_effective: bool
    koch_doctrine_preferred: bool = True
    chart_backed_derivation: str = "not_admitted_for_p12_07"
    note: str


class HuberHouseFrameResponse(_StrictModel):
    source: str
    cusps: list[float]
    asc: float
    mc: float
    armc: float
    system: str
    effective_system: str
    fallback: bool
    fallback_reason: str | None


class HuberProvenanceResponse(_StrictModel):
    source_module: str = "moira.huber"
    engine_entrypoint: str
    house_frame_source: str = "caller_supplied"
    curve_basis: str = "piecewise_half_cosine_reconstruction"
    curve_status: str = "unverified_editorial"
    curve_verification_note: str = (
        "Moira editorial reconstruction of the Hubers' described curve shape; "
        "no published Huber formula verified; values are not Huber values"
    )
    bounds: HuberBoundsResponse = Field(default_factory=HuberBoundsResponse)
    psychological_interpretation: str = "not_provided"
    chart_construction: str = "not_computed"
    house_derivation: str = "not_computed_by_huber_transport"
    stage_sequence: list[str]


class HuberDynamicIntensityResponse(_StrictModel):
    house: int
    requested_fraction: float
    effective_fraction: float
    intensity: float
    zone: str
    curve_basis: str
    provenance: HuberProvenanceResponse


class HuberHouseZoneResponse(_StrictModel):
    house: int
    cusp_longitude: float
    next_cusp_longitude: float
    house_size: float
    balance_point_longitude: float
    low_point_longitude: float
    balance_point_fraction: float
    low_point_fraction: float


class HuberChartPositionResponse(_StrictModel):
    point: str
    source_point: str
    zodiac_longitude_deg: float
    chart_degree: float
    house: int
    degree_in_house: float


class HuberChartResponse(_StrictModel):
    kind: Literal["house", "moon_node"]
    zodiac_direction: Literal["forward", "reversed"]
    ecliptic_house_cusps_deg: list[float]
    zodiac_boundaries_chart_deg: list[float]
    positions: list[HuberChartPositionResponse]
    aspects: list[HuberAspectLinkResponse]
    source: str
    house_frame_provenance: HuberHouseFrameProvenanceResponse | None = None


class HuberClickHoroscopeResponse(_StrictModel):
    mode: HuberClickMode
    first_chart: HuberChart
    second_chart: HuberChart
    contacts: tuple[HuberClickContact, ...]
    sources: tuple[str, ...]
    orb_source: str
    first_house_frame_provenance: HuberHouseFrameProvenanceResponse
    second_house_frame_provenance: HuberHouseFrameProvenanceResponse | None


class HuberLifeClockResponse(_StrictModel):
    start_age: float
    end_age: float
    natal: AgePointPosition | None
    nodal: AgePointPosition | None
    temperament: AgePointPosition | None
    true_north_node_deg: float | None
    birth_date: date | None
    date_basis: Literal["civil_birth_anniversaries"] | None
    events: list[LifeClockEvent]
    sources: list[str]
    house_frame_provenance: HuberHouseFrameProvenanceResponse


class HuberHouseZonesResponse(_StrictModel):
    zones: list[HuberHouseZoneResponse]
    house_frame: HuberHouseFrameResponse
    house_frame_provenance: HuberHouseFrameProvenanceResponse
    huber_doctrine: str
    provenance: HuberProvenanceResponse


class HuberDynamicCountingResponse(_StrictModel):
    signs: HuberCountingTotals
    houses: HuberCountingTotals
    difference: HuberCountingTotals
    plus_houses: tuple[int, ...]
    minus_houses: tuple[int, ...]
    contributions: tuple[HuberCountingContribution, ...]
    sources: tuple[str, ...]
    house_frame_provenance: HuberHouseFrameProvenanceResponse


class HuberDynamicQuadrantsResponse(_StrictModel):
    quadrants: tuple[HuberQuadrant, ...]
    sequence: tuple[HuberQuadrantPosition, ...]
    source: str
    house_frame_provenance: HuberHouseFrameProvenanceResponse


class HuberAgePointResponse(_StrictModel):
    age_years: float
    cycle: int
    house: int
    fraction_through_house: float
    longitude: float
    zone: str
    years_into_house: float
    intensity: float | None = None
    house_frame_provenance: HuberHouseFrameProvenanceResponse
    provenance: HuberProvenanceResponse


class HuberIntensityAtResponse(_StrictModel):
    longitude: float
    house: int
    fraction: float
    intensity: float
    zone: str
    house_frame_provenance: HuberHouseFrameProvenanceResponse
    provenance: HuberProvenanceResponse


class HuberPlanetIntensityScoreResponse(_StrictModel):
    name: str
    longitude: float
    house: int
    fraction: float
    intensity: float
    zone: str
    near_cusp: bool
    near_low_point: bool


class HuberChartIntensityProfileResponse(_StrictModel):
    scores: list[HuberPlanetIntensityScoreResponse]
    high_intensity: list[HuberPlanetIntensityScoreResponse]
    low_intensity: list[HuberPlanetIntensityScoreResponse]
    mean_intensity: float
    point_count: int
    house_frame_provenance: HuberHouseFrameProvenanceResponse
    provenance: HuberProvenanceResponse


class HuberAgePointContactResponse(_StrictModel):
    age_years: float
    point_name: str
    separation_degrees: float


class HuberScanBoundsResponse(_StrictModel):
    max_contact_span_years: float = HUBER_MAX_CONTACT_SPAN_YEARS
    min_contact_step_years: float = HUBER_MIN_CONTACT_STEP_YEARS
    max_orb: float = HUBER_MAX_ORB
    point_count: int


class HuberAgePointContactsResponse(_StrictModel):
    contacts: list[HuberAgePointContactResponse]
    orb: float
    start_age: float
    end_age: float
    step_years: float
    scan_bounds: HuberScanBoundsResponse
    house_frame_provenance: HuberHouseFrameProvenanceResponse
    provenance: HuberProvenanceResponse

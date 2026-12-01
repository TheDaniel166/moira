"""Bounded request and response contracts for locational geometry."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import Field, StrictBool, StringConstraints, field_validator, model_validator

from moira.aspect_angle_lines import Angle, AspectAngleLineSet, AspectAnglePoint, AspectAngleSamples, Geometry
from moira.geodetic_angle_lines import GeodeticAnglePoint, GeodeticAspectLineSet, GeodeticMidpointLineSet
from moira.geodetic_curves import (
    GeodeticAspectBirthTimeLoci,
    GeodeticBirthTimeLoci,
    GeodeticBirthTimeMembership,
    GeodeticMidpointBirthTimeLoci,
)
from moira.midpoint_angle_lines import ZodiacalMidpointAngleSamples, ZodiacalMidpointLineSet
from moira.locational_forecasting import RelocatedAngleArrivalResult
from moira.paran_contacts import BirthMomentParanResult
from moira.relationship_astrocartography import CompositeAstrocartographyFrame
from moira.synastry import CompositeComputationTruth, DavisonComputationTruth

from .astrocartography import AstrocartographyLineResponse
from .common import _StrictModel

Finite = Annotated[float, Field(strict=True, allow_inf_nan=False)]
Latitude = Annotated[Finite, Field(ge=-90, le=90)]
Longitude = Annotated[Finite, Field(ge=-180, le=180)]
Obliquity = Annotated[Finite, Field(ge=0, lt=90)]
EclipticObliquity = Annotated[Finite, Field(gt=0, lt=90)]
GeodeticObliquity = Annotated[Finite, Field(ge=22, le=25)]
PositiveRadius = Annotated[Finite, Field(gt=0)]
Site = tuple[Latitude, Longitude]
BodyName = Annotated[str, StringConstraints(min_length=1, max_length=128, pattern=r"\S")]
Bodies = Annotated[list[BodyName], Field(min_length=1, max_length=12)]
Pair = tuple[BodyName, BodyName]
Pairs = Annotated[list[Pair], Field(min_length=1, max_length=12)]
Aspect = Literal[60, 90, 120]
Aspects = Annotated[list[Aspect], Field(min_length=1, max_length=3)]
SignedAspect = Literal[-120, -90, -60, 60, 90, 120]
Angles = Annotated[list[Angle], Field(min_length=1, max_length=4)]
TropicalLongitudes = Annotated[dict[BodyName, Finite], Field(min_length=1, max_length=12)]


class EquatorialDirection(_StrictModel):
    right_ascension_deg: Finite
    declination_deg: Latitude


Directions = Annotated[dict[BodyName, EquatorialDirection], Field(min_length=1, max_length=12)]


class DirectionsRequest(_StrictModel):
    directions: Directions
    gast_deg: Finite


class PrimeVerticalRequest(DirectionsRequest):
    sample_step_deg: Annotated[Finite, Field(ge=0.1, le=30)] = 2.0


class BirthMomentParanRequest(DirectionsRequest):
    jd_ut1: Finite
    lunar_model: Literal["fixed_direction", "finite_distance"] = "fixed_direction"
    horizon_altitude_deg: Annotated[Finite, Field(gt=-90, lt=90)] = 0.0


class LocalSpaceAlignmentRequest(_StrictModel):
    origin: Site
    destination: Site
    planetary_azimuth_deg: Finite
    sphere_radius_km: PositiveRadius | None = None
    polar_reference_meridian_deg: Finite | None = None


class AngularLineRequest(EquatorialDirection):
    body: BodyName
    angle: Angle
    gast_deg: Finite


class NearestAngularLineRequest(_StrictModel):
    line: AngularLineRequest
    site: Site
    sphere_radius_km: PositiveRadius | None = None


class LocalSpaceCrossingsRequest(_StrictModel):
    line: AngularLineRequest
    origin: Site
    planetary_azimuth_deg: Finite
    path: Literal["forward", "reverse", "both"] = "both"
    sphere_radius_km: PositiveRadius | None = None
    polar_reference_meridian_deg: Finite | None = None


class RelocatedAngleArrivalsRequest(_StrictModel):
    body: BodyName
    anchor_jd_ut1: Finite
    latitude_deg: Latitude
    longitude_deg: Longitude
    start_jd_ut1: Finite
    end_jd_ut1: Finite
    projection: Literal["in_mundo", "in_zodiaco"] = "in_mundo"
    angles: Angles = Field(default_factory=lambda: ["MC", "IC", "ASC", "DSC"])


class RelocatedAngleArrivalsResponse(_StrictModel):
    result: RelocatedAngleArrivalResult
    complete: bool


class BirthMomentParanResponse(_StrictModel):
    result: BirthMomentParanResult
    coverage_complete: bool


class ZodiacalAspectSource(_StrictModel):
    kind: Literal["zodiacal"]
    body: BodyName
    ecliptic_longitude_deg: Finite
    gast_deg: Finite
    obliquity_deg: EclipticObliquity


class PlacidianAspectSource(EquatorialDirection):
    kind: Literal["placidian_mundane"]
    body: BodyName
    gast_deg: Finite


class DatedAspectSource(_StrictModel):
    kind: Literal["epoch"]
    body: BodyName
    jd_ut1: Finite
    geometry: Geometry


class LongitudeMidpointSource(_StrictModel):
    kind: Literal["positions"]
    ecliptic_longitudes_deg: TropicalLongitudes
    gast_deg: Finite
    obliquity_deg: EclipticObliquity


class DatedMidpointSource(_StrictModel):
    kind: Literal["epoch"]
    jd_ut1: Finite


class LocusSampling(_StrictModel):
    latitude_step_deg: Annotated[Finite, Field(ge=0.1, le=30)] = 2.0
    longitude_step_deg: Annotated[Finite, Field(ge=0.1, le=30)] = 10.0
    max_evaluations: Annotated[int, Field(strict=True, ge=2, le=4096)] = 1024


class PointLatitudes(_StrictModel):
    latitudes: Annotated[list[Latitude], Field(max_length=32)] = Field(default_factory=list)
    angles: Angles = Field(default_factory=lambda: ["MC", "IC", "ASC", "DSC"])


class AspectLinesRequest(PointLatitudes):
    source: Annotated[ZodiacalAspectSource | PlacidianAspectSource | DatedAspectSource, Field(discriminator="kind")]
    aspects: Aspects = Field(default_factory=lambda: [60, 90, 120])
    sampling: LocusSampling | None = None


class MidpointLinesRequest(PointLatitudes):
    source: Annotated[LongitudeMidpointSource | DatedMidpointSource, Field(discriminator="kind")]
    pairs: Pairs
    sampling: LocusSampling | None = None


class AspectLocusEvaluation(_StrictModel):
    locus_index: int
    points: list[AspectAnglePoint]
    samples: AspectAngleSamples | None = None


class MidpointLocusEvaluation(_StrictModel):
    axis_index: int
    locus_index: int
    points: list[AspectAnglePoint]
    samples: ZodiacalMidpointAngleSamples | None = None


class AspectLinesResponse(_StrictModel):
    figure: AspectAngleLineSet
    evaluations: list[AspectLocusEvaluation]


class MidpointLinesResponse(_StrictModel):
    figure: ZodiacalMidpointLineSet
    evaluations: list[MidpointLocusEvaluation]


class GeodeticZodiac(_StrictModel):
    zodiac: Literal["tropical", "sidereal"] = "tropical"
    ayanamsa_deg: Finite | None = None
    ayanamsa_system: BodyName | None = None


class GeodeticPositionsSource(GeodeticZodiac):
    kind: Literal["positions"]
    positions: TropicalLongitudes
    source_frame: BodyName
    correction_regime: BodyName = "caller_declared_unspecified"
    jd_ut1: Finite | None = None
    jd_tt: Finite | None = None


class GeodeticEpochSource(GeodeticZodiac):
    kind: Literal["epoch"]
    jd_ut1: Finite
    bodies: Bodies
    error_policy: Literal["raise", "collect"] = "raise"


class GeodeticLinesRequest(PointLatitudes):
    source: Annotated[GeodeticPositionsSource | GeodeticEpochSource, Field(discriminator="kind")]
    obliquity: GeodeticObliquity


class GeodeticAspectLinesRequest(GeodeticLinesRequest):
    aspects: Aspects = Field(default_factory=lambda: [60, 90, 120])


class GeodeticMidpointLinesRequest(GeodeticLinesRequest):
    pairs: Pairs


class GeodeticLocusEvaluation(_StrictModel):
    axis_index: int | None = None
    locus_index: int
    latitude_intervals_deg: tuple[tuple[float, float], ...]
    points: list[GeodeticAnglePoint]


class GeodeticAspectLinesResponse(_StrictModel):
    figure: GeodeticAspectLineSet
    evaluations: list[GeodeticLocusEvaluation]


class GeodeticMidpointLinesResponse(_StrictModel):
    figure: GeodeticMidpointLineSet
    evaluations: list[GeodeticLocusEvaluation]


class MembershipQuery(_StrictModel):
    site: Site
    angle: Angle


class AspectMembershipQuery(MembershipQuery):
    signed_aspect_deg: SignedAspect


class MidpointMembershipQuery(MembershipQuery):
    endpoint: Literal["axis", "near", "far", "unoriented"] = "axis"


class BirthTimeWindow(_StrictModel):
    start_jd_ut1: Finite
    end_jd_ut1: Finite
    obliquity: GeodeticObliquity
    range_margin_deg: Annotated[Finite, Field(gt=0, le=0.05)] = 0.001


class BodyBirthTimeRequest(BirthTimeWindow):
    kind: Literal["body"]
    body: BodyName
    queries: Annotated[list[MembershipQuery], Field(max_length=32)] = Field(default_factory=list)


class AspectBirthTimeRequest(BirthTimeWindow):
    kind: Literal["aspect"]
    body: BodyName
    aspects: Aspects = Field(default_factory=lambda: [60, 90, 120])
    queries: Annotated[list[AspectMembershipQuery], Field(max_length=32)] = Field(default_factory=list)


class MidpointBirthTimeRequest(BirthTimeWindow):
    kind: Literal["midpoint"]
    pair: Pair
    queries: Annotated[list[MidpointMembershipQuery], Field(max_length=32)] = Field(default_factory=list)


BirthTimeRequest = Annotated[
    BodyBirthTimeRequest | AspectBirthTimeRequest | MidpointBirthTimeRequest,
    Field(discriminator="kind"),
]


class BirthTimeResponse(_StrictModel):
    kind: Literal["body", "aspect", "midpoint"]
    loci: GeodeticBirthTimeLoci | GeodeticAspectBirthTimeLoci | GeodeticMidpointBirthTimeLoci
    complete: bool
    membership: list[GeodeticBirthTimeMembership]


class MapSettings(_StrictModel):
    lat_step: Annotated[Finite, Field(ge=0.5, le=178)] = 2.0
    refraction: Annotated[bool, Field(strict=True)] = False


class NatalMapSite(_StrictModel):
    """One civil birth time and geographic site for a relationship map."""

    dt: datetime
    latitude: Latitude
    longitude: Longitude

    @field_validator("dt")
    @classmethod
    def _normalize_utc(cls, value: datetime) -> datetime:
        if value.utcoffset() is None:
            raise ValueError("dt must be timezone-aware")
        try:
            return value.astimezone(timezone.utc)
        except OverflowError as exc:
            raise ValueError("dt must be representable in UTC") from exc


class PhysicalMapChart(NatalMapSite):
    """One natal layer with an optional explicit body selection."""

    bodies: Bodies | None = None


class SynastryMapRequest(MapSettings):
    first: PhysicalMapChart
    second: PhysicalMapChart
    layer_ids: tuple[BodyName, BodyName] = ("A", "B")


class DavisonMapNatal(NatalMapSite):
    """Natal inputs used by the physical Davison chart construction."""

    time_unknown: StrictBool = False
    house_system: BodyName | None = None


class DavisonMapChart(_StrictModel):
    """A Davison map recipe and the settings applicable to its method."""

    first: DavisonMapNatal
    second: DavisonMapNatal
    method: Literal["midpoint_location", "uncorrected", "reference_place", "spherical_midpoint", "corrected"] = (
        "midpoint_location"
    )
    reference_latitude: Latitude | None = None
    reference_longitude: Longitude | None = None
    house_system: BodyName | None = None

    @model_validator(mode="after")
    def _reference_place(self) -> DavisonMapChart:
        coordinates = (self.reference_latitude, self.reference_longitude)
        if self.method == "reference_place":
            if None in coordinates:
                raise ValueError("reference_place requires reference_latitude and reference_longitude")
        elif coordinates != (None, None):
            raise ValueError("reference coordinates are only used by the reference_place method")
        return self


class DavisonMapRequest(MapSettings):
    chart: DavisonMapChart
    bodies: Bodies | None = None


class CompositeFrameRequest(_StrictModel):
    greenwich_sidereal_deg: Finite
    obliquity_deg: Obliquity


class SuppliedComposite(_StrictModel):
    planets: TropicalLongitudes
    nodes: Annotated[dict[BodyName, Finite], Field(max_length=12)] = Field(default_factory=dict)
    jd_mean: Finite


class CompositeMapNatal(NatalMapSite):
    """One position source, with an optional topocentric observer."""

    time_unknown: StrictBool = False
    bodies: list[BodyName] | None = None
    include_nodes: StrictBool = True
    observer_lat: Latitude | None = None
    observer_lon: Longitude | None = None
    observer_elev_m: Finite = 0.0
    house_system: BodyName | None = None

    @model_validator(mode="after")
    def _observer(self) -> CompositeMapNatal:
        if (self.observer_lat is None) != (self.observer_lon is None):
            raise ValueError("topocentric inputs require observer_lat and observer_lon together")
        if self.observer_lat is None and self.observer_elev_m != 0.0:
            raise ValueError("observer_elev_m requires a topocentric observer")
        return self


class CompositeMapChart(_StrictModel):
    """A calculated composite source for the symbolic map."""

    first: CompositeMapNatal
    second: CompositeMapNatal
    method: Literal["midpoint", "reference_place"] = "reference_place"
    reference_latitude: Latitude | None = None
    house_system: BodyName | None = None

    @model_validator(mode="after")
    def _house_settings(self) -> CompositeMapChart:
        if self.method == "midpoint" and any(value is not None for value in (
            self.reference_latitude, self.house_system, self.first.house_system, self.second.house_system,
        )):
            raise ValueError("reference latitude and house settings require the reference_place composite method")
        return self


class CompositeMapRequest(MapSettings):
    chart: CompositeMapChart | None = None
    supplied: SuppliedComposite | None = None
    frame: CompositeFrameRequest
    bodies: Bodies | None = None

    @model_validator(mode="after")
    def _one_composite_source(self) -> CompositeMapRequest:
        if (self.chart is None) == (self.supplied is None):
            raise ValueError("select one composite source, chart or supplied")
        return self


class PhysicalMapLayerResponse(_StrictModel):
    layer_id: str
    jd_ut1: float
    jd_tt: float
    latitude: float
    longitude: float
    lines: list[AstrocartographyLineResponse]


class SynastryMapResponse(MapSettings):
    layers: tuple[PhysicalMapLayerResponse, PhysicalMapLayerResponse]


class DavisonMapResponse(MapSettings):
    layer: PhysicalMapLayerResponse
    source_jd_utc: float
    construction_truth: DavisonComputationTruth | None


class CompositeNatalSource(_StrictModel):
    """Civil epoch, observer and actual coordinate origins of selected inputs."""

    jd_utc: float
    time_unknown: bool
    observer_lat: float | None
    observer_lon: float | None
    observer_elev_m: float | None
    body_origins: dict[str, Literal["geocentric", "topocentric"]]


class CompositeMapResponse(MapSettings):
    frame: CompositeAstrocartographyFrame
    jd_mean: float
    construction_truth: CompositeComputationTruth | None
    natal_sources: tuple[CompositeNatalSource, CompositeNatalSource] | None
    tropical_longitudes: dict[str, float]
    lines: list[AstrocartographyLineResponse]

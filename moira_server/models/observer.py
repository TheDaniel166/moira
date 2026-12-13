"""Typed inputs and results for the opt-in local observing products."""

from typing import Annotated, Literal

from pydantic import Field

from moira.heliacal import PhysicalVisibilityPhase

from .daily_panchanga import DailyPanchangaRequest, DailyPanchangaResponse
from .local_space import LocalSpacePositionResponse
from .phenomena import (
    GeneralVisibilityEventResponse,
    HeliacalPhasisResponse,
    LocalClearanceResponse,
    LocalCrossingContactResponse,
    LocalCrossingsRequest,
    LocalCrossingsResponse,
    LocalStationInput,
    LocalWeatherInput,
    LunarEclipseAnalysisModeValue,
    LunarEclipseLocalCircumstancesResponse,
    LunarEclipseSearchKind,
    LunarOccultationResponse,
    ParanResponse,
    PlanetHeliacalEventResponse,
    SolarEclipseLocalCircumstancesResponse,
    _LocalModel,
)
from .planetary_hours import PlanetaryHourResponse
from .visibility import (
    LunarCrescentDetailsResponse,
    PhysicalVisibilityEventResponse,
    PhysicalVisibilityPolicyRequest,
    VisibilityPolicyRequest,
)


class GeodeticStationLocation(_LocalModel):
    """Identify WGS 84 explicitly in the datum or reference frame."""

    latitude_deg: float
    longitude_deg: float
    latitude_kind: Literal["geodetic"]
    datum: str | None = None
    reference_frame: str | None = None
    coordinate_epoch: float | None = None
    ellipsoidal_height_m: float | None = None
    source: str | None = None


class ObserverFromGeodeticRequest(_LocalModel):
    location: GeodeticStationLocation
    instrument_offset_m: float = 0.0
    orthometric_height_m: float | None = None
    geoid_undulation_m: float | None = None
    geoid_source: str | None = None


class ObserverSiteResponse(_LocalModel):
    site: LocalStationInput
    eye_ellipsoidal_m: float | None
    eye_orthometric_m: float | None


class StationDirectionRequest(_LocalModel):
    site: LocalStationInput
    body: str = Field(min_length=1, max_length=128)
    jd_ut1: float


class StationRefractionRequest(_LocalModel):
    site: LocalStationInput
    altitude_deg: float = Field(ge=-90, le=90)
    weather: LocalWeatherInput


class StationRefractionResponse(_LocalModel):
    geometric_altitude_deg: float
    correction_deg: float
    minimum_geometric_altitude_deg: float | None
    status: Literal["disabled", "applied", "below_model_horizon", "outside_model_environment"]
    apparent_altitude_deg: float | None


class LocalInstantRequest(LocalCrossingsRequest):
    jd_ut1: float = Field(description="One instant within the search, including either endpoint.")


class LocalRiseSetResponse(_LocalModel):
    search: LocalCrossingsResponse
    rise: LocalCrossingContactResponse | None
    setting: LocalCrossingContactResponse | None
    status: Literal["unique", "ambiguous", "partial", "no_crossing", "unresolved"]


class ObservedLocalSpaceResponse(_LocalModel):
    position: LocalSpacePositionResponse | None
    observation: LocalClearanceResponse


class ObservedParansRequest(_LocalModel):
    """Distinct targets sharing the same UT1 day, site, weather and horizon."""

    requests: list[LocalCrossingsRequest] = Field(min_length=2, max_length=16)
    orb_minutes: float = Field(default=4.0, ge=0)


class ObservedParansResponse(_LocalModel):
    searches: tuple[LocalCrossingsResponse, ...]
    matches: tuple[ParanResponse, ...]
    status: Literal["resolved", "unresolved"]


class ObservedSolarDayRequest(_LocalModel):
    """Two consecutive UT1 days for the Sun with an optional conventional calendar."""

    observation: LocalCrossingsRequest
    conventional: DailyPanchangaRequest | None = None


class ObservedHoursResponse(_LocalModel):
    date_jd: float
    latitude: float
    longitude: float
    sunrise_jd: float
    sunset_jd: float
    hours: tuple[PlanetaryHourResponse, ...]


class ObservedSolarDayResponse(_LocalModel):
    search: LocalCrossingsResponse
    status: Literal["resolved", "ambiguous", "missing_entry", "missing_exit", "unresolved"]
    hours: ObservedHoursResponse | None
    conventional: DailyPanchangaResponse | None


class SolarContactSource(_LocalModel):
    type: Literal["solar_eclipse"]
    jd_start: float
    kind: Literal["any", "total", "annular", "partial", "central", "hybrid"] = "any"


class LunarContactSource(_LocalModel):
    type: Literal["lunar_eclipse"]
    jd_start: float
    kind: LunarEclipseSearchKind = "any"
    mode: LunarEclipseAnalysisModeValue = "native"


class OccultationContactSource(_LocalModel):
    """Search for nominal lunar occultations inside the observation interval."""

    type: Literal["lunar_occultation", "lunar_star_occultation"]
    target: str = Field(min_length=1, max_length=128)


ContactSource = Annotated[
    SolarContactSource | LunarContactSource | OccultationContactSource, Field(discriminator="type"),
]


class LocalContactReportRequest(_LocalModel):
    observation: LocalCrossingsRequest
    source: ContactSource


class ContactObservationResponse(_LocalModel):
    label: str
    point: LocalClearanceResponse


class ContactReportResponse(_LocalModel):
    original: (SolarEclipseLocalCircumstancesResponse | LunarEclipseLocalCircumstancesResponse
               | LunarOccultationResponse)
    observations: tuple[ContactObservationResponse, ...]


class LocalContactReportResponse(_LocalModel):
    request: LocalCrossingsRequest
    source: ContactSource
    status: Literal["reported", "no_event"]
    reports: tuple[ContactReportResponse, ...]


class CrescentWindowSource(_LocalModel):
    type: Literal["crescent"]
    jd_midnight: float
    period: Literal["morning", "evening"] = "evening"


class PhasisWindowSource(_LocalModel):
    type: Literal["phasis"]
    jd_ut: float
    window_days: float = Field(default=7, gt=0, le=30)


class _HeliacalSource(_LocalModel):
    kind: str = Field(min_length=1, max_length=64)
    jd_start: float
    search_days: int = Field(default=400, ge=1, le=400)


class VisibilityWindowSource(_HeliacalSource):
    type: Literal["visibility_event"]
    policy: VisibilityPolicyRequest | None = None


class PlanetWindowSource(_HeliacalSource):
    type: Literal["planet_heliacal"]


class PhysicalWindowSource(_LocalModel):
    type: Literal["physical_visibility"]
    phase: PhysicalVisibilityPhase = Field(strict=False)
    jd_start: float
    search_days: int = Field(default=400, ge=1, le=400)
    policy: PhysicalVisibilityPolicyRequest | None = None


WindowSource = Annotated[
    CrescentWindowSource | PhasisWindowSource | VisibilityWindowSource | PlanetWindowSource
    | PhysicalWindowSource,
    Field(discriminator="type"),
]


class LocalObservingWindowRequest(_LocalModel):
    observation: LocalCrossingsRequest
    source: WindowSource


class LocalObservingWindowResponse(_LocalModel):
    source: WindowSource
    requested_start_jd_ut1: float
    requested_end_jd_ut1: float
    status: Literal["reported", "no_event"]
    original: (LunarCrescentDetailsResponse | HeliacalPhasisResponse | GeneralVisibilityEventResponse
               | PlanetHeliacalEventResponse | PhysicalVisibilityEventResponse | None)
    search: LocalCrossingsResponse | None
    at_source_epochs: tuple[LocalClearanceResponse, ...]
    embedded_crescents: tuple[LunarCrescentDetailsResponse, ...]

"""Explicit station, local horizon and observing routes."""

from fastapi import APIRouter, Depends

from moira import Moira

from ..config import ServerConfig
from ..dependencies import get_config, get_engine
from ..models.common import ErrorEnvelope
from ..models.observer import (
    LocalContactReportRequest,
    LocalContactReportResponse,
    LocalInstantRequest,
    LocalObservingWindowRequest,
    LocalObservingWindowResponse,
    LocalRiseSetResponse,
    ObservedLocalSpaceResponse,
    ObservedParansRequest,
    ObservedParansResponse,
    ObservedSolarDayRequest,
    ObservedSolarDayResponse,
    ObserverFromGeodeticRequest,
    ObserverSiteResponse,
    StationDirectionRequest,
    StationRefractionRequest,
    StationRefractionResponse,
)
from ..models.phenomena import (
    LocalBoundaryInput,
    LocalClearanceResponse,
    LocalCrossingsRequest,
    LocalSkylineInput,
)
from ..models.positions import SkyPositionResponse
from ..serializers.observer import (
    serialize_apparent_skyline,
    serialize_clearance,
    serialize_contact_reports,
    serialize_local_rise_set,
    serialize_observed_local_space,
    serialize_observed_parans,
    serialize_observed_solar_day,
    serialize_observer_site,
    serialize_observing_window,
    serialize_station_refraction,
)
from ..serializers.positions import serialize_sky_position
from ..services.observer import (
    compute_contact_reports,
    compute_local_clearance,
    compute_observed_local_space,
    compute_observed_parans,
    compute_observed_solar_day,
    compute_observer_site,
    compute_observing_window,
    compute_station_direction,
    compute_station_refraction,
)
from ..services.observer_inputs import local_crossing_input, registered_skyline

router = APIRouter(prefix="/v1", tags=["observer"])


@router.post("/observer/from-geodetic", response_model=ObserverSiteResponse)
def observer_from_geodetic(request: ObserverFromGeodeticRequest, engine: Moira = Depends(get_engine)):
    """Convert explicit WGS 84 geodetic coordinates into a reusable site and report both eye heights."""
    return serialize_observer_site(compute_observer_site(engine, request))


@router.post("/observer/apparent-skyline", response_model=LocalBoundaryInput)
def register_apparent_skyline(request: LocalSkylineInput, engine: Moira = Depends(get_engine)):
    """Validate a survey and return a reusable apparent horizon without storing it."""
    return serialize_apparent_skyline(registered_skyline(engine, request, apparent=True))


@router.post("/observer/station-direction", response_model=SkyPositionResponse)
def station_direction_at(request: StationDirectionRequest, engine: Moira = Depends(get_engine)):
    """Return a solar system body’s airless topocentric direction and distance in kilometres."""
    return serialize_sky_position(compute_station_direction(engine, request))


@router.post("/observer/station-refraction", response_model=StationRefractionResponse)
def station_refraction(request: StationRefractionRequest, engine: Moira = Depends(get_engine)):
    """Apply station weather to a geometric altitude. Apparent altitude is null outside the model."""
    return serialize_station_refraction(compute_station_refraction(engine, request))


@router.post("/rise-set/local-clearance", response_model=LocalClearanceResponse)
def local_clearance_at(request: LocalInstantRequest, engine: Moira = Depends(get_engine)):
    """Evaluate the local crossing criterion at one UT1 instant, including either search endpoint."""
    return serialize_clearance(compute_local_clearance(engine, request))


@router.post("/rise-set/local", response_model=LocalRiseSetResponse)
def local_rise_set(request: LocalCrossingsRequest, engine: Moira = Depends(get_engine)):
    """Select a rise or set only where unique and return the complete local crossing search."""
    result = engine.local_rise_set(local_crossing_input(engine, request))
    return serialize_local_rise_set(request, result)


@router.post("/local-space/observed", response_model=ObservedLocalSpaceResponse)
def observed_local_space(request: LocalInstantRequest, engine: Moira = Depends(get_engine)):
    """Keep Local Space above-zero geometry separate from clearance of the selected skyline."""
    return serialize_observed_local_space(compute_observed_local_space(engine, request))


@router.post("/parans/observed", response_model=ObservedParansResponse)
def observed_parans(request: ObservedParansRequest, engine: Moira = Depends(get_engine)):
    """Match local horizon contacts and conventional meridians for a shared UT1 day."""
    return serialize_observed_parans(request, compute_observed_parans(engine, request))


@router.post("/planetary-hours/observed-solar-day", response_model=ObservedSolarDayResponse)
def observed_solar_day(request: ObservedSolarDayRequest, engine: Moira = Depends(get_engine)):
    """Use two UT1 days to resolve observed hours. Keep any conventional Panchanga separate."""
    result = compute_observed_solar_day(engine, request)
    return serialize_observed_solar_day(request.observation, result)


@router.post("/observer/contact-report", response_model=LocalContactReportResponse)
def local_contact_report(request: LocalContactReportRequest, engine: Moira = Depends(get_engine)):
    """Annotate greatest solar eclipse, lunar eclipse contacts or nominal occultations at source times."""
    return serialize_contact_reports(request, compute_contact_reports(engine, request))


@router.post(
    "/observer/observing-window", response_model=LocalObservingWindowResponse,
    responses={503: {"model": ErrorEnvelope, "description": "Physical visibility data pack unavailable."}},
)
def local_observing_window(
    request: LocalObservingWindowRequest, engine: Moira = Depends(get_engine),
    config: ServerConfig = Depends(get_config),
):
    """Report local line of sight alongside the source visibility event and its original assessment."""
    result = compute_observing_window(engine, request, config)
    return serialize_observing_window(request, result)

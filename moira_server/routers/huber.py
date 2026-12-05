"""Direct Huber chart construction and house-frame routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from moira import Moira
from moira.huber_rays import HuberSevenRays

from ..dependencies import get_engine
from ..models.huber import (
    HuberAgePointContactsRequest,
    HuberAgePointContactsResponse,
    HuberAgePointPositionResponse,
    HuberAgePointRequest,
    HuberAgePointResponse,
    HuberChartIntensityProfileRequest,
    HuberChartIntensityProfileResponse,
    HuberChartResponse,
    HuberClickHoroscopeRequest,
    HuberClickHoroscopeResponse,
    HuberDynamicCountingResponse,
    HuberDynamicIntensityRequest,
    HuberDynamicIntensityResponse,
    HuberDynamicQuadrantsResponse,
    HuberDynamicsRequest,
    HuberFamilyModelResponse,
    HuberHouseChartRequest,
    HuberHouseZonesRequest,
    HuberHouseZonesResponse,
    HuberIntensityAtRequest,
    HuberIntensityAtResponse,
    HuberIntegrationChartResponse,
    HuberLifeClockRequest,
    HuberLifeClockResponse,
    HuberLocalAgePointRequest,
    HuberLocalAgePointResponse,
    HuberLocalHoroscopeRequest,
    HuberLocalHoroscopeResponse,
    HuberMoonNodeChartRequest,
    HuberNatalGeometryRequest,
    HuberNodalAgePointRequest,
    HuberPartnerDynamicQuadrantsRequest,
    HuberPartnerDynamicQuadrantsResponse,
    HuberSevenRaysRequest,
    HuberTemperamentAgePointRequest,
)
from ..services.huber import (
    compute_huber_age_point,
    compute_huber_age_point_contacts,
    compute_huber_chart_intensity_profile,
    compute_huber_click_horoscope,
    compute_huber_dynamic_counting,
    compute_huber_dynamic_intensity,
    compute_huber_dynamic_quadrants,
    compute_huber_family_model,
    compute_huber_house_chart,
    compute_huber_house_zones,
    compute_huber_intensity_at,
    compute_huber_integration_chart,
    compute_huber_lifeclock,
    compute_huber_local_age_point,
    compute_huber_local_horoscope,
    compute_huber_moon_node_chart,
    compute_huber_nodal_age_point,
    compute_huber_partner_dynamic_quadrants,
    compute_huber_seven_rays,
    compute_huber_temperament_age_point,
)


router = APIRouter(prefix="/v1/huber", tags=["huber"])


@router.post("/integration-chart", response_model=HuberIntegrationChartResponse)
def huber_integration_chart_route(request: HuberNatalGeometryRequest) -> HuberIntegrationChartResponse:
    """Overlay the House and Moon Node charts and calculate the Integration aspects."""
    return HuberIntegrationChartResponse.model_validate(compute_huber_integration_chart(request))


@router.post("/family-model", response_model=HuberFamilyModelResponse)
def huber_family_model_route(request: HuberNatalGeometryRequest) -> HuberFamilyModelResponse:
    """Calculate the Huber Family Model from caller-supplied natal geometry."""
    return HuberFamilyModelResponse.model_validate(compute_huber_family_model(request))


@router.post("/partner-dynamic-quadrants", response_model=HuberPartnerDynamicQuadrantsResponse)
def huber_partner_dynamic_quadrants_route(
    request: HuberPartnerDynamicQuadrantsRequest,
) -> HuberPartnerDynamicQuadrantsResponse:
    """Compare two Koch charts on the same nine-phase scale."""
    return HuberPartnerDynamicQuadrantsResponse.model_validate(compute_huber_partner_dynamic_quadrants(request))


@router.post("/local-horoscope", response_model=HuberLocalHoroscopeResponse)
def huber_local_horoscope_route(
    request: HuberLocalHoroscopeRequest, engine: Moira = Depends(get_engine),
) -> HuberLocalHoroscopeResponse:
    """Place a geocentric natal Koch chart in the destination Koch frame."""
    return HuberLocalHoroscopeResponse.model_validate(compute_huber_local_horoscope(engine, request))


@router.post("/local-age-point", response_model=HuberLocalAgePointResponse)
def huber_local_age_point_route(
    request: HuberLocalAgePointRequest, engine: Moira = Depends(get_engine),
) -> HuberLocalAgePointResponse:
    """Compare Age Point positions and events in the natal and destination frames."""
    return HuberLocalAgePointResponse.model_validate(compute_huber_local_age_point(engine, request))


@router.post("/seven-rays", response_model=HuberSevenRays)
def huber_seven_rays_route(request: HuberSevenRaysRequest) -> HuberSevenRays:
    """Calculate the eight Huber rays from the natal angles and longitudes."""
    return compute_huber_seven_rays(request)


@router.post("/nodal-age-point", response_model=HuberAgePointPositionResponse)
def huber_nodal_age_point_route(request: HuberNodalAgePointRequest) -> HuberAgePointPositionResponse:
    """Calculate one Age Point position in the lunar-node house frame."""
    return HuberAgePointPositionResponse.model_validate(compute_huber_nodal_age_point(request))


@router.post("/temperament-age-point", response_model=HuberAgePointPositionResponse)
def huber_temperament_age_point_route(request: HuberTemperamentAgePointRequest) -> HuberAgePointPositionResponse:
    """Calculate one Age Point position on the Huber temperament spiral."""
    return HuberAgePointPositionResponse.model_validate(compute_huber_temperament_age_point(request))


@router.post("/lifeclock", response_model=HuberLifeClockResponse)
def huber_lifeclock_route(request: HuberLifeClockRequest) -> HuberLifeClockResponse:
    """Calculate exact natal, nodal and temperament Age Point events for a Koch frame."""
    return compute_huber_lifeclock(request)


@router.post("/house-chart", response_model=HuberChartResponse)
def huber_house_chart_route(request: HuberHouseChartRequest) -> HuberChartResponse:
    """Construct a Huber House Chart from a direct Koch frame and tropical positions."""
    return compute_huber_house_chart(request)


@router.post("/moon-node-chart", response_model=HuberChartResponse)
def huber_moon_node_chart_route(request: HuberMoonNodeChartRequest) -> HuberChartResponse:
    """Construct a Huber Moon Node Chart from a natal Ascendant and True North Node."""
    return compute_huber_moon_node_chart(request)


@router.post("/click-horoscope", response_model=HuberClickHoroscopeResponse)
def huber_click_horoscope_route(request: HuberClickHoroscopeRequest) -> HuberClickHoroscopeResponse:
    """Calculate the primary clicks between two aligned Huber chart layers."""
    return compute_huber_click_horoscope(request)


@router.post("/dynamic-intensity", response_model=HuberDynamicIntensityResponse)
def huber_dynamic_intensity_route(
    request: HuberDynamicIntensityRequest,
) -> HuberDynamicIntensityResponse:
    """Evaluate the Huber Dynamic Intensity Curve at a house fraction."""
    return compute_huber_dynamic_intensity(request)


@router.post("/dynamic-counting", response_model=HuberDynamicCountingResponse)
def huber_dynamic_counting_route(request: HuberDynamicsRequest) -> HuberDynamicCountingResponse:
    """Tally Huber sign and house scores and calculate their differences."""
    return compute_huber_dynamic_counting(request)


@router.post("/dynamic-quadrants", response_model=HuberDynamicQuadrantsResponse)
def huber_dynamic_quadrants_route(request: HuberDynamicsRequest) -> HuberDynamicQuadrantsResponse:
    """Overlay the four Huber dynamic quadrants to obtain the planetary sequence."""
    return compute_huber_dynamic_quadrants(request)


@router.post("/house-zones", response_model=HuberHouseZonesResponse)
def huber_house_zones_route(
    request: HuberHouseZonesRequest,
) -> HuberHouseZonesResponse:
    """Compute golden-section Huber zones for a caller-supplied house frame."""
    return compute_huber_house_zones(request)


@router.post("/age-point", response_model=HuberAgePointResponse)
def huber_age_point_route(
    request: HuberAgePointRequest,
) -> HuberAgePointResponse:
    """Compute Huber Age Point position over a caller-supplied house frame."""
    return compute_huber_age_point(request)


@router.post("/intensity-at", response_model=HuberIntensityAtResponse)
def huber_intensity_at_route(
    request: HuberIntensityAtRequest,
) -> HuberIntensityAtResponse:
    """Score a longitude against the Huber Dynamic Intensity Curve."""
    return compute_huber_intensity_at(request)


@router.post("/chart-intensity-profile", response_model=HuberChartIntensityProfileResponse)
def huber_chart_intensity_profile_route(
    request: HuberChartIntensityProfileRequest,
) -> HuberChartIntensityProfileResponse:
    """Score caller-supplied chart points against a direct Huber house frame."""
    return compute_huber_chart_intensity_profile(request)


@router.post("/age-point-contacts", response_model=HuberAgePointContactsResponse)
def huber_age_point_contacts_route(
    request: HuberAgePointContactsRequest,
) -> HuberAgePointContactsResponse:
    """Run a bounded Age Point contact scan over caller-supplied points."""
    return compute_huber_age_point_contacts(request)

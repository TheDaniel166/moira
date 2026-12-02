"""Direct Huber chart construction and house-frame routes."""

from __future__ import annotations

from fastapi import APIRouter

from ..models.huber import (
    HuberAgePointContactsRequest,
    HuberAgePointContactsResponse,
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
    HuberHouseChartRequest,
    HuberHouseZonesRequest,
    HuberHouseZonesResponse,
    HuberIntensityAtRequest,
    HuberIntensityAtResponse,
    HuberLifeClockRequest,
    HuberLifeClockResponse,
    HuberMoonNodeChartRequest,
)
from ..services.huber import (
    compute_huber_age_point,
    compute_huber_age_point_contacts,
    compute_huber_chart_intensity_profile,
    compute_huber_click_horoscope,
    compute_huber_dynamic_counting,
    compute_huber_dynamic_intensity,
    compute_huber_dynamic_quadrants,
    compute_huber_house_chart,
    compute_huber_house_zones,
    compute_huber_intensity_at,
    compute_huber_lifeclock,
    compute_huber_moon_node_chart,
)


router = APIRouter(prefix="/v1/huber", tags=["huber"])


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

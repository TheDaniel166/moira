"""Source-specific Kuta matching and KP chart routes."""
from fastapi import APIRouter, Depends

from moira import Moira
from moira.kp import kp_horary_cusp, kp_longitude, kp_profiles, kp_ruling_planets, kp_significators
from moira.kp_period import kp_period_interpretation
from moira.kuta import kuta_match, kuta_profiles

from ..dependencies import get_engine
from ..models.vedic_matching import (
    KPChartRequest, KPChartResponse, KPHoraryCuspRequest, KPHoraryCuspResponse,
    KPLongitudeRequest, KPLongitudeResponse, KPProfileResponse,
    KPSignificatorChartResponse, KPSignificatorsRequest, KPSignificatorsResponse,
    KPRulingPlanetsMomentRequest, KPRulingPlanetsMomentResponse, KPRulingPlanetsRequest, KPRulingPlanetsResponse,
    KPPeriodInterpretationMomentRequest, KPPeriodInterpretationMomentResponse,
    KPPeriodInterpretationRequest, KPPeriodInterpretationResponse,
    KutaProfileResponse, KutaRequest, KutaResponse,
)

kuta_router = APIRouter(prefix="/v1/kuta", tags=["kuta"])
kp_router = APIRouter(prefix="/v1/kp", tags=["kp"])


@kuta_router.get("/profiles", response_model=tuple[KutaProfileResponse, ...])
def kuta_profiles_route() -> tuple[KutaProfileResponse, ...]:
    """Discover the available Moon-matching lineages."""
    return tuple(KutaProfileResponse.model_validate(item, from_attributes=True) for item in kuta_profiles())


@kuta_router.post("/match", response_model=KutaResponse)
def kuta_match_route(request: KutaRequest) -> KutaResponse:
    """Match two sidereal Moon positions using an explicit source profile."""
    return KutaResponse.model_validate(kuta_match(**request.model_dump()), from_attributes=True)


@kp_router.get("/profiles", response_model=tuple[KPProfileResponse, ...])
def kp_profiles_route() -> tuple[KPProfileResponse, ...]:
    """Discover the available KP chart profile."""
    return tuple(KPProfileResponse.model_validate(item, from_attributes=True) for item in kp_profiles())


@kp_router.post("/longitude", response_model=KPLongitudeResponse)
def kp_longitude_route(request: KPLongitudeRequest) -> KPLongitudeResponse:
    """Classify a sidereal longitude by sign, star, sub and sub-sub."""
    return KPLongitudeResponse.model_validate(kp_longitude(**request.model_dump()), from_attributes=True)


@kp_router.post("/horary/cusp", response_model=KPHoraryCuspResponse)
def kp_horary_cusp_route(request: KPHoraryCuspRequest) -> KPHoraryCuspResponse:
    """Look up the numbered sidereal first cusp from Krishnamurti Reader VI."""
    return KPHoraryCuspResponse.model_validate(kp_horary_cusp(request.number), from_attributes=True)


@kp_router.post("/chart", response_model=KPChartResponse)
def kp_chart_route(request: KPChartRequest, engine: Moira = Depends(get_engine)) -> KPChartResponse:
    """Calculate the nine KP point chains and available ordered Placidus cusps."""
    result = engine.kp_chart_for_datetime(**request.model_dump())
    return KPChartResponse.model_validate(result, from_attributes=True)


@kp_router.post("/significators", response_model=KPSignificatorsResponse)
def kp_significators_route(request: KPSignificatorsRequest) -> KPSignificatorsResponse:
    """Rank house significators from supplied sidereal grahas and cusps."""

    result = kp_significators(**request.model_dump())
    return KPSignificatorsResponse.model_validate(result, from_attributes=True)


@kp_router.post("/chart/significators", response_model=KPSignificatorChartResponse)
def kp_chart_significators_route(
    request: KPChartRequest, engine: Moira = Depends(get_engine),
) -> KPSignificatorChartResponse:
    """Calculate the chart and rank significators through its Placidus cusps."""

    result = engine.kp_significators_for_datetime(**request.model_dump())
    return KPSignificatorChartResponse.model_validate(result, from_attributes=True)


@kp_router.post("/ruling-planets", response_model=KPRulingPlanetsResponse)
def kp_ruling_planets_route(request: KPRulingPlanetsRequest) -> KPRulingPlanetsResponse:
    """Resolve the five ruling roles from supplied sidereal angles and weekday."""

    result = kp_ruling_planets(**request.model_dump())
    return KPRulingPlanetsResponse.model_validate(result, from_attributes=True)


@kp_router.post("/chart/ruling-planets", response_model=KPRulingPlanetsMomentResponse)
def kp_chart_ruling_planets_route(
    request: KPRulingPlanetsMomentRequest, engine: Moira = Depends(get_engine),
) -> KPRulingPlanetsMomentResponse:
    """Compute the local sunrise weekday and the ruling planets at an instant."""

    result = engine.kp_ruling_planets_for_datetime(**request.model_dump())
    return KPRulingPlanetsMomentResponse.model_validate(result, from_attributes=True)


@kp_router.post("/period-interpretation", response_model=KPPeriodInterpretationResponse)
def kp_period_interpretation_route(request: KPPeriodInterpretationRequest) -> KPPeriodInterpretationResponse:
    """Interpret supplied period lords from natal sidereal longitudes."""

    result = kp_period_interpretation(**request.model_dump())
    return KPPeriodInterpretationResponse.model_validate(result, from_attributes=True)


@kp_router.post("/chart/period-interpretation", response_model=KPPeriodInterpretationMomentResponse)
def kp_chart_period_interpretation_route(
    request: KPPeriodInterpretationMomentRequest, engine: Moira = Depends(get_engine),
) -> KPPeriodInterpretationMomentResponse:
    """Annotate active Vimshottari periods with natal KP topic evidence."""

    result = engine.kp_period_interpretation_for_datetime(**request.model_dump())
    return KPPeriodInterpretationMomentResponse.model_validate(result, from_attributes=True)

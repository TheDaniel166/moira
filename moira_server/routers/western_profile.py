"""Western profile-bundle routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from moira import AbuMasharAnnualRevolution, Moira, abu_mashar_annual_revolution

from ..dependencies import get_engine
from ..models.western_profile import (
    AbuMasharAnnualRevolutionRequest,
    WesternChartProfileRequest,
    WesternChartProfileResponse,
)
from ..services.western_profile import compute_western_chart_profile


router = APIRouter(prefix="/v1/western", tags=["western-profile"])


@router.post("/chart-profile", response_model=WesternChartProfileResponse)
def western_chart_profile_route(
    request: WesternChartProfileRequest,
    engine: Moira = Depends(get_engine),
) -> WesternChartProfileResponse:
    return compute_western_chart_profile(engine, request)


@router.post("/annual-revolution", response_model=AbuMasharAnnualRevolution)
def abu_mashar_annual_revolution_route(request: AbuMasharAnnualRevolutionRequest) -> AbuMasharAnnualRevolution:
    """Compute Abū Maʿshar's annual testimony with the Almagest reconstruction."""
    return abu_mashar_annual_revolution(request.birth_jd_ut1, request.ordinal, request.latitude, request.longitude)


__all__ = ["router"]

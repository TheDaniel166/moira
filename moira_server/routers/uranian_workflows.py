"""Hamburg School chart construction, planetary pictures, and timing routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from moira import Moira
from moira.uranian_chart_profiles import UranianComparisonProfile, UranianDifferentiatedChartProfile
from moira.uranian_declination import UranianDeclinationArcSolutions
from moira.uranian_earth_year import UranianEarthYearActivation, UranianEarthYearLocalReturns
from moira.uranian_equations import UranianEquationSearch, UranianLongitudeEquationResult
from moira.uranian_houses import (
    UranianHouseAxis, UranianHouseFrame, UranianHousePicture, UranianHousePlacement, UranianHouseReflection,
)
from moira.uranian_lunar import UranianDailyLunarChart, UranianLunationProfection, UranianSynodicLunation
from moira.uranian_pictures import (
    UranianDiscoveredAxis, UranianPictureProfile, UranianSumDifferenceProfile,
)
from moira.uranian_progressive_year import UranianProgressiveYearChart
from moira.uranian_timing import (
    UranianActivationSearch, UranianForecastProfile, UranianPersonalDailyHoroscope,
)

from ..dependencies import get_engine
from ..models import uranian_workflows as models
from ..services import uranian_workflows as workflows


router = APIRouter()


@router.post("/sensitive-point")
def sensitive_point_route(request: models.UranianSensitivePointRequest) -> models.UranianSensitivePointResponse:
    """Build a Witte sensitive point from two added factors and one subtracted factor."""
    point = workflows.sensitive_point(request)
    return models.UranianSensitivePointResponse(point=point, longitude_deg=point.longitude_deg)


@router.post("/picture-profile")
def picture_profile_route(request: models.UranianPictureProfileRequest) -> UranianPictureProfile:
    """Find planetary pictures against a fixed Hamburg dial axis."""
    return workflows.picture_profile(request)


@router.post("/sum-difference-profile")
def sum_difference_profile_route(request: models.UranianSumDifferenceProfileRequest) -> UranianSumDifferenceProfile:
    """Find sums and ordered differences under the selected Aries or Earth reference."""
    return workflows.sum_difference_profile(request)


@router.post("/discover-axes")
def discover_axes_route(request: models.UranianDiscoverAxesRequest) -> tuple[UranianDiscoveredAxis, ...]:
    """Discover shared axes and retain repeated midpoint operands."""
    return workflows.discover_axes(request)


@router.post("/house-profile")
def house_profile_route(request: models.UranianHouseProfileRequest) -> models.UranianHouseProfileResponse:
    """Build the six Hamburg School house wheels from supplied longitudes."""
    return models.UranianHouseProfileResponse.model_validate(workflows.house_profile(request))


@router.post("/house-placements")
def house_placements_route(request: models.UranianHousePlacementsRequest) -> tuple[UranianHousePlacement, ...]:
    """Collect the occupants of the selected numbered house across all wheels."""
    return workflows.house_profile(request).placements_in_house(request.house)


@router.post("/house-reflections")
def house_reflections_route(request: models.UranianHouseReflectionsRequest) -> tuple[UranianHouseReflection, ...]:
    """Report Lefeldt's active-to-receiving house pairs, including self-pairs."""
    return workflows.house_profile(request).house_reflections(request.frame)


@router.post("/house-picture-profile")
def house_picture_profile_route(request: models.UranianHousePictureProfileRequest) -> UranianPictureProfile:
    """Find pictures from the occupants of a numbered house against a supplied axis."""
    return workflows.house_profile(request).picture_profile(
        request.house, request.axis_deg, dial_deg=request.dial_deg, orb_deg=request.orb_deg,
    )


@router.post("/discover-house-pictures")
def discover_house_pictures_route(request: models.UranianDiscoverHousePicturesRequest) -> tuple[UranianHousePicture, ...]:
    """Discover complete house pictures with original wheel placements."""
    return workflows.discover_house_pictures(request)


@router.post("/planet-house-frame")
def planet_house_frame_route(request: models.UranianPlanetHouseFrameRequest) -> UranianHouseFrame:
    """Use an established Hamburg wheel or build a factor-centered house frame."""
    return workflows.house_profile(request).planet_house_frame(request.planet)


@router.post("/cross-house-axes")
def cross_house_axes_route(request: models.UranianCrossHouseAxesRequest) -> tuple[UranianHouseAxis, ...]:
    """Search whole-chart terms around house-seeded axes with placement provenance."""
    return workflows.cross_house_axes(request)


@router.post("/earth-year-chart")
def earth_year_chart_route(
    request: models.UranianEarthYearChartRequest, engine: Moira = Depends(get_engine),
) -> models.UranianEarthYearChartResponse:
    """Cast the December Capricorn ingress chart for the named Earth Year."""
    return models.UranianEarthYearChartResponse.model_validate(engine.uranian_earth_year_chart(**request.model_dump()))


@router.post("/earth-year-activation")
def earth_year_activation_route(
    request: models.UranianEarthYearActivationRequest | models.UranianEarthYearGeometryActivationRequest,
    engine: Moira = Depends(get_engine),
) -> UranianEarthYearActivation:
    """Shift an annual chart at an event using ephemeris or supplied event positions."""
    return workflows.earth_year_activation(engine, request)


@router.post("/earth-year-local-returns")
def earth_year_local_returns_route(
    request: models.UranianEarthYearReturnsRequest, engine: Moira = Depends(get_engine),
) -> UranianEarthYearLocalReturns:
    """Find the local solar IC return and all lunar MC returns inside an Earth Year."""
    return workflows.earth_year_local_returns(engine, request)


@router.post("/progressive-year-horoscope")
def progressive_year_horoscope_route(
    request: models.UranianProgressiveYearRequest, engine: Moira = Depends(get_engine),
) -> UranianProgressiveYearChart:
    """Cast Witte's progressive year at the December ingress."""
    return engine.uranian_progressive_year_horoscope(**request.model_dump())


@router.post("/forecast-profile")
def forecast_profile_route(
    request: models.UranianForecastRequest, engine: Moira = Depends(get_engine),
) -> UranianForecastProfile:
    """Compute the natal, progressed, directed, and transiting forecast layers."""
    return workflows.forecast_profile(engine, request)


@router.post("/personal-daily-horoscope")
def personal_daily_horoscope_route(
    request: models.UranianPersonalDailyRequest, engine: Moira = Depends(get_engine),
) -> UranianPersonalDailyHoroscope:
    """Cast Witte's personal daily meridian horoscope at the birthplace."""
    return engine.uranian_personal_daily_horoscope(**request.model_dump())


@router.post("/activation-search")
def activation_search_route(
    request: models.UranianActivationSearchRequest, engine: Moira = Depends(get_engine),
) -> UranianActivationSearch:
    """Scan a fixed axis for exact passes and connected orb windows."""
    return workflows.activation_search(engine, request)


@router.post("/synodic-lunation")
def synodic_lunation_route(
    request: models.UranianSynodicLunationRequest, engine: Moira = Depends(get_engine),
) -> UranianSynodicLunation:
    """Find the requested cycle of the natal Sun–Moon elongation."""
    return engine.uranian_synodic_lunation(**request.model_dump())


@router.post("/lunation-profection")
def lunation_profection_route(
    request: models.UranianLunationProfectionRequest, engine: Moira = Depends(get_engine),
) -> UranianLunationProfection:
    """Project Witte's synodic cycle into the selected birthday year."""
    if not 0 <= request.target_jd_ut1 - request.natal_jd_ut1 <= models.MAX_LUNATION_ORDINAL * 366:
        raise ValueError("target must be within approximately 200 years after birth")
    return engine.uranian_lunation_profection(**request.model_dump())


@router.post("/daily-lunar-chart")
def daily_lunar_chart_route(
    request: models.UranianDailyLunarChartRequest, engine: Moira = Depends(get_engine),
) -> UranianDailyLunarChart:
    """Cast Witte's five daily lunar wheels and reciprocal solar projections."""
    return engine.uranian_daily_lunar_chart(**request.model_dump())


@router.post("/differentiated-chart")
def differentiated_chart_route(
    request: models.UranianDifferentiationRequest | models.UranianGeometryDifferentiationRequest,
    engine: Moira = Depends(get_engine),
) -> UranianDifferentiatedChartProfile:
    """Differentiate natal factors using dated or explicitly supplied geometry."""
    return workflows.differentiated_chart(engine, request)


@router.post("/comparison-profile")
def comparison_profile_route(
    request: models.UranianComparisonRequest | models.UranianGeometryComparisonRequest,
    engine: Moira = Depends(get_engine),
) -> UranianComparisonProfile:
    """Compare both radices using the reciprocal Capricorn-reference rotations."""
    return workflows.comparison_profile(engine, request)


@router.post("/solar-arc-declination-parallels")
def solar_arc_declination_route(
    request: models.UranianSolarArcDeclinationRequest | models.UranianGeometryDeclinationRequest,
    engine: Moira = Depends(get_engine),
) -> models.UranianSolarArcDeclinationResponse:
    """Calculate Witte's solar-arc declination contacts and exact signed witnesses."""
    return workflows.solar_arc_declination(engine, request)


@router.post("/solve-declination-arcs")
def solve_declination_arcs_route(
    request: models.UranianSolveDeclinationArcsRequest, engine: Moira = Depends(get_engine),
) -> UranianDeclinationArcSolutions:
    """Find both inverse arc branches when they exist for a signed declination."""
    return workflows.solve_declination_arcs(engine, request)


@router.post("/declination-pictures")
def declination_pictures_route(
    request: models.UranianDeclinationPictureRequest, engine: Moira = Depends(get_engine),
) -> models.UranianDeclinationPictureResponse:
    """Evaluate equations from supplied signed declinations or a solar-arc calculation."""
    return workflows.declination_picture(engine, request)


@router.post("/longitude-equation")
def longitude_equation_route(
    request: models.UranianEvaluateEquationRequest, engine: Moira = Depends(get_engine),
) -> UranianLongitudeEquationResult:
    """Evaluate a mixed-layer longitude equation at one supplied snapshot."""
    return workflows.evaluate_equation(engine, request)


@router.post("/equation-search")
def equation_search_route(
    request: models.UranianEquationSearchRequest, engine: Moira = Depends(get_engine),
) -> UranianEquationSearch:
    """Find exact mixed-layer passes and connected windows with scan coverage."""
    return workflows.equation_search(engine, request)


@router.post("/birth-time-rectification")
def birth_time_rectification_route(
    request: models.UranianRectificationRequest, engine: Moira = Depends(get_engine),
) -> models.UranianRectificationResponse:
    """Test selected Witte event equations against a bounded birth window."""
    return models.UranianRectificationResponse.model_validate(workflows.rectification(engine, request), from_attributes=True)


@router.post("/rectification-solar-estimate")
def rectification_solar_estimate_route(
    request: models.UranianRectificationSolarEstimateRequest,
) -> models.UranianRectificationSolarEstimateResponse:
    """Combine selected progressed-Sun and event-arc witnesses."""
    result = workflows.rectification_solar_estimate(request)
    return models.UranianRectificationSolarEstimateResponse.model_validate(result, from_attributes=True)

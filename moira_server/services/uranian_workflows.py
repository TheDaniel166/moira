"""Bind HTTP inputs to the Hamburg School engine's typed operands and results."""

from __future__ import annotations

from pydantic import BaseModel

from moira import Moira
from moira.uranian_chart_profiles import (
    UranianBirthChart, UranianComparisonProfile, UranianComparisonRadix, UranianDifferentiatedChartProfile,
)
from moira.uranian_declination import (
    UranianDeclinationArcSolutions, UranianDeclinationFactor, UranianSolarArcDeclinationProfile,
)
from moira.uranian_declination_pictures import (
    UranianDeclinationEquation, UranianDeclinationExpression, UranianDeclinationOperand, UranianDeclinationValue,
)
from moira.uranian_earth_year import UranianEarthYearActivation, UranianEarthYearLocalReturns
from moira.uranian_equations import (
    UranianEquationSearch, UranianLongitudeEquation, UranianLongitudeEquationResult, UranianLongitudeExpression,
)
from moira.uranian_houses import (
    UranianHouseAxis, UranianHousePicture, UranianHouseProfile, _house_factor_key, _named_pairs, uranian_house_profile,
)
from moira.uranian_pictures import (
    UranianAxisTerm, UranianDiscoveredAxis, UranianFactor, UranianLongitudeEvidence, UranianPictureProfile,
    UranianSensitivePoint, UranianSumDifferencePoint, UranianSumDifferenceProfile,
    uranian_discover_axes, uranian_picture_profile, uranian_sensitive_point, uranian_sum_difference_profile,
)
from moira.uranian_rectification import (
    UranianRectificationEquation, UranianRectificationOperand, UranianRectificationResult,
    UranianRectificationSolarEstimate, UranianRectificationSolarWitness, uranian_rectification_solar_estimate,
)
from moira.uranian_timing import UranianActivationSearch, UranianForecastProfile

from ..models import uranian_workflows as models


def _engine_options(request: BaseModel, *converted: str) -> dict:
    # Pydantic's dump serializes Fraction fields to strings even in Python mode.
    return {name: value for name, value in request if name not in converted}


def _factor(value: models.UranianFactorInput) -> UranianFactor:
    return UranianFactor(**dict(value))


def sensitive_point(request: models.UranianSensitivePointRequest) -> UranianSensitivePoint:
    return uranian_sensitive_point(_factor(request.first), _factor(request.second), _factor(request.subtract))


def picture_profile(request: models.UranianPictureProfileRequest) -> UranianPictureProfile:
    axis = _factor(request.axis) if isinstance(request.axis, models.UranianFactorInput) else request.axis
    return uranian_picture_profile(
        axis, map(_factor, request.factors), dial_deg=request.dial_deg, orb_deg=request.orb_deg,
        sensitive_points=map(sensitive_point, request.sensitive_points),
    )


def sum_difference_profile(request: models.UranianSumDifferenceProfileRequest) -> UranianSumDifferenceProfile:
    axis = request.axis
    if isinstance(axis, models.UranianSumDifferencePointInput):
        axis = UranianSumDifferencePoint(_factor(axis.first), _factor(axis.second), axis.kind, axis.reference_deg)
    elif isinstance(axis, models.UranianFactorInput):
        axis = _factor(axis)
    return uranian_sum_difference_profile(
        axis, map(_factor, request.factors), dial_deg=request.dial_deg, orb_deg=request.orb_deg,
        reference=request.reference, node_name=request.node_name,
    )


def discover_axes(request: models.UranianDiscoverAxesRequest) -> tuple[UranianDiscoveredAxis, ...]:
    pairs = None if request.pairs is None else ((_factor(first), _factor(second)) for first, second in request.pairs)
    return uranian_discover_axes(
        map(_factor, request.factors), pairs=pairs, dial_deg=request.dial_deg,
        orb_deg=request.orb_deg, min_terms=request.min_terms,
    )


def house_profile(request: models.UranianHouseProfileRequest) -> UranianHouseProfile:
    return uranian_house_profile(
        request.longitudes, obliquity_deg=request.obliquity_deg,
        node_name=request.node_name, meridian_method=request.meridian_method,
    )


def discover_house_pictures(request: models.UranianDiscoverHousePicturesRequest) -> tuple[UranianHousePicture, ...]:
    return house_profile(request).discover_pictures(
        request.house, pairs=request.pairs, dial_deg=request.dial_deg, orb_deg=request.orb_deg, min_terms=request.min_terms,
    )


def cross_house_axes(request: models.UranianCrossHouseAxesRequest) -> tuple[UranianHouseAxis, ...]:
    profile = house_profile(request)
    occupants = {_house_factor_key(row.factor): row for row in profile.placements_in_house(request.house)}
    chart = {_house_factor_key(row.factor): row for row in profile.frames[0].placements}
    seeds = None if request.seed_pairs is None else tuple(dict.fromkeys(
        _named_pairs(request.seed_pairs, occupants, f"in house {request.house}")
    ))
    pairs = None if request.pairs is None else tuple(dict.fromkeys(_named_pairs(request.pairs, chart, "in the chart")))
    seed_count = len(seeds) if seeds is not None else len(occupants) * (len(occupants) + 1) // 2
    pair_count = len(pairs) if pairs is not None else len(chart) * (len(chart) + 1) // 2
    if seed_count * pair_count > models.MAX_CROSS_HOUSE_COMPARISONS:
        raise ValueError(f"cross-house search exceeds {models.MAX_CROSS_HOUSE_COMPARISONS} seed/pair comparisons")
    return profile.search_cross_house_axes(
        request.house, seed_pairs=seeds, pairs=pairs, dial_deg=request.dial_deg, orb_deg=request.orb_deg,
    )


def earth_year_local_returns(engine: Moira, request: models.UranianEarthYearReturnsRequest) -> UranianEarthYearLocalReturns:
    chart = engine.uranian_earth_year_chart(**request.chart.model_dump())
    return engine.uranian_earth_year_local_returns(chart, factors=request.factors)


def earth_year_activation(
    engine: Moira, request: models.UranianEarthYearActivationRequest | models.UranianEarthYearGeometryActivationRequest,
) -> UranianEarthYearActivation:
    chart = engine.uranian_earth_year_chart(**request.chart.model_dump())
    if isinstance(request, models.UranianEarthYearGeometryActivationRequest):
        return engine.uranian_earth_year_activation_from_geometry(
            chart, request.target_jd_ut1, request.transit_sun_deg, transiting=map(_factor, request.transiting),
        )
    return engine.uranian_earth_year_activation(chart, request.target_jd_ut1, factors=request.factors)


def forecast_profile(engine: Moira, request: models.UranianForecastRequest) -> UranianForecastProfile:
    axis = _factor(request.axis) if isinstance(request.axis, models.UranianFactorInput) else request.axis
    return engine.uranian_forecast_profile(
        **_engine_options(request, "axis", "sensitive_points"), axis=axis,
        sensitive_points=map(sensitive_point, request.sensitive_points),
    )


def differentiated_chart(
    engine: Moira, request: models.UranianDifferentiationRequest | models.UranianGeometryDifferentiationRequest,
) -> UranianDifferentiatedChartProfile:
    if isinstance(request, models.UranianGeometryDifferentiationRequest):
        return engine.uranian_differentiation_from_geometry(
            map(_factor, request.natal), **_engine_options(request, "natal"),
        )
    return engine.uranian_differentiated_chart_profile(**request.model_dump())


def _comparison_radix(value: models.UranianComparisonRadixInput) -> UranianComparisonRadix:
    return UranianComparisonRadix(value.subject, tuple(map(_factor, value.factors)))


def comparison_profile(
    engine: Moira, request: models.UranianComparisonRequest | models.UranianGeometryComparisonRequest,
) -> UranianComparisonProfile:
    if isinstance(request, models.UranianGeometryComparisonRequest):
        return engine.uranian_comparison_from_geometry(
            _comparison_radix(request.first), _comparison_radix(request.second), transits=map(_factor, request.transits),
            aspect_degrees=request.aspect_degrees, orb_deg=request.orb_deg,
        )
    return engine.uranian_comparison_profile(
        UranianBirthChart(**request.first.model_dump()), UranianBirthChart(**request.second.model_dump()),
        **_engine_options(request, "first", "second"),
    )


def _solar_arc_declination(
    engine: Moira, request: models.UranianSolarArcDeclinationRequest | models.UranianGeometryDeclinationRequest,
) -> UranianSolarArcDeclinationProfile:
    if isinstance(request, models.UranianGeometryDeclinationRequest):
        return engine.uranian_declination_parallels_from_geometry(
            (UranianDeclinationFactor(**dict(factor)) for factor in request.factors),
            **_engine_options(request, "factors"),
        )
    return engine.uranian_solar_arc_declination_parallels(**dict(request))


def solar_arc_declination(
    engine: Moira, request: models.UranianSolarArcDeclinationRequest | models.UranianGeometryDeclinationRequest,
) -> models.UranianSolarArcDeclinationResponse:
    return models.UranianSolarArcDeclinationResponse.model_validate(_solar_arc_declination(engine, request))


def solve_declination_arcs(engine: Moira, request: models.UranianSolveDeclinationArcsRequest) -> UranianDeclinationArcSolutions:
    return engine.uranian_solve_declination_arcs(
        UranianDeclinationFactor(**dict(request.factor)),
        request.target_declination_deg, obliquity_deg=request.obliquity_deg,
    )


def _declination_operand(value: models.UranianDeclinationOperandInput) -> UranianDeclinationOperand:
    return UranianDeclinationOperand(**value.model_dump())


def _declination_expression(value: models.UranianDeclinationExpressionInput) -> UranianDeclinationExpression:
    return UranianDeclinationExpression(
        tuple(map(_declination_operand, value.add)), tuple(map(_declination_operand, value.subtract)), value.midpoint,
    )


def declination_picture(engine: Moira, request: models.UranianDeclinationPictureRequest) -> models.UranianDeclinationPictureResponse:
    if isinstance(request.values, tuple):
        values = tuple(
            UranianDeclinationValue(_declination_operand(row.operand), row.declination_deg) for row in request.values
        )
    else:
        values = _solar_arc_declination(engine, request.values)
    equations = (
        UranianDeclinationEquation(row.label, _declination_expression(row.left), _declination_expression(row.right))
        for row in request.equations
    )
    result = engine.uranian_declination_picture_profile(
        values, equations, latitude_deg=request.latitude_deg, orb_deg=request.orb_deg,
    )
    return models.UranianDeclinationPictureResponse.model_validate(result)


def _operand(value: models.UranianLongitudeOperandInput) -> UranianRectificationOperand:
    return UranianRectificationOperand(**value.model_dump())


def _expression(value: models.UranianLongitudeExpressionInput) -> UranianLongitudeExpression:
    return UranianLongitudeExpression(tuple(map(_operand, value.add)), tuple(map(_operand, value.subtract)), value.midpoint)


def _equation(value: models.UranianLongitudeEquationInput) -> UranianLongitudeEquation:
    return UranianLongitudeEquation(
        value.label, _expression(value.left), _expression(value.right) if value.right is not None else None,
        value.angle_deg, value.dial_deg, value.orb_deg,
    )


def evaluate_equation(engine: Moira, request: models.UranianEvaluateEquationRequest) -> UranianLongitudeEquationResult:
    return engine.uranian_evaluate_longitude_equation(_equation(request.equation), map(_factor, request.factors))


def equation_search(engine: Moira, request: models.UranianEquationSearchRequest) -> UranianEquationSearch:
    return engine.uranian_equation_search(
        _equation(request.equation), **request.model_dump(exclude={"equation"}),
    )


def activation_search(engine: Moira, request: models.UranianActivationSearchRequest) -> UranianActivationSearch:
    target = request.target
    if isinstance(target, models.UranianSensitivePointRequest):
        target = sensitive_point(target)
    elif isinstance(target, models.UranianAxisTermInput):
        target = UranianAxisTerm(
            tuple(map(_factor, target.factors)), UranianLongitudeEvidence(**target.geometry.model_dump()),
        )
    return engine.uranian_activation_search(target, **_engine_options(request, "target"))


def rectification(engine: Moira, request: models.UranianRectificationRequest) -> UranianRectificationResult:
    equations = tuple(
        UranianRectificationEquation(
            left=tuple(map(_operand, row.left)), right=tuple(map(_operand, row.right)),
            **_engine_options(row, "left", "right"),
        )
        for row in request.equations
    )
    return engine.uranian_birth_time_rectification(equations=equations, **request.model_dump(exclude={"equations"}))


def rectification_solar_estimate(request: models.UranianRectificationSolarEstimateRequest) -> UranianRectificationSolarEstimate:
    return uranian_rectification_solar_estimate(UranianRectificationSolarWitness(**dict(row)) for row in request.witnesses)

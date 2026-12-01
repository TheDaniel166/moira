"""Service helpers for Phase-9 Shadbala routes (P9-02)."""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace

from moira import Moira
from moira.constants import HouseSystem
from moira.shadbala_context import RAMAN_PROFILE, RamanStrengthInputs, ShadbalaContext
from moira.shadbala import (
    BhavaBalaResult,
    GrahaYuddha,
    ShadbalaChartProfile,
    ShadbalaConditionProfile,
    ShadbalaNetworkProfile,
    ShadbalaResult,
    ShadbalaPolicy,
    bhava_bala,
    shadbala,
    shadbala_chart_profile,
    shadbala_condition_profile,
    shadbala_network_profile,
    validate_shadbala_output,
)
from moira.spk_reader import use_reader_override

from ..models.shadbala import (
    RamanShadbalaFromInputsRequest,
    ShadbalaAppliedPolicyResponse, ShadbalaChartRequest, ShadbalaConditionChartRequest,
    ShadbalaResultResponse, ShadbalaChartProfileResponse, ShadbalaNetworkProfileResponse,
    ShadbalaConditionProfileResponse, BhavaBalaResultResponse, ShadbalaFullResponse,
)
from ..models._vedic_inputs import resolve_vedic_house_system
from ..serializers.shadbala import (
    serialize_bhava_bala_result, serialize_shadbala_chart_profile,
    serialize_shadbala_condition_profile, serialize_shadbala_full,
    serialize_shadbala_network_profile, serialize_shadbala_result,
    serialize_shadbala_hora,
)
from ._shared import require_aware_datetime


_SEVEN_PLANETS: tuple[str, ...] = (
    "Sun",
    "Moon",
    "Mars",
    "Mercury",
    "Jupiter",
    "Venus",
    "Saturn",
)


@dataclass(frozen=True, slots=True)
class _ShadbalaSupportTruth:
    result: ShadbalaResult
    wars: tuple[GrahaYuddha, ...]
    sidereal_longitudes: dict[str, float]
    houses: object
    policy_receipt: ShadbalaAppliedPolicyResponse


def _ayanamsa_from_request(request: ShadbalaChartRequest) -> str:
    if request.policy is not None:
        return request.policy.ayanamsa_system
    return request.ayanamsa_system


def _policy_receipt(
    result: ShadbalaResult, *,
    requested_ayanamsa: str, policy_ayanamsa: str | None,
    requested_house: str, resolved_house: str, effective_house: str,
) -> ShadbalaAppliedPolicyResponse:
    context = result.context
    raman_inputs = context.raman_inputs
    return ShadbalaAppliedPolicyResponse(
        requested_ayanamsa_system=requested_ayanamsa,
        policy_ayanamsa_system=policy_ayanamsa,
        applied_ayanamsa_system=result.ayanamsa_system,
        ayanamsa_precedence="policy" if policy_ayanamsa is not None else "request",
        requested_house_system=requested_house,
        resolved_house_system=resolved_house,
        effective_house_system=effective_house,
        polar_fallback_applied=effective_house != resolved_house,
        hora_lord=context.hora_lord,
        hora_status=context.hora_status,
        hora=serialize_shadbala_hora(context),
        hora_sunrise_jd=context.sunrise_jd if context.hora else None,
        saptavargaja_profile=result.saptavargaja_profile,
        calculation_profile=result.calculation_profile,
        raman_input_basis=raman_inputs.basis if raman_inputs else None,
        kala_components=(
            'raman_1996_apparent_time_kranti' if raman_inputs
            else 'raman_1996_apparent_time_actual_declination'
        ),
        amvh_convention=(
            'raman_ahargana_sunrise_hora' if raman_inputs
            else 'moira_ingress_year_month_jd_weekday_optional_hora'
        ),
    )


def _derive_shadbala_support_truth(
    engine: Moira,
    request: ShadbalaChartRequest,
) -> _ShadbalaSupportTruth:
    with use_reader_override(engine._reader_obj):
        require_aware_datetime(request.dt)

        ayanamsa_system = _ayanamsa_from_request(request)
        house_system = resolve_vedic_house_system(request.house_system)
        profile = request.policy.saptavargaja_profile if request.policy else 'raman_1996'
        policy = ShadbalaPolicy(
            ayanamsa_system, profile,
            hora_mode=request.policy.hora_mode if request.policy else 'explicit',
            hora_timezone=request.policy.hora_timezone if request.policy else None,
            calculation_profile=request.policy.calculation_profile if request.policy else 'moira',
        )
        raman = policy.calculation_profile == RAMAN_PROFILE
        if raman and "house_system" not in request.model_fields_set:
            house_system = HouseSystem.SRIPATI

        chart = engine.chart(
            request.dt,
            bodies=list(_SEVEN_PLANETS),
            include_nodes=False,
        )
        houses = engine.houses(
            request.dt,
            latitude=request.observer_lat,
            longitude=request.observer_lon,
            system=house_system,
        )
        result = engine.shadbala_for_chart(
            chart, houses, ayanamsa_system=ayanamsa_system, hora_lord=request.hora_lord,
            observer_latitude=request.observer_lat, observer_longitude=request.observer_lon,
            policy=policy,
        )
        try:
            validate_shadbala_output(result)
        except ValueError as exc:
            raise RuntimeError('internally inconsistent Shadbala result') from exc

        wars = result.war_resolution.pairs
        return _ShadbalaSupportTruth(
            result=result,
            wars=wars,
            sidereal_longitudes=dict(result.context.sidereal_longitudes),
            houses=houses,
            policy_receipt=_policy_receipt(
                result,
                requested_ayanamsa=request.ayanamsa_system,
                policy_ayanamsa=request.policy.ayanamsa_system if request.policy else None,
                requested_house=(
                    house_system if "house_system" not in request.model_fields_set
                    else request.house_system
                ),
                resolved_house=house_system, effective_house=houses.effective_system,
            ),
        )


def compute_shadbala_chart(
    engine: Moira,
    request: ShadbalaChartRequest,
) -> ShadbalaResult:
    with use_reader_override(engine._reader_obj):
        return _derive_shadbala_support_truth(engine, request).result


def compute_shadbala_chart_profile(
    engine: Moira,
    request: ShadbalaChartRequest,
) -> ShadbalaChartProfile:
    with use_reader_override(engine._reader_obj):
        return shadbala_chart_profile(_derive_shadbala_support_truth(engine, request).result)


def compute_shadbala_chart_network(
    engine: Moira,
    request: ShadbalaChartRequest,
) -> ShadbalaNetworkProfile:
    with use_reader_override(engine._reader_obj):
        support = _derive_shadbala_support_truth(engine, request)
        return shadbala_network_profile(support.result, support.wars)


def compute_shadbala_chart_condition(
    engine: Moira,
    request: ShadbalaConditionChartRequest,
) -> ShadbalaConditionProfile:
    with use_reader_override(engine._reader_obj):
        result = _derive_shadbala_support_truth(engine, request).result
        return shadbala_condition_profile(result.planets[request.planet])


def compute_bhava_bala_chart(
    engine: Moira,
    request: ShadbalaChartRequest,
) -> BhavaBalaResult:
    with use_reader_override(engine._reader_obj):
        support = _derive_shadbala_support_truth(engine, request)
        return bhava_bala(support.result, support.sidereal_longitudes, support.houses)


@dataclass(frozen=True, slots=True)
class ShadbalaFullTruth:
    """All four Shadbala surfaces from one support-truth derivation."""

    result: ShadbalaResult
    profile: ShadbalaChartProfile
    network: ShadbalaNetworkProfile
    bhava: BhavaBalaResult


def compute_shadbala_full(
    engine: Moira,
    request: ShadbalaChartRequest,
) -> ShadbalaFullTruth:
    """Derive support truth once; build chart, profile, network, and bhava
    from that single derivation so all four surfaces agree exactly."""
    with use_reader_override(engine._reader_obj):
        support = _derive_shadbala_support_truth(engine, request)
        return ShadbalaFullTruth(
            result=support.result,
            profile=shadbala_chart_profile(support.result),
            network=shadbala_network_profile(support.result, support.wars),
            bhava=bhava_bala(support.result, support.sidereal_longitudes, support.houses),
        )


def build_shadbala_chart_response(engine: Moira, request: ShadbalaChartRequest) -> ShadbalaResultResponse:
    with use_reader_override(engine._reader_obj):
        support = _derive_shadbala_support_truth(engine, request)
        return serialize_shadbala_result(support.result, policy_receipt=support.policy_receipt)


def build_shadbala_profile_response(engine: Moira, request: ShadbalaChartRequest) -> ShadbalaChartProfileResponse:
    with use_reader_override(engine._reader_obj):
        support = _derive_shadbala_support_truth(engine, request)
        return serialize_shadbala_chart_profile(
            shadbala_chart_profile(support.result), policy_receipt=support.policy_receipt,
        )


def build_shadbala_network_response(engine: Moira, request: ShadbalaChartRequest) -> ShadbalaNetworkProfileResponse:
    with use_reader_override(engine._reader_obj):
        support = _derive_shadbala_support_truth(engine, request)
        return serialize_shadbala_network_profile(
            shadbala_network_profile(support.result, support.wars), policy_receipt=support.policy_receipt,
        )


def build_shadbala_condition_response(engine: Moira, request: ShadbalaConditionChartRequest) -> ShadbalaConditionProfileResponse:
    with use_reader_override(engine._reader_obj):
        support = _derive_shadbala_support_truth(engine, request)
        return serialize_shadbala_condition_profile(
            shadbala_condition_profile(support.result.planets[request.planet]), policy_receipt=support.policy_receipt,
        )


def build_shadbala_bhava_response(engine: Moira, request: ShadbalaChartRequest) -> BhavaBalaResultResponse:
    with use_reader_override(engine._reader_obj):
        support = _derive_shadbala_support_truth(engine, request)
        return serialize_bhava_bala_result(
            bhava_bala(support.result, support.sidereal_longitudes, support.houses), policy_receipt=support.policy_receipt,
        )


def _serialize_full(support: _ShadbalaSupportTruth) -> ShadbalaFullResponse:
    return serialize_shadbala_full(
        support.result, shadbala_chart_profile(support.result),
        shadbala_network_profile(support.result, support.wars),
        bhava_bala(support.result, support.sidereal_longitudes, support.houses),
        policy_receipt=support.policy_receipt,
    )


def build_shadbala_full_response(engine: Moira, request: ShadbalaChartRequest) -> ShadbalaFullResponse:
    with use_reader_override(engine._reader_obj):
        return _serialize_full(_derive_shadbala_support_truth(engine, request))


def build_raman_shadbala_from_inputs(request: RamanShadbalaFromInputsRequest) -> ShadbalaFullResponse:
    """Transport the supplied Raman operands through canonical Shadbala."""
    inputs = RamanStrengthInputs(**request.raman_inputs.model_dump())
    abda, masa, vara = inputs.calendar_lords
    positions = {p: request.sidereal_longitudes[p] for p in _SEVEN_PLANETS}
    context = ShadbalaContext(
        jd=request.jd_ut1, ayanamsa_system=request.ayanamsa_system,
        sidereal_longitudes=tuple(positions.items()),
        declinations=tuple((p, request.kranti_declinations[p]) for p in _SEVEN_PLANETS),
        # The Raman profile calculates Chesta from raman_inputs during context selection.
        chesta_values=tuple((p, 0.0) for p in _SEVEN_PLANETS),
        local_apparent_day_fraction=request.local_apparent_day_fraction,
        sunrise_jd=request.sunrise_jd_ut1, sunset_jd=request.sunset_jd_ut1,
        next_sunrise_jd=request.next_sunrise_jd_ut1,
        abda_lord=abda, masa_lord=masa, vara_lord=vara, hora_lord=request.hora_lord,
        observer_longitude=request.observer_longitude,
        declination_frame="raman_kranti", mercury_nature=request.mercury_nature,
        vara_basis="raman_ahargana", raman_inputs=inputs,
    )
    houses = SimpleNamespace(
        asc=request.tropical_house_centers[0], house_centers=request.tropical_house_centers,
    )
    tithi = 1 + int(((positions["Moon"] - positions["Sun"]) % 360) // 12)
    result = shadbala(
        positions, dict.fromkeys(_SEVEN_PLANETS, 0.0), houses,
        request.jd_ut1, tithi, vara, context.is_day,
        ayanamsa_system=request.ayanamsa_system, hora_lord=request.hora_lord, context=context,
        policy=ShadbalaPolicy(
            request.ayanamsa_system, calculation_profile=RAMAN_PROFILE, hora_timezone=request.hora_timezone,
        ),
    )
    house_system = HouseSystem.SRIPATI
    receipt = _policy_receipt(
        result, requested_ayanamsa=request.ayanamsa_system, policy_ayanamsa=None,
        requested_house=house_system, resolved_house=house_system, effective_house=house_system,
    )
    return _serialize_full(_ShadbalaSupportTruth(
        result=result, wars=result.war_resolution.pairs, sidereal_longitudes=positions,
        houses=houses, policy_receipt=receipt,
    ))


__all__ = [
    "build_raman_shadbala_from_inputs",
    "build_shadbala_chart_response", "build_shadbala_profile_response",
    "build_shadbala_network_response", "build_shadbala_condition_response",
    "build_shadbala_bhava_response", "build_shadbala_full_response",
    "ShadbalaFullTruth",
    "compute_bhava_bala_chart",
    "compute_shadbala_chart",
    "compute_shadbala_chart_condition",
    "compute_shadbala_chart_network",
    "compute_shadbala_chart_profile",
    "compute_shadbala_full",
]

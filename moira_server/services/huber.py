"""Service layer for Huber chart construction and house-frame analysis."""

from __future__ import annotations

from dataclasses import asdict

from moira import Moira
from moira.chart import create_chart
from moira.constants import HouseSystem
from moira.houses import HouseCusps, HousePolicy, classify_house_system
from moira.huber import (
    AgePointPosition,
    ChartIntensityProfile,
    DynamicIntensity,
    HouseZoneProfile,
    PlanetIntensityScore,
    age_point,
    age_point_contacts,
    chart_intensity_profile,
    dynamic_intensity,
    house_zones,
    huber_house_chart,
    huber_moon_node_chart,
    intensity_at,
)
from moira.huber_clicks import huber_click_horoscope
from moira.huber_dynamics import (
    HuberPartnerDynamicQuadrants, huber_dynamic_counting, huber_dynamic_quadrants, huber_partner_dynamic_quadrants,
)
from moira.huber_family import HuberFamilyModel, huber_family_model
from moira.huber_integration import HuberIntegrationChart, huber_integration_chart
from moira.huber_local import HuberLocalAgePoint, HuberLocalHoroscope, huber_local_age_point, huber_local_horoscope
from moira.huber_rays import HuberSevenRays, huber_seven_rays
from moira.lifeclock import huber_lifeclock, huber_nodal_age_point, huber_temperament_age_point

from ..models.huber import (
    HuberAgePointContactResponse,
    HuberAgePointContactsRequest,
    HuberAgePointContactsResponse,
    HuberAgePointRequest,
    HuberAgePointResponse,
    HuberChartIntensityProfileRequest,
    HuberChartIntensityProfileResponse,
    HuberChartResponse,
    HuberClickHoroscopeRequest,
    HuberClickHoroscopeResponse,
    HuberDirectHouseFrameRequest,
    HuberDynamicCountingResponse,
    HuberDynamicIntensityRequest,
    HuberDynamicIntensityResponse,
    HuberDynamicQuadrantsResponse,
    HuberDynamicsRequest,
    HuberHouseChartRequest,
    HuberHouseFrameProvenanceResponse,
    HuberHouseFrameRequest,
    HuberHouseFrameResponse,
    HuberHouseZoneResponse,
    HuberHouseZonesRequest,
    HuberHouseZonesResponse,
    HuberIntensityAtRequest,
    HuberIntensityAtResponse,
    HuberLifeClockRequest,
    HuberLifeClockResponse,
    HuberLocalAgePointRequest,
    HuberLocalHoroscopeRequest,
    HuberMoonNodeChartRequest,
    HuberNatalGeometryRequest,
    HuberNodalAgePointRequest,
    HuberPartnerDynamicQuadrantsRequest,
    HuberPlanetIntensityScoreResponse,
    HuberProvenanceResponse,
    HuberScanBoundsResponse,
    HuberSevenRaysRequest,
    HuberTemperamentAgePointRequest,
)


def _house_cusps_from_direct_frame(frame: HuberDirectHouseFrameRequest) -> HouseCusps:
    effective_system = frame.effective_system or frame.system
    classification = classify_house_system(effective_system)
    return HouseCusps(
        system=frame.system,
        cusps=tuple(frame.cusps),
        asc=frame.asc,
        mc=frame.mc,
        armc=frame.armc,
        effective_system=effective_system,
        fallback=frame.fallback,
        fallback_reason=frame.fallback_reason,
        classification=classification,
    )


def _direct_frame(request: HuberHouseFrameRequest) -> HuberDirectHouseFrameRequest:
    return request.direct


def compute_huber_integration_chart(request: HuberNatalGeometryRequest) -> HuberIntegrationChart:
    return huber_integration_chart(_house_cusps_from_direct_frame(_direct_frame(request.house_frame)), request.points)


def compute_huber_family_model(request: HuberNatalGeometryRequest) -> HuberFamilyModel:
    return huber_family_model(_house_cusps_from_direct_frame(_direct_frame(request.house_frame)), request.points)


def compute_huber_partner_dynamic_quadrants(
    request: HuberPartnerDynamicQuadrantsRequest,
) -> HuberPartnerDynamicQuadrants:
    first, second = request.first, request.second
    return huber_partner_dynamic_quadrants(
        _house_cusps_from_direct_frame(_direct_frame(first.house_frame)), first.points,
        _house_cusps_from_direct_frame(_direct_frame(second.house_frame)), second.points,
    )


def compute_huber_local_horoscope(engine: Moira, request: HuberLocalHoroscopeRequest) -> HuberLocalHoroscope:
    natal = create_chart(
        request.natal_jd_ut1, request.natal_latitude_deg, request.natal_longitude_deg,
        house_system=HouseSystem.KOCH, policy=HousePolicy.strict(), reader=engine._reader,
    )
    return huber_local_horoscope(natal, request.latitude_deg, request.longitude_deg)


def compute_huber_local_age_point(engine: Moira, request: HuberLocalAgePointRequest) -> HuberLocalAgePoint:
    return huber_local_age_point(
        compute_huber_local_horoscope(engine, request), request.age_years,
        start_age=request.start_age, end_age=request.end_age, birth_date=request.birth_date,
    )


def compute_huber_seven_rays(request: HuberSevenRaysRequest) -> HuberSevenRays:
    return huber_seven_rays(request.natal_ascendant_deg, request.natal_midheaven_deg, request.points)


def compute_huber_nodal_age_point(request: HuberNodalAgePointRequest) -> AgePointPosition:
    return huber_nodal_age_point(request.age_years, request.true_north_node_deg)


def compute_huber_temperament_age_point(request: HuberTemperamentAgePointRequest) -> AgePointPosition:
    return huber_temperament_age_point(request.age_years, _house_cusps_from_direct_frame(_direct_frame(request.house_frame)))


def _house_frame_response(frame: HuberDirectHouseFrameRequest) -> HuberHouseFrameResponse:
    return HuberHouseFrameResponse(
        source="direct_cusps",
        cusps=list(frame.cusps),
        asc=frame.asc,
        mc=frame.mc,
        armc=frame.armc,
        system=frame.system,
        effective_system=frame.effective_system or frame.system,
        fallback=frame.fallback,
        fallback_reason=frame.fallback_reason,
    )


def _house_frame_provenance(
    frame: HuberDirectHouseFrameRequest,
) -> HuberHouseFrameProvenanceResponse:
    effective_system = frame.effective_system or frame.system
    is_koch = effective_system == HouseSystem.KOCH
    note = (
        "Caller supplied a Koch house frame; Huber transport did not derive cusps."
        if is_koch
        else "Caller supplied a non-Koch house frame; computation is allowed but not doctrinally complete Huber house fidelity."
    )
    return HuberHouseFrameProvenanceResponse(
        house_frame_source="caller_supplied",
        cusp_derivation_owner="caller_supplied",
        system=frame.system,
        requested_system=frame.system,
        effective_system=effective_system,
        fallback=frame.fallback,
        fallback_reason=frame.fallback_reason,
        is_koch_effective=is_koch,
        note=note,
    )


def _provenance(engine_entrypoint: str, stage_sequence: list[str]) -> HuberProvenanceResponse:
    return HuberProvenanceResponse(
        engine_entrypoint=engine_entrypoint,
        stage_sequence=stage_sequence,
    )


def _serialize_dynamic_intensity(
    value: DynamicIntensity,
    *,
    requested_fraction: float,
    engine_entrypoint: str,
    stage_sequence: list[str],
) -> HuberDynamicIntensityResponse:
    return HuberDynamicIntensityResponse(
        house=value.house,
        requested_fraction=requested_fraction,
        effective_fraction=value.fraction,
        intensity=value.intensity,
        zone=value.zone.value,
        curve_basis="piecewise_half_cosine_reconstruction",
        provenance=_provenance(engine_entrypoint, stage_sequence),
    )


def _serialize_zone(zone: HouseZoneProfile) -> HuberHouseZoneResponse:
    return HuberHouseZoneResponse(
        house=zone.house,
        cusp_longitude=zone.cusp_longitude,
        next_cusp_longitude=zone.next_cusp_longitude,
        house_size=zone.house_size,
        balance_point_longitude=zone.balance_point_longitude,
        low_point_longitude=zone.low_point_longitude,
        balance_point_fraction=zone.balance_point_fraction,
        low_point_fraction=zone.low_point_fraction,
    )


def _serialize_age_point(
    value: AgePointPosition,
    *,
    frame: HuberDirectHouseFrameRequest,
) -> HuberAgePointResponse:
    return HuberAgePointResponse(
        age_years=value.age_years,
        cycle=value.cycle,
        house=value.house,
        fraction_through_house=value.fraction_through_house,
        longitude=value.longitude,
        zone=value.zone.value,
        years_into_house=value.years_into_house,
        intensity=value.intensity,
        house_frame_provenance=_house_frame_provenance(frame),
        provenance=_provenance(
            "age_point",
            [
                "input_validation",
                "direct_house_frame_binding",
                "age_point_engine_computation",
                "age_point_response_serialization",
            ],
        ),
    )


def _serialize_score(score: PlanetIntensityScore) -> HuberPlanetIntensityScoreResponse:
    return HuberPlanetIntensityScoreResponse(
        name=score.name,
        longitude=score.longitude,
        house=score.house,
        fraction=score.fraction,
        intensity=score.intensity,
        zone=score.zone.value,
        near_cusp=score.near_cusp,
        near_low_point=score.near_low_point,
    )


def compute_huber_dynamic_intensity(
    request: HuberDynamicIntensityRequest,
) -> HuberDynamicIntensityResponse:
    value = dynamic_intensity(request.house, request.fraction)
    return _serialize_dynamic_intensity(
        value,
        requested_fraction=request.fraction,
        engine_entrypoint="dynamic_intensity",
        stage_sequence=[
            "input_validation",
            "dynamic_intensity_engine_computation",
            "dynamic_intensity_response_serialization",
        ],
    )


def compute_huber_house_zones(request: HuberHouseZonesRequest) -> HuberHouseZonesResponse:
    frame = _direct_frame(request.house_frame)
    cusps = _house_cusps_from_direct_frame(frame)
    zones = house_zones(cusps)
    return HuberHouseZonesResponse(
        zones=[_serialize_zone(zone) for zone in zones],
        house_frame=_house_frame_response(frame),
        house_frame_provenance=_house_frame_provenance(frame),
        huber_doctrine="Koch houses are preferred by Huber doctrine; direct cusp derivation is caller-owned.",
        provenance=_provenance(
            "house_zones",
            [
                "input_validation",
                "direct_house_frame_binding",
                "house_zone_engine_computation",
                "house_zone_response_serialization",
            ],
        ),
    )


def compute_huber_house_chart(request: HuberHouseChartRequest) -> HuberChartResponse:
    frame = _direct_frame(request.house_frame)
    cusps = _house_cusps_from_direct_frame(frame)
    chart = huber_house_chart(cusps, request.points)
    return HuberChartResponse(
        **asdict(chart), house_frame_provenance=_house_frame_provenance(frame),
    )


def compute_huber_moon_node_chart(request: HuberMoonNodeChartRequest) -> HuberChartResponse:
    chart = huber_moon_node_chart(
        request.natal_ascendant_deg, request.true_north_node_deg, request.points,
    )
    return HuberChartResponse.model_validate(asdict(chart))


def compute_huber_click_horoscope(request: HuberClickHoroscopeRequest) -> HuberClickHoroscopeResponse:
    first_frame = _direct_frame(request.first.house_frame)
    second_frame = _direct_frame(request.second.house_frame) if request.second is not None else None
    result = huber_click_horoscope(
        _house_cusps_from_direct_frame(first_frame), request.first.points,
        _house_cusps_from_direct_frame(second_frame) if second_frame is not None else None,
        request.second.points if request.second is not None else None,
        mode=request.mode,
    )
    return HuberClickHoroscopeResponse(
        **asdict(result),
        first_house_frame_provenance=_house_frame_provenance(first_frame),
        second_house_frame_provenance=_house_frame_provenance(second_frame) if second_frame is not None else None,
    )


def compute_huber_lifeclock(request: HuberLifeClockRequest) -> HuberLifeClockResponse:
    frame = _direct_frame(request.house_frame)
    result = huber_lifeclock(
        _house_cusps_from_direct_frame(frame), request.points,
        start_age=request.start_age, end_age=request.end_age,
        age_years=request.age_years, birth_date=request.birth_date,
    )
    return HuberLifeClockResponse(
        **asdict(result), house_frame_provenance=_house_frame_provenance(frame),
    )


def compute_huber_dynamic_counting(request: HuberDynamicsRequest) -> HuberDynamicCountingResponse:
    frame = _direct_frame(request.house_frame)
    result = huber_dynamic_counting(_house_cusps_from_direct_frame(frame), request.points)
    return HuberDynamicCountingResponse(
        **asdict(result), house_frame_provenance=_house_frame_provenance(frame),
    )


def compute_huber_dynamic_quadrants(request: HuberDynamicsRequest) -> HuberDynamicQuadrantsResponse:
    frame = _direct_frame(request.house_frame)
    result = huber_dynamic_quadrants(_house_cusps_from_direct_frame(frame), request.points)
    return HuberDynamicQuadrantsResponse(
        **asdict(result), house_frame_provenance=_house_frame_provenance(frame),
    )


def compute_huber_age_point(request: HuberAgePointRequest) -> HuberAgePointResponse:
    frame = _direct_frame(request.house_frame)
    cusps = _house_cusps_from_direct_frame(frame)
    return _serialize_age_point(
        age_point(
            request.age_years,
            cusps,
            include_intensity=request.include_intensity,
        ),
        frame=frame,
    )


def compute_huber_intensity_at(request: HuberIntensityAtRequest) -> HuberIntensityAtResponse:
    frame = _direct_frame(request.house_frame)
    cusps = _house_cusps_from_direct_frame(frame)
    value = intensity_at(request.longitude, cusps)
    return HuberIntensityAtResponse(
        longitude=request.longitude,
        house=value.house,
        fraction=value.fraction,
        intensity=value.intensity,
        zone=value.zone.value,
        house_frame_provenance=_house_frame_provenance(frame),
        provenance=_provenance(
            "intensity_at",
            [
                "input_validation",
                "direct_house_frame_binding",
                "intensity_at_engine_computation",
                "intensity_at_response_serialization",
            ],
        ),
    )


def compute_huber_chart_intensity_profile(
    request: HuberChartIntensityProfileRequest,
) -> HuberChartIntensityProfileResponse:
    frame = _direct_frame(request.house_frame)
    cusps = _house_cusps_from_direct_frame(frame)
    profile: ChartIntensityProfile = chart_intensity_profile(request.points, cusps)
    return HuberChartIntensityProfileResponse(
        scores=[_serialize_score(score) for score in profile.scores],
        high_intensity=[_serialize_score(score) for score in profile.high_intensity],
        low_intensity=[_serialize_score(score) for score in profile.low_intensity],
        mean_intensity=profile.mean_intensity,
        point_count=len(profile.scores),
        house_frame_provenance=_house_frame_provenance(frame),
        provenance=_provenance(
            "chart_intensity_profile",
            [
                "input_validation",
                "direct_house_frame_binding",
                "point_map_validation",
                "chart_intensity_profile_engine_computation",
                "chart_intensity_profile_response_serialization",
            ],
        ),
    )


def compute_huber_age_point_contacts(
    request: HuberAgePointContactsRequest,
) -> HuberAgePointContactsResponse:
    frame = _direct_frame(request.house_frame)
    cusps = _house_cusps_from_direct_frame(frame)
    contacts = age_point_contacts(
        cusps,
        request.points,
        orb=request.orb,
        start_age=request.start_age,
        end_age=request.end_age,
        step_years=request.step_years,
    )
    return HuberAgePointContactsResponse(
        contacts=[
            HuberAgePointContactResponse(
                age_years=age,
                point_name=point_name,
                separation_degrees=separation,
            )
            for age, point_name, separation in contacts
        ],
        orb=request.orb,
        start_age=request.start_age,
        end_age=request.end_age,
        step_years=request.step_years,
        scan_bounds=HuberScanBoundsResponse(point_count=len(request.points)),
        house_frame_provenance=_house_frame_provenance(frame),
        provenance=_provenance(
            "age_point_contacts",
            [
                "input_validation",
                "direct_house_frame_binding",
                "point_map_validation",
                "contact_scan_bounds_validation",
                "age_point_contacts_engine_computation",
                "age_point_contacts_response_serialization",
            ],
        ),
    )

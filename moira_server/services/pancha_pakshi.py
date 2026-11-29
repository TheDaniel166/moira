"""Source-scoped Pancha Pakshi transport orchestration."""

from __future__ import annotations

from fractions import Fraction

from moira import Moira
from moira.pancha_pakshi import (
    PanchaPakshiSarasvatiNominalSchedule,
    PanchaPakshiSarasvatiScheduleSookshmaSelection,
    PanchaPakshiSookshmaSelectorPolicyId,
    PanchaPakshiSookshmaTimingPolicyId,
    available_pancha_pakshi_profiles,
    pancha_pakshi_directed_relationship,
    pancha_pakshi_first_eat_bird_mapping,
    pancha_pakshi_identity_from_initial_vowel,
    pancha_pakshi_nakshatra_bird_mapping,
    PanchaPakshiAdhikaraBirdMapping,
    pancha_pakshi_adhikara_bird_mapping,
    pancha_pakshi_padu_bird_mapping,
    pancha_pakshi_profile_info,
    pancha_pakshi_schedule,
    pancha_pakshi_sarasvati_nominal_schedule,
    pancha_pakshi_sarasvati_schedule_sookshma_selection,
    pancha_pakshi_schedule_sookshma_temporal_selection,
    pancha_pakshi_sookshma_temporal_selection,
    pancha_pakshi_sookshma_bird_selection,
    PanchaPakshiSookshmaBirdSelection,
    pancha_pakshi_uromarisi_constitution_status,
)

from ..models.pancha_pakshi import (
    PanchaPakshiAksaraIdentityRequest,
    PanchaPakshiAstronomicalPakshaRequest,
    PanchaPakshiCivilTimeSookshmaSelectionRequest,
    PanchaPakshiDirectedRelationshipRequest,
    PanchaPakshiFixedClockCurrentCellRequest,
    PanchaPakshiFixedClockMaterializationRequest,
    PanchaPakshiFirstEatBirdMappingRequest,
    PanchaPakshiLocalSolarContextRequest,
    PanchaPakshiNakshatraBirdMappingRequest,
    PanchaPakshiNatalMoonIdentityRequest,
    PanchaPakshiNominalScheduleRequest,
    PanchaPakshiSarasvatiNominalScheduleRequest,
    PanchaPakshiSarasvatiScheduleSookshmaSelectionRequest,
    PanchaPakshiAdhikaraBirdMappingRequest,
    PanchaPakshiPaduBirdMappingRequest,
    PanchaPakshiProfilesResponse,
    PanchaPakshiSolarProportionalCurrentCellRequest,
    PanchaPakshiSolarProportionalMaterializationRequest,
    PanchaPakshiScheduleSookshmaSelectionRequest,
    PanchaPakshiSookshmaSelectionRequest,
    PanchaPakshiSookshmaBirdSelectionRequest,
)
from ..serializers.pancha_pakshi import serialize_profile_descriptor


def list_pancha_pakshi_profiles() -> PanchaPakshiProfilesResponse:
    profiles = available_pancha_pakshi_profiles()
    return PanchaPakshiProfilesResponse(
        profiles=[serialize_profile_descriptor(profile) for profile in profiles],
        total=len(profiles),
    )


def pancha_pakshi_profile(profile_id: str):
    return pancha_pakshi_profile_info(profile_id)


def uromarisi_constitution_status():
    """Return only the admitted immutable SCP governance status."""

    return pancha_pakshi_uromarisi_constitution_status()


def compute_aksara_identity(request: PanchaPakshiAksaraIdentityRequest):
    return pancha_pakshi_identity_from_initial_vowel(
        request.profile_id,
        request.initial_vowel,
    )


def compute_nominal_schedule(request: PanchaPakshiNominalScheduleRequest):
    return pancha_pakshi_schedule(
        request.profile_id,
        paksha=request.paksha,
        half=request.half,
        weekday=request.weekday,
    )


def compute_sarasvati_nominal_schedule(
    request: PanchaPakshiSarasvatiNominalScheduleRequest,
) -> PanchaPakshiSarasvatiNominalSchedule:
    return pancha_pakshi_sarasvati_nominal_schedule(
        request.profile_id,
        profile_paksha=request.profile_paksha,
        half=request.half,
        weekday=request.weekday,
    )


def compute_first_eat_bird_mapping(
    request: PanchaPakshiFirstEatBirdMappingRequest,
):
    """Return one pure source-generator first-samam Eat-bird lookup."""

    return pancha_pakshi_first_eat_bird_mapping(
        request.profile_id,
        profile_paksha=request.profile_paksha,
        half=request.half,
        weekday=request.weekday,
    )


def compute_padu_bird_mapping(request: PanchaPakshiPaduBirdMappingRequest):
    """Return one pure Paksha-and-weekday source-table lookup."""

    return pancha_pakshi_padu_bird_mapping(
        request.profile_id,
        profile_paksha=request.profile_paksha,
        weekday=request.weekday,
    )


def compute_adhikara_bird_mapping(
    request: PanchaPakshiAdhikaraBirdMappingRequest,
) -> PanchaPakshiAdhikaraBirdMapping:
    """Return one authority bird using the named edition and explicit inputs."""

    return pancha_pakshi_adhikara_bird_mapping(
        request.profile_id,
        profile_paksha=request.profile_paksha,
        half=request.half,
        weekday=request.weekday,
    )


def compute_nakshatra_bird_mapping(
    request: PanchaPakshiNakshatraBirdMappingRequest,
):
    """Return one source-table cell without natal-Moon composition."""

    return pancha_pakshi_nakshatra_bird_mapping(
        request.profile_id,
        profile_paksha=request.profile_paksha,
        nakshatra_index=request.nakshatra_index,
    )


def compute_sookshma_temporal_selection(
    request: PanchaPakshiSookshmaSelectionRequest,
):
    """Select one exact interval without clock, astronomy, or outcomes."""

    return pancha_pakshi_sookshma_temporal_selection(
        request.profile_id,
        policy_id=PanchaPakshiSookshmaSelectorPolicyId(request.policy_id),
        parent_activity=request.parent_activity,
        elapsed_nazhigai=Fraction(
            request.elapsed_nazhigai.numerator,
            request.elapsed_nazhigai.denominator,
        ),
    )


def compute_sookshma_bird_selection(
    request: PanchaPakshiSookshmaBirdSelectionRequest,
) -> PanchaPakshiSookshmaBirdSelection:
    """Resolve one explicit Sarasvati Mahal subject and timing offset."""

    return pancha_pakshi_sookshma_bird_selection(
        request.profile_id,
        policy_id=PanchaPakshiSookshmaSelectorPolicyId(request.policy_id),
        subject_bird=request.subject_bird,
        parent_activity=request.parent_activity,
        elapsed_nazhigai=Fraction(
            request.elapsed_nazhigai.numerator, request.elapsed_nazhigai.denominator
        ),
    )


def compute_sarasvati_schedule_sookshma_selection(
    request: PanchaPakshiSarasvatiScheduleSookshmaSelectionRequest,
) -> PanchaPakshiSarasvatiScheduleSookshmaSelection:
    return pancha_pakshi_sarasvati_schedule_sookshma_selection(
        request.schedule_profile_id,
        request.selector_profile_id,
        profile_paksha=request.profile_paksha,
        half=request.half,
        weekday=request.weekday,
        samam_index=request.samam_index,
        subject_bird=request.subject_bird,
        elapsed_nazhigai=Fraction(
            request.elapsed_nazhigai.numerator, request.elapsed_nazhigai.denominator
        ),
    )


def compute_schedule_sookshma_temporal_selection(
    request: PanchaPakshiScheduleSookshmaSelectionRequest,
):
    """Compose explicit schedule axes without routing a clock or outcomes."""

    return pancha_pakshi_schedule_sookshma_temporal_selection(
        request.schedule_profile_id,
        request.selector_profile_id,
        profile_paksha=request.profile_paksha,
        half=request.half,
        weekday=request.weekday,
        samam_index=request.samam_index,
        subject_bird=request.subject_bird,
        selector_policy_id=PanchaPakshiSookshmaSelectorPolicyId(
            request.selector_policy_id
        ),
        elapsed_nazhigai=Fraction(
            request.elapsed_nazhigai.numerator,
            request.elapsed_nazhigai.denominator,
        ),
    )


def compute_civil_time_sookshma_selection(
    engine: Moira,
    request: PanchaPakshiCivilTimeSookshmaSelectionRequest,
):
    """Route civil time through one named materialization and selector."""

    return engine.pancha_pakshi_civil_time_sookshma_selection(
        request.schedule_profile_id,
        request.selector_profile_id,
        request.dt,
        request.latitude,
        request.longitude,
        profile_paksha=request.profile_paksha,
        subject_bird=request.subject_bird,
        timing_policy_id=PanchaPakshiSookshmaTimingPolicyId(
            request.timing_policy_id
        ),
        selector_policy_id=PanchaPakshiSookshmaSelectorPolicyId(
            request.selector_policy_id
        ),
    )


def compute_astronomical_paksha(
    engine: Moira,
    request: PanchaPakshiAstronomicalPakshaRequest,
):
    """Delegate the sole admitted lunar-paksha policy through the facade."""

    return engine.pancha_pakshi_astronomical_paksha(
        request.profile_id,
        request.dt,
    )


def compute_natal_moon_identity(
    engine: Moira,
    request: PanchaPakshiNatalMoonIdentityRequest,
):
    """Delegate the fixed modern natal-Moon composition through the facade."""

    return engine.pancha_pakshi_natal_moon_identity(
        request.profile_id,
        request.dt,
    )


def compute_local_solar_context(
    engine: Moira,
    request: PanchaPakshiLocalSolarContextRequest,
):
    """Delegate UTC normalization and UT1 routing through the public facade."""

    return engine.pancha_pakshi_local_solar_context(
        request.profile_id,
        request.dt,
        request.latitude,
        request.longitude,
        paksha=request.paksha,
    )


def compute_fixed_clock_materialization(
    engine: Moira,
    request: PanchaPakshiFixedClockMaterializationRequest,
):
    """Delegate fixed-clock materialization through the public facade."""

    return engine.pancha_pakshi_fixed_clock_materialization(
        request.profile_id,
        request.dt,
        request.latitude,
        request.longitude,
        paksha=request.paksha,
    )


def compute_fixed_clock_current_cell(
    engine: Moira,
    request: PanchaPakshiFixedClockCurrentCellRequest,
):
    """Delegate bounded current-cell selection through the public facade."""

    return engine.pancha_pakshi_fixed_clock_current_cell(
        request.profile_id,
        request.dt,
        request.latitude,
        request.longitude,
        paksha=request.paksha,
    )


def compute_solar_proportional_materialization(
    engine: Moira,
    request: PanchaPakshiSolarProportionalMaterializationRequest,
):
    """Delegate proportional solar-half materialization through the facade."""

    return engine.pancha_pakshi_solar_proportional_materialization(
        request.profile_id,
        request.dt,
        request.latitude,
        request.longitude,
        paksha=request.paksha,
    )


def compute_solar_proportional_current_cell(
    engine: Moira,
    request: PanchaPakshiSolarProportionalCurrentCellRequest,
):
    """Delegate proportional current-cell selection through the facade."""

    return engine.pancha_pakshi_solar_proportional_current_cell(
        request.profile_id,
        request.dt,
        request.latitude,
        request.longitude,
        paksha=request.paksha,
    )


def compute_directed_relationship(request: PanchaPakshiDirectedRelationshipRequest):
    return pancha_pakshi_directed_relationship(
        request.profile_id,
        request.subject,
        request.target,
    )

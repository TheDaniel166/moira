"""Serializers for phase-8 Vimshottari Dasha vessels (P8-10)."""

from __future__ import annotations

from collections.abc import Sequence

from moira.dasha import (
    DashaActiveLine,
    DashaConditionProfile,
    DashaLordPair,
    DashaPeriod,
    DashaSequenceProfile,
    VimshottariNakshatraTimeResult,
)
from moira.julian import calendar_datetime_from_jd, safe_datetime_from_jd, utc_calendar_from_ut1

from ..models.dasha import (
    DashaActiveLineResponse,
    DashaBalanceResponse,
    DashaConditionProfileResponse,
    DashaLordPairResponse,
    DashaNakshatraTimeSequenceResponse,
    DashaPeriodResponse,
    DashaSequenceProfileResponse,
    DashaSequenceResponse,
)


def _ut1_period_date(jd: float) -> str:
    civil = safe_datetime_from_jd(jd)
    return (
        civil.isoformat() if civil is not None
        else calendar_datetime_from_jd(jd).isoformat()
    )


def _serialize_dasha_period(period: DashaPeriod) -> DashaPeriodResponse:
    start = utc_calendar_from_ut1(period.start_jd)
    return DashaPeriodResponse(
        level=period.level,
        level_name=period.level_name,
        planet=period.planet,
        start_jd=period.start_jd,
        end_jd=period.end_jd,
        full_start_jd=period.full_start_jd,
        full_end_jd=period.full_end_jd,
        years=period.years,
        days=period.days,
        start_date=_ut1_period_date(period.start_jd),
        end_date=_ut1_period_date(period.end_jd),
        start_utc=start.isoformat() if 1 <= start.year <= 9999 and not start.is_leap_second else None,
        year_basis=period.year_basis,
        lord_type=period.lord_type,
        is_node_dasha=period.is_node_dasha,
        is_luminary_dasha=period.is_luminary_dasha,
        birth_nakshatra=period.birth_nakshatra,
        nakshatra_fraction=period.nakshatra_fraction,
        sub=[_serialize_dasha_period(s) for s in period.sub],
    )


def _serialize_condition_profile(profile: DashaConditionProfile) -> DashaConditionProfileResponse:
    return DashaConditionProfileResponse(
        planet=profile.planet,
        level=profile.level,
        level_name=profile.level_name,
        lord_type=profile.lord_type,
        years=profile.years,
        days=profile.days,
        year_basis=profile.year_basis,
        is_node_dasha=profile.is_node_dasha,
        is_luminary_dasha=profile.is_luminary_dasha,
        birth_nakshatra=profile.birth_nakshatra,
        nakshatra_fraction=profile.nakshatra_fraction,
    )


def serialize_dasha_sequence(
    mahadashas: Sequence[DashaPeriod],
    levels_generated: int,
) -> DashaSequenceResponse:
    return DashaSequenceResponse(
        mahadashas=[_serialize_dasha_period(p) for p in mahadashas],
        mahadasha_count=len(mahadashas),
        levels_generated=levels_generated,
    )


def serialize_dasha_nakshatra_time_sequence(
    result: VimshottariNakshatraTimeResult, levels_generated: int,
) -> DashaNakshatraTimeSequenceResponse:
    return DashaNakshatraTimeSequenceResponse(
        ayanamsa_system=result.ayanamsa_system,
        ingress_jd_ut1=result.ingress_jd_ut1,
        egress_jd_ut1=result.egress_jd_ut1,
        sequence=serialize_dasha_sequence(result.periods, levels_generated),
    )


def serialize_dasha_balance(lord: str, remaining_years: float) -> DashaBalanceResponse:
    return DashaBalanceResponse(lord=lord, remaining_years=remaining_years)


def serialize_dasha_active_line(line: DashaActiveLine) -> DashaActiveLineResponse:
    return DashaActiveLineResponse(
        mahadasha=_serialize_dasha_period(line.mahadasha),
        antardasha=_serialize_dasha_period(line.antardasha) if line.antardasha else None,
        pratyantardasha=_serialize_dasha_period(line.pratyantardasha) if line.pratyantardasha else None,
        sookshma=_serialize_dasha_period(line.sookshma) if line.sookshma else None,
        prana=_serialize_dasha_period(line.prana) if line.prana else None,
        depth=line.depth,
        deha=_serialize_dasha_period(line.deha) if line.deha else None,
    )


def serialize_dasha_sequence_profile(profile: DashaSequenceProfile) -> DashaSequenceProfileResponse:
    return DashaSequenceProfileResponse(
        profiles=[_serialize_condition_profile(p) for p in profile.profiles],
        profile_count=profile.profile_count,
        mahadasha_count=profile.mahadasha_count,
        luminary_count=profile.luminary_count,
        inner_count=profile.inner_count,
        outer_count=profile.outer_count,
        node_count=profile.node_count,
        total_years=profile.total_years,
        has_node_dashas=profile.has_node_dashas,
    )


def serialize_dasha_lord_pair(pair: DashaLordPair) -> DashaLordPairResponse:
    return DashaLordPairResponse(
        maha_profile=_serialize_condition_profile(pair.maha_profile),
        antar_profile=(
            _serialize_condition_profile(pair.antar_profile)
            if pair.antar_profile is not None
            else None
        ),
        has_antar=pair.has_antar,
        is_same_lord=pair.is_same_lord,
        is_same_lord_type=pair.is_same_lord_type,
        involves_node=pair.involves_node,
    )


__all__ = [
    "serialize_dasha_active_line",
    "serialize_dasha_balance",
    "serialize_dasha_lord_pair",
    "serialize_dasha_nakshatra_time_sequence",
    "serialize_dasha_sequence",
    "serialize_dasha_sequence_profile",
]

"""Phase-8 Varshaphal routes (P8-11, P8-13, P8-12).

Routes:
    POST /v1/varshaphal/chart               — full annual-return chart (P8-11)
    POST /v1/varshaphal/mudda/active        — active mudda major+sub period (P8-13)
    POST /v1/varshaphal/tasira/active       — active tasira period (P8-13)
    POST /v1/varshaphal/mudda/judgement     — timed annual mudda testimony (P8-13)

P8-12 deeper doctrine (distinct vessels, not flattened into chart):
    POST /v1/varshaphal/judgement/profile   — annual judgement scaffold
    POST /v1/varshaphal/judgement/year      — consolidated year verdict + topics + saham priorities
    POST /v1/varshaphal/topics              — named topic judgement channels
    POST /v1/varshaphal/topics/windows      — timed Mudda/Tāsīra windows for one topic
    POST /v1/varshaphal/summary             — structured annual summary surface
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from moira import Moira

from ..dependencies import get_engine, with_engine_reader
from ..models.vedic_returns import (
    MonthlyTajikaRequest, MonthlyTajikaResponse,
    SixtyHourTajikaRequest, SixtyHourTajikaResponse,
    TithiPraveshaRequest, TithiPraveshaResponse,
)
from ..models.varshaphal import (
    MuddaDashaActivationResponse,
    MuddaPeriodJudgementResponse,
    TasiraPeriodResponse,
    VarshaphalChartRequest,
    VarshaphalChartResponse,
    VarshaphalDoctrineRequest,
    VarshaphalJudgementProfileResponse,
    VarshaphalTimingRequest,
    VarshaphalTopicJudgementResponse,
    VarshaphalTopicWindowResponse,
    VarshaphalYearJudgementResponse,
    VarshaphalYearSummaryResponse,
)
from ..serializers.varshaphal import (
    serialize_mudda_activation,
    serialize_mudda_judgement,
    serialize_tasira_active,
    serialize_varshaphal_chart,
    serialize_varshaphal_judgement_profile,
    serialize_varshaphal_topic_judgements,
    serialize_varshaphal_topic_windows,
    serialize_varshaphal_year_judgement,
    serialize_varshaphal_year_summary,
)
from ..services.varshaphal import (
    compute_mudda_active,
    compute_mudda_judgement,
    compute_tasira_active,
    compute_varshaphal_chart,
    compute_varshaphal_judgement_profile,
    compute_varshaphal_topic_judgements,
    compute_varshaphal_topic_windows,
    compute_varshaphal_year_judgement,
    compute_varshaphal_year_summary,
)


router = APIRouter(prefix="/v1", tags=["varshaphal"])


tithi_pravesha_router = APIRouter(prefix="/v1/tithi-pravesha", tags=["tithi-pravesha"])


@tithi_pravesha_router.post("/chart", response_model=TithiPraveshaResponse)
@with_engine_reader
def tithi_pravesha_chart_route(
    request: TithiPraveshaRequest, engine: Moira = Depends(get_engine),
) -> TithiPraveshaResponse:
    """Return Rao's candidate lunations and a chart for a unique match."""
    result = engine.tithi_pravesha(**request.model_dump())
    return TithiPraveshaResponse.model_validate(result, from_attributes=True)


@router.post("/varshaphal/monthly/chart", response_model=MonthlyTajikaResponse)
@with_engine_reader
def monthly_tajika_chart_route(
    request: MonthlyTajikaRequest, engine: Moira = Depends(get_engine),
) -> MonthlyTajikaResponse:
    """Cast the indexed true-solar Tājika return anchored to annual Varshaphal."""
    result = engine.monthly_tajika(**request.model_dump())
    return MonthlyTajikaResponse.model_validate(result, from_attributes=True)


@router.post("/varshaphal/sixty-hour/chart", response_model=SixtyHourTajikaResponse)
@with_engine_reader
def sixty_hour_tajika_chart_route(
    request: SixtyHourTajikaRequest, engine: Moira = Depends(get_engine),
) -> SixtyHourTajikaResponse:
    """Cast Rao's indexed 2°30′ solar crossing within the requested month."""
    result = engine.sixty_hour_tajika(**request.model_dump())
    return SixtyHourTajikaResponse.model_validate(result, from_attributes=True)


@router.post("/varshaphal/chart", response_model=VarshaphalChartResponse)
@with_engine_reader
def varshaphal_chart_route(
    request: VarshaphalChartRequest,
    engine: Moira = Depends(get_engine),
) -> VarshaphalChartResponse:
    return serialize_varshaphal_chart(compute_varshaphal_chart(engine, request))


@router.post("/varshaphal/mudda/active", response_model=MuddaDashaActivationResponse)
@with_engine_reader
def varshaphal_mudda_active_route(
    request: VarshaphalTimingRequest,
    engine: Moira = Depends(get_engine),
) -> MuddaDashaActivationResponse:
    return serialize_mudda_activation(compute_mudda_active(engine, request))


@router.post("/varshaphal/tasira/active", response_model=TasiraPeriodResponse)
@with_engine_reader
def varshaphal_tasira_active_route(
    request: VarshaphalTimingRequest,
    engine: Moira = Depends(get_engine),
) -> TasiraPeriodResponse:
    return serialize_tasira_active(compute_tasira_active(engine, request))


@router.post("/varshaphal/mudda/judgement", response_model=MuddaPeriodJudgementResponse)
@with_engine_reader
def varshaphal_mudda_judgement_route(
    request: VarshaphalTimingRequest,
    engine: Moira = Depends(get_engine),
) -> MuddaPeriodJudgementResponse:
    return serialize_mudda_judgement(compute_mudda_judgement(engine, request))


# ---------------------------------------------------------------------------
# P8-12: Deeper annual doctrine routes (distinct vessels)
# ---------------------------------------------------------------------------

@router.post("/varshaphal/judgement/profile", response_model=VarshaphalJudgementProfileResponse)
@with_engine_reader
def varshaphal_judgement_profile_route(
    request: VarshaphalDoctrineRequest,
    engine: Moira = Depends(get_engine),
) -> VarshaphalJudgementProfileResponse:
    return serialize_varshaphal_judgement_profile(
        compute_varshaphal_judgement_profile(engine, request)
    )


@router.post("/varshaphal/judgement/year", response_model=VarshaphalYearJudgementResponse)
@with_engine_reader
def varshaphal_year_judgement_route(
    request: VarshaphalDoctrineRequest,
    engine: Moira = Depends(get_engine),
) -> VarshaphalYearJudgementResponse:
    return serialize_varshaphal_year_judgement(
        compute_varshaphal_year_judgement(engine, request)
    )


@router.post("/varshaphal/topics", response_model=list[VarshaphalTopicJudgementResponse])
@with_engine_reader
def varshaphal_topics_route(
    request: VarshaphalDoctrineRequest,
    engine: Moira = Depends(get_engine),
) -> list[VarshaphalTopicJudgementResponse]:
    return serialize_varshaphal_topic_judgements(
        compute_varshaphal_topic_judgements(engine, request)
    )


@router.post("/varshaphal/topics/windows", response_model=list[VarshaphalTopicWindowResponse])
@with_engine_reader
def varshaphal_topic_windows_route(
    request: VarshaphalDoctrineRequest,
    topic: str,
    engine: Moira = Depends(get_engine),
) -> list[VarshaphalTopicWindowResponse]:
    # Topic is passed as query or form for clarity; body remains the chart parameters.
    return serialize_varshaphal_topic_windows(
        compute_varshaphal_topic_windows(engine, request, topic)
    )


@router.post("/varshaphal/summary", response_model=VarshaphalYearSummaryResponse)
@with_engine_reader
def varshaphal_year_summary_route(
    request: VarshaphalDoctrineRequest,
    engine: Moira = Depends(get_engine),
) -> VarshaphalYearSummaryResponse:
    return serialize_varshaphal_year_summary(
        compute_varshaphal_year_summary(engine, request)
    )

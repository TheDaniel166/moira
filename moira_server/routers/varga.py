"""Phase-9 Varga routes (P9-11)."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from moira import Moira
from moira.pushkara import pushkara
from moira.khara_divisions import khara_divisions
from moira.varga import classical_shodashavarga, varga_sign

from ..dependencies import get_engine

from ..models.varga import (
    ClassicalShodashavargaRequest,
    ClassicalShodashavargaResponse,
    D60SignRequest,
    D60SignResponse,
    KharaRequest, KharaResponse, KharaChartRequest, KharaChartResponse,
    VimshopakaChartResponse,
    VimshopakaRequest,
    VargaChartNamedRequest,
    VargaChartNamedResponse,
    PushkaraRequest,
    PushkaraResponse,
    VargaChartPushkaraRequest,
    VargaChartPushkaraResponse,
    VargaChartShodashvargaBatchRequest,
    VargaChartShodashvargaBatchResponse,
    VargaChartShodashvargaRequest,
    VargaChartShodashvargaResponse,
    VargaGenericRequest,
    VargaNamedBatchRequest,
    VargaNamedBatchResponse,
    VargaNamedRequest,
    VargaPointResponse,
    VargaShodashvargaBatchRequest,
    VargaShodashvargaBatchResponse,
    VargaShodashvargaRequest,
    VargaShodashvargaResponse,
    VargaSignRequest,
    VargaSignResponse,
)
from ..services.sidereal_context import SiderealChartRequirements, derive_sidereal_chart_context
from ..serializers.sidereal_context import serialize_sidereal_chart_provenance
from ..serializers.varga import (
    serialize_varga_chart_named,
    serialize_varga_chart_shodashvarga,
    serialize_varga_chart_shodashvarga_batch,
    serialize_varga_named_batch,
    serialize_varga_point,
    serialize_varga_shodashvarga,
    serialize_varga_shodashvarga_batch,
)
from ..services.varga import (
    compute_vimshopaka,
    compute_varga_chart_named,
    compute_varga_chart_pushkara,
    compute_varga_chart_shodashvarga,
    compute_varga_chart_shodashvarga_batch,
    compute_varga_generic,
    compute_varga_named,
    compute_varga_named_batch,
    compute_varga_shodashvarga,
    compute_varga_shodashvarga_batch,
)


router = APIRouter(prefix="/v1/varga", tags=["varga"])


@router.post("/d60/sign", response_model=D60SignResponse)
def d60_sign_route(request: D60SignRequest) -> D60SignResponse:
    """D60 sign by admitted explicit method; no continuous position is inferred."""
    from moira.varga import d60_sign
    result = d60_sign(request.sidereal_longitude, method=request.method)
    return D60SignResponse(**{name: getattr(result, name) for name in D60SignResponse.model_fields})


@router.post("/sign", response_model=VargaSignResponse)
def varga_sign_route(request: VargaSignRequest) -> VargaSignResponse:
    """Project one already sidereal longitude to a source-scoped divisional sign."""
    result = varga_sign(
        request.sidereal_longitude, request.division, profile=request.profile
    )
    return VargaSignResponse.model_validate(result, from_attributes=True)


@router.post("/shodashvarga/classical", response_model=ClassicalShodashavargaResponse)
def classical_shodashavarga_route(
    request: ClassicalShodashavargaRequest,
) -> ClassicalShodashavargaResponse:
    """Return the classical sixteen signs in the order enumerated by BPHS."""
    result = classical_shodashavarga(
        request.sidereal_longitude, profile=request.profile
    )
    return ClassicalShodashavargaResponse.model_validate(result, from_attributes=True)


@router.post("/khara-divisions", response_model=KharaResponse)
def khara_divisions_route(request: KharaRequest) -> KharaResponse:
    """Count from supplied sidereal Moon and Lagna positions."""
    result = khara_divisions(**request.model_dump())
    return KharaResponse.model_validate(result, from_attributes=True)


@router.post("/chart/khara-divisions", response_model=KharaChartResponse)
def khara_chart_divisions_route(
    request: KharaChartRequest, engine: Moira = Depends(get_engine),
) -> KharaChartResponse:
    """Count from one derived sidereal chart and preserve its provenance."""
    context = derive_sidereal_chart_context(
        engine, request, SiderealChartRequirements(
            required_bodies=("Moon",), require_lagna=True, geocentric_positions=True,
        ),
    )
    result = engine.khara_divisions(context.sidereal_longitudes["Moon"], context.sidereal_lagna)
    return KharaChartResponse(
        result=KharaResponse.model_validate(result, from_attributes=True),
        moon_center="geocentric",
        provenance=serialize_sidereal_chart_provenance(context),
    )


@router.post("/pushkara", response_model=PushkaraResponse)
def varga_pushkara_route(request: PushkaraRequest) -> PushkaraResponse:
    """Assess Pushkara Navamsa and the selected Pushkara Bhaga table."""
    result = pushkara(request.sidereal_longitude, bhaga_profile=request.bhaga_profile)
    return PushkaraResponse.model_validate(result, from_attributes=True)


@router.post("/chart/pushkara", response_model=VargaChartPushkaraResponse)
def varga_chart_pushkara_route(
    request: VargaChartPushkaraRequest, engine: Moira = Depends(get_engine),
) -> VargaChartPushkaraResponse:
    """Assess both Pushkara rules for a chart-derived sidereal longitude."""
    result, context = compute_varga_chart_pushkara(engine, request)
    return VargaChartPushkaraResponse(
        body=request.body,
        result=PushkaraResponse.model_validate(result, from_attributes=True),
        provenance=serialize_sidereal_chart_provenance(context),
    )


@router.post("/generic", response_model=VargaPointResponse)
def varga_generic_route(request: VargaGenericRequest) -> VargaPointResponse:
    return serialize_varga_point(compute_varga_generic(request))


@router.post("/named", response_model=VargaPointResponse)
def varga_named_route(request: VargaNamedRequest) -> VargaPointResponse:
    return serialize_varga_point(compute_varga_named(request))


@router.post("/vimshopaka", response_model=VimshopakaChartResponse, response_model_exclude_unset=True)
def vimshopaka_route(request: VimshopakaRequest) -> VimshopakaChartResponse:
    """Vimshopaka Bala (BPHS 20-point varga-dignity strength) for all seven
    planets over the chosen varga group, with per-division breakdown and
    vargottama flags."""
    return compute_vimshopaka(request)


@router.post("/shodashvarga", response_model=VargaShodashvargaResponse)
def varga_shodashvarga_route(
    request: VargaShodashvargaRequest,
) -> VargaShodashvargaResponse:
    return serialize_varga_shodashvarga(
        sidereal_longitude=request.sidereal_longitude,
        vargas=compute_varga_shodashvarga(request),
    )


@router.post("/named/batch", response_model=VargaNamedBatchResponse)
def varga_named_batch_route(
    request: VargaNamedBatchRequest,
) -> VargaNamedBatchResponse:
    return serialize_varga_named_batch(
        varga=request.varga,
        results=compute_varga_named_batch(request),
    )


@router.post("/shodashvarga/batch", response_model=VargaShodashvargaBatchResponse)
def varga_shodashvarga_batch_route(
    request: VargaShodashvargaBatchRequest,
) -> VargaShodashvargaBatchResponse:
    return serialize_varga_shodashvarga_batch(
        compute_varga_shodashvarga_batch(request)
    )


@router.post("/chart/named", response_model=VargaChartNamedResponse)
def varga_chart_named_route(
    request: VargaChartNamedRequest,
    engine: Moira = Depends(get_engine),
) -> VargaChartNamedResponse:
    result = compute_varga_chart_named(engine, request)
    return serialize_varga_chart_named(
        body=result.body,
        varga=result.varga,
        result=result.result,
        context=result.context,
    )


@router.post("/chart/shodashvarga", response_model=VargaChartShodashvargaResponse)
def varga_chart_shodashvarga_route(
    request: VargaChartShodashvargaRequest,
    engine: Moira = Depends(get_engine),
) -> VargaChartShodashvargaResponse:
    result = compute_varga_chart_shodashvarga(engine, request)
    return serialize_varga_chart_shodashvarga(
        body=result.body,
        results=result.results,
        context=result.context,
    )


@router.post(
    "/chart/shodashvarga/batch",
    response_model=VargaChartShodashvargaBatchResponse,
)
def varga_chart_shodashvarga_batch_route(
    request: VargaChartShodashvargaBatchRequest,
    engine: Moira = Depends(get_engine),
) -> VargaChartShodashvargaBatchResponse:
    result = compute_varga_chart_shodashvarga_batch(engine, request)
    return serialize_varga_chart_shodashvarga_batch(
        results=result.results,
        context=result.context,
    )

"""Rectification evidence route."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from moira import Moira, RectificationEvidence, RectificationObservation

from ..dependencies import get_engine
from ..models.rectification import RectificationEvidenceRequest

router = APIRouter(prefix="/v1/rectification", tags=["predictive"])


@router.post("/evidence", response_model=RectificationEvidence)
def rectification_evidence_route(
    request: RectificationEvidenceRequest,
    engine: Moira = Depends(get_engine),
) -> RectificationEvidence:
    """Compare the evidence for sampled birth times under the Lilly MC trine policy."""
    observations = tuple(RectificationObservation(**event.model_dump()) for event in request.observations)
    return engine.rectification_evidence(
        request.birth_start, request.birth_end, request.latitude, request.longitude, observations,
        step_seconds=request.step_seconds,
    )

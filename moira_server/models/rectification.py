"""Input schema for the Lilly rectification evidence comparison."""

from __future__ import annotations

import re
from typing import Annotated

from pydantic import AfterValidator, AwareDatetime, BeforeValidator, Field

from moira.rectification import RectificationPrecision, RectificationPromittor

from .common import _StrictModel


def _require_civil_datetime(value: object) -> str:
    """Require literal calendar input instead of a Pydantic Unix timestamp."""
    if not isinstance(value, str) or not re.match(r"^\d{4}-\d{2}-\d{2}[Tt ]\d{2}:\d{2}", value):
        raise ValueError("Use an ISO calendar date and time with UTC offset")
    return value


_CivilDateTime = Annotated[AwareDatetime, BeforeValidator(_require_civil_datetime)]


def _non_blank(value: str) -> str:
    """Preserve the supplied label and require visible content."""
    if not value.strip():
        raise ValueError("Provide a non-blank value")
    return value


class RectificationObservationRequest(_StrictModel):
    """One life event and its explicitly selected trine promittor."""

    id: Annotated[str, Field(strict=True, min_length=1, max_length=128), AfterValidator(_non_blank)]
    source: Annotated[str, Field(strict=True, min_length=1, max_length=256), AfterValidator(_non_blank)]
    promittor: RectificationPromittor
    precision: RectificationPrecision
    start: _CivilDateTime
    end: _CivilDateTime | None = None


class RectificationEvidenceRequest(_StrictModel):
    """Offset-aware birth interval, location, sampling stride and reported observations."""

    birth_start: _CivilDateTime
    birth_end: _CivilDateTime
    latitude: float = Field(strict=True, ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(strict=True, ge=-180, le=180, allow_inf_nan=False)
    step_seconds: int = Field(strict=True, ge=1, le=86400)
    observations: list[RectificationObservationRequest] = Field(min_length=1, max_length=16)

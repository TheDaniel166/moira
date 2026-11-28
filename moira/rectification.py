"""Compare candidate birth times against dated evidence using Lilly's MC trine."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from numbers import Real
from typing import Literal, Sequence

from .constants import Body
from .coordinates import ecliptic_to_equatorial
from .houses import _local_angles_at
from .julian import jd_from_datetime, safe_utc_datetime_from_ut1, utc_to_ut1
from .planets import planet_at
from .primary_directions.keys import PrimaryDirectionKey, project_primary_direction_arc_time
from .spk_reader import MissingEphemerisKernelError, MissingKernelError, OutOfRangeError, SpkReader

__all__ = [
    "RectificationObservation",
    "RectificationEvidenceRow",
    "RectificationCandidate",
    "RectificationTransition",
    "RectificationEvidence",
    "rectification_evidence",
]

_MAX_CANDIDATES = 241
_MAX_OBSERVATIONS = 16
_MAX_ARC_DEG = 120.0
_CLASSICAL_PLANETS = (Body.SUN, Body.MOON, Body.MERCURY, Body.VENUS, Body.MARS, Body.JUPITER, Body.SATURN)
RectificationPromittor = Literal["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"]
RectificationPrecision = Literal["exact", "day", "month", "year", "interval"]
_State = Literal["in_window", "outside_window", "no_contact", "unavailable"]


def _as_utc(value: datetime) -> datetime:
    """Resolve an offset-aware clock reading without accepting a skipped local time."""
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("Rectification instants must include a UTC offset")
    try:
        utc = value.astimezone(timezone.utc)
        local = utc.astimezone(value.tzinfo)
    except OverflowError as exc:
        raise ValueError("Rectification instant lies outside the supported UTC calendar") from exc
    if local.replace(tzinfo=None) != value.replace(tzinfo=None):
        raise ValueError("Rectification instant is a skipped local clock time")
    return utc


@dataclass(frozen=True, slots=True)
class RectificationObservation:
    """One reported life event, with its supplied trine promittor and dating precision."""

    id: str
    source: str
    promittor: RectificationPromittor
    precision: RectificationPrecision
    start: datetime
    end: datetime | None = None

    def __post_init__(self) -> None:
        for value, name, limit in ((self.id, "id", 128), (self.source, "source", 256)):
            if not isinstance(value, str) or not value.strip() or len(value) > limit:
                raise ValueError(f"Observation {name} requires 1–{limit} characters")
        if self.promittor not in _CLASSICAL_PLANETS:
            raise ValueError("The MC trine requires a classical planetary promittor")
        start = _as_utc(self.start)
        if self.precision == "exact":
            if self.end is not None:
                raise ValueError("An exact observation has a start instant only")
        elif self.precision not in ("day", "month", "year", "interval"):
            raise ValueError("Unknown observation precision")
        elif self.end is None or _as_utc(self.end) <= start:
            raise ValueError("An observation interval requires an end strictly after its start")


@dataclass(frozen=True, slots=True)
class RectificationEvidenceRow:
    """A contact tested against one observation, with the signed residual in seconds."""

    observation_id: str
    state: _State
    promittor_longitude_deg: float | None = None
    trine_ra_deg: float | None = None
    arc_deg: float | None = None
    perfection_jd_ut1: float | None = None
    perfection_utc: datetime | None = None
    residual_seconds: float | None = None
    unavailable_reason: Literal["ephemeris_coverage", "ephemeris_resource", "utc_display_range"] | None = None


@dataclass(frozen=True, slots=True)
class RectificationCandidate:
    """A sampled birth epoch, MC right ascension and its rows in observation order."""

    birth_utc: datetime
    birth_jd_ut1: float
    midheaven_ra_deg: float
    obliquity_deg: float
    rows: tuple[RectificationEvidenceRow, ...]


@dataclass(frozen=True, slots=True)
class RectificationTransition:
    """Observation states that changed between two consecutive sampled candidates."""

    first_index: int
    second_index: int
    observation_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RectificationEvidence:
    """A comparison matrix with zero-based ties, transitions and the effective policy."""

    birth_start: datetime
    birth_end: datetime
    latitude: float
    longitude: float
    step_seconds: int
    observations: tuple[RectificationObservation, ...]
    candidates: tuple[RectificationCandidate, ...]
    tie_groups: tuple[tuple[int, ...], ...]
    transitions: tuple[RectificationTransition, ...]
    evaluation_budget: int
    status: Literal["complete", "partial", "unavailable"]
    policy: Literal["lilly_mc_sinister_trine_v1"] = "lilly_mc_sinister_trine_v1"
    time_key: Literal["ptolemy"] = "ptolemy"
    arc_horizon_deg: float = _MAX_ARC_DEG


def _mc_trine_arc(
    promittor_longitude: float, midheaven_ra: float, obliquity: float,
) -> tuple[float, float]:
    """Return the trine's zero-latitude RA and the forward meridian arc."""
    trine_ra, _ = ecliptic_to_equatorial((promittor_longitude + 120.0) % 360.0, 0.0, obliquity)
    return trine_ra, (trine_ra - midheaven_ra) % 360.0


def _observation_row(
    observation: RectificationObservation,
    longitude: float,
    trine_ra: float,
    arc_deg: float,
    birth_jd_ut1: float,
) -> RectificationEvidenceRow:
    """Project one arc and compare the perfection to the supplied window."""
    if arc_deg > _MAX_ARC_DEG:
        return RectificationEvidenceRow(observation.id, "no_contact", longitude, trine_ra, arc_deg)
    _, jd_ut1 = project_primary_direction_arc_time(birth_jd_ut1, arc_deg, PrimaryDirectionKey.PTOLEMY)
    perfection = safe_utc_datetime_from_ut1(jd_ut1)
    if perfection is None:
        return RectificationEvidenceRow(
            observation.id, "unavailable", longitude, trine_ra, arc_deg, jd_ut1,
            unavailable_reason="utc_display_range",
        )
    start = _as_utc(observation.start)
    end = _as_utc(observation.end) if observation.end is not None else start
    in_window = perfection == start if observation.end is None else start <= perfection < end
    nearest = min(max(perfection, start), end)
    return RectificationEvidenceRow(
        observation.id, "in_window" if in_window else "outside_window", longitude, trine_ra,
        arc_deg, jd_ut1, perfection, (perfection - nearest).total_seconds(),
    )


def _sample_candidate(
    birth: datetime,
    latitude: float,
    longitude: float,
    observations: tuple[RectificationObservation, ...],
    reader: SpkReader | None,
) -> RectificationCandidate:
    """Share local angles and each promittor calculation across the observation rows."""
    birth_jd_ut1 = utc_to_ut1(jd_from_datetime(birth))
    angles = _local_angles_at(birth_jd_ut1, latitude, longitude)
    contacts = {}
    for body in dict.fromkeys(obs.promittor for obs in observations):
        try:
            body_lon = planet_at(body, birth_jd_ut1, reader=reader).longitude
        except OutOfRangeError:
            contacts[body] = "ephemeris_coverage"
        except (MissingKernelError, MissingEphemerisKernelError, FileNotFoundError, KeyError):
            contacts[body] = "ephemeris_resource"
        else:
            trine_ra, arc = _mc_trine_arc(body_lon, angles.armc, angles.obliquity)
            contacts[body] = (body_lon, trine_ra, arc)

    rows = []
    for observation in observations:
        contact = contacts[observation.promittor]
        if isinstance(contact, str):
            row = RectificationEvidenceRow(observation.id, "unavailable", unavailable_reason=contact)
        else:
            row = _observation_row(observation, *contact, birth_jd_ut1)
        rows.append(row)
    return RectificationCandidate(birth, birth_jd_ut1, angles.armc, angles.obliquity, tuple(rows))


def rectification_evidence(
    birth_start: datetime,
    birth_end: datetime,
    latitude: float,
    longitude: float,
    observations: Sequence[RectificationObservation],
    *,
    step_seconds: int,
    reader: SpkReader | None = None,
) -> RectificationEvidence:
    """Compare sampled births using direct MC right ascension and a supplied sinister trine.

    The tropical ray is projected with zero ecliptic latitude. The Ptolemy key
    gives one tropical year per equatorial degree. Age is bounded at 120 years.
    Both birth endpoints are sampled. Exact observations are points and other
    windows are half-open. Equivalent row states and signed residuals form ties
    among complete candidates. The result describes only the sampled times.
    """
    start, end = _as_utc(birth_start), _as_utc(birth_end)
    if end < start or end - start > timedelta(days=1):
        raise ValueError("Birth interval must be ordered and span at most 24 hours")
    if type(step_seconds) is not int or not 1 <= step_seconds <= 86400:
        raise ValueError("step_seconds must be a whole number between 1 and 86400")
    for value, name, limit in ((latitude, "latitude", 90), (longitude, "longitude", 180)):
        if not isinstance(value, Real) or isinstance(value, bool) or not math.isfinite(value) or not -limit <= value <= limit:
            raise ValueError(f"{name} must be finite and in [-{limit}, {limit}]")
    if not 1 <= len(observations) <= _MAX_OBSERVATIONS:
        raise ValueError(f"Provide between 1 and {_MAX_OBSERVATIONS} observations")
    evidence = tuple(observations)
    if any(not isinstance(obs, RectificationObservation) for obs in evidence):
        raise ValueError("Provide typed rectification observations")
    if len({obs.id for obs in evidence}) != len(evidence):
        raise ValueError("Observation IDs must be unique")

    stride = timedelta(seconds=step_seconds)
    steps, remainder = divmod(end - start, stride)
    candidate_count = steps + 1 + bool(remainder)
    if candidate_count > _MAX_CANDIDATES:
        raise ValueError(f"Birth interval and resolution exceed {_MAX_CANDIDATES} candidates")
    births = [start + index * stride for index in range(steps + 1)]
    if remainder:
        births.append(end)
    candidates = tuple(_sample_candidate(birth, latitude, longitude, evidence, reader) for birth in births)

    equivalent = {}
    unavailable_count = 0
    transitions = []
    for index, candidate in enumerate(candidates):
        unavailable = sum(row.state == "unavailable" for row in candidate.rows)
        unavailable_count += unavailable
        if not unavailable:
            signature = tuple((row.state, row.residual_seconds) for row in candidate.rows)
            equivalent.setdefault(signature, []).append(index)
        if index:
            changed = tuple(
                row.observation_id for previous, row in zip(candidates[index - 1].rows, candidate.rows, strict=True)
                if previous.state != row.state
            )
            if changed:
                transitions.append(RectificationTransition(index - 1, index, changed))
    budget = candidate_count * len(evidence)
    status = "complete"
    if unavailable_count:
        status = "unavailable" if unavailable_count == budget else "partial"
    return RectificationEvidence(
        birth_start, birth_end, latitude, longitude, step_seconds, evidence, candidates,
        tuple(tuple(group) for group in equivalent.values() if len(group) > 1),
        tuple(transitions), budget, status,
    )

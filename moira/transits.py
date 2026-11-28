"""
Moira — transits.py
The Transit Engine: governs transit and ingress search, planet returns,
and prenatal syzygy computation.

Boundary: owns longitude-crossing detection, sign ingress search, solar/lunar/
planet return computation, and prenatal syzygy resolution. Delegates body
position resolution to planets, nodes, catalogued small bodies, and fixed
stars. Delegates
Julian Day arithmetic to julian. Does NOT own ephemeris state.

Public surface:
    TransitEvent, IngressEvent, LunarPhaseEvent,
    next_transit, find_transits, find_ingresses,
    planet_return, solar_return, lunar_return,
    last_new_moon, last_full_moon, prenatal_syzygy, find_lunar_phases

Import-time side effects: None

External dependency assumptions:
    - No third-party packages; stdlib only plus internal moira modules.
    - SpkReader must be initialised before any public function is called.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from ._strenum import StrEnum

from .constants import Body, HouseSystem, SIGNS, TROPICAL_YEAR
from .julian import (
    CalendarDateTime,
    calendar_datetime_from_jd,
    datetime_from_jd,
    format_jd_utc,
    julian_day,
)
from ._ephemeris_time import _ut1_to_ephemeris_tt
from .planets import _native_default_apparent_longitude, planet_at
from .spk_reader import get_reader, SpkReader
from .chart import ChartContext, create_chart
from .houses import HousePolicy
from .small_body_identity import resolve_small_body_identity
from .sidereal import Ayanamsa, UserDefinedAyanamsa, tropical_to_sidereal
from .stars import star_at
from .nodes import _true_node_longitude, mean_lilith, mean_node, true_lilith


__all__ = [
    # Enumerations
    "TransitTargetKind", "TransitSearchKind", "TransitWrapperKind",
    "TransitRelationKind", "TransitRelationBasis", "TransitConditionState",
    "TransitConditionNetworkNodeKind",
    # Policy
    "TransitSearchPolicy", "ReturnSearchPolicy", "SyzygySearchPolicy",
    "TransitComputationPolicy",
    # Truth
    "LongitudeResolutionTruth", "CrossingSearchTruth",
    "TransitComputationTruth", "IngressComputationTruth",
    "SyzygySearchWithTruth",
    # Classification
    "LongitudeResolutionClassification", "CrossingSearchClassification",
    "TransitComputationClassification", "IngressComputationClassification",
    # Condition vessels
    "TransitRelation", "TransitConditionProfile", "TransitChartConditionProfile",
    "TransitConditionNetworkNode", "TransitConditionNetworkEdge",
    "TransitConditionNetworkProfile",
    # Event vessels
    "TransitEvent", "IngressEvent", "LunarPhaseEvent",
    # Core search functions
    "next_transit", "find_transits",
    "find_ingresses", "next_ingress", "next_ingress_into",
    "solar_return", "solar_return_at_ordinal", "solar_return_chart", "varshaphal", "varshaphal_chart",
    "lunar_return", "planet_return",
    "last_new_moon", "last_new_moon_with_truth",
    "last_full_moon", "last_full_moon_with_truth",
    "prenatal_syzygy", "find_lunar_phases",
    # Condition profile functions
    "transit_relations", "ingress_relations",
    "transit_condition_profiles", "ingress_condition_profiles",
    "transit_chart_condition_profile", "transit_condition_network_profile",
]


# ---------------------------------------------------------------------------
# Result dataclasses
# ---------------------------------------------------------------------------


class TransitTargetKind(StrEnum):
    """Typed classification of how a transit target longitude was resolved."""

    NUMERIC_LONGITUDE = "numeric_longitude"
    PLANET = "planet"
    NODE = "node"
    LILITH = "lilith"
    ASTEROID = "asteroid"
    COMET = "comet"
    FIXED_STAR = "fixed_star"


class TransitSearchKind(StrEnum):
    """Typed classification of the current transit search mode."""

    LONGITUDE_CROSSING = "longitude_crossing"
    SIGN_INGRESS = "sign_ingress"
    PHASE_CROSSING = "phase_crossing"


class TransitWrapperKind(StrEnum):
    """Typed classification of higher-level transit wrappers."""

    DIRECT_TRANSIT = "direct_transit"
    TRANSIT_RANGE = "transit_range"
    INGRESS = "ingress"
    PLANET_RETURN = "planet_return"
    SOLAR_RETURN = "solar_return"
    LUNAR_RETURN = "lunar_return"
    LAST_NEW_MOON = "last_new_moon"
    LAST_FULL_MOON = "last_full_moon"
    PRENATAL_SYZYGY = "prenatal_syzygy"


class TransitRelationKind(StrEnum):
    """Typed relational surface for the current transit subsystem."""

    TARGET_CROSSING = "target_crossing"
    SIGN_INGRESS = "sign_ingress"


class TransitRelationBasis(StrEnum):
    """Explicit doctrinal basis for a transit relation."""

    NUMERIC_LONGITUDE = "numeric_longitude"
    PLANET = "planet"
    NODE = "node"
    LILITH = "lilith"
    ASTEROID = "asteroid"
    COMET = "comet"
    FIXED_STAR = "fixed_star"
    SIGN_BOUNDARY = "sign_boundary"


class TransitConditionState(StrEnum):
    """Derived structural state for one integrated transit condition profile."""

    STATIC_TARGET = "static_target"
    DYNAMIC_TARGET = "dynamic_target"
    BOUNDARY_EVENT = "boundary_event"


@dataclass(slots=True)
class TransitRelation:
    """
    First-class relational truth for one transit or ingress event.

    This formalizes the already-computed relation between a moving body and the
    target or sign boundary it reached. It does not introduce new doctrine or
    recompute longitude state independently of the transit engine.
    """

    source_body: str
    relation_kind: TransitRelationKind
    basis: TransitRelationBasis
    target_name: str
    target_longitude: float
    is_dynamic_target: bool

    def __post_init__(self) -> None:
        if not self.source_body:
            raise ValueError("TransitRelation invariant failed: source_body must not be empty")
        if not self.target_name:
            raise ValueError("TransitRelation invariant failed: target_name must not be empty")
        if not math.isfinite(self.target_longitude):
            raise ValueError("TransitRelation invariant failed: target_longitude must be finite")
        if self.relation_kind is TransitRelationKind.SIGN_INGRESS:
            if self.basis is not TransitRelationBasis.SIGN_BOUNDARY:
                raise ValueError("TransitRelation invariant failed: sign ingress must use sign_boundary basis")
            if self.is_dynamic_target:
                raise ValueError("TransitRelation invariant failed: sign ingress must not be dynamic")
        elif self.basis is TransitRelationBasis.SIGN_BOUNDARY:
            raise ValueError("TransitRelation invariant failed: sign_boundary basis is reserved for sign ingress")

    @property
    def is_sign_ingress(self) -> bool:
        """Return whether this relation is a sign-ingress relation."""

        return self.relation_kind is TransitRelationKind.SIGN_INGRESS

    @property
    def is_target_crossing(self) -> bool:
        """Return whether this relation is a target-crossing relation."""

        return self.relation_kind is TransitRelationKind.TARGET_CROSSING


@dataclass(slots=True)
class TransitConditionProfile:
    """
    Integrated per-event condition profile for the transit subsystem.

    This consumes existing event truth, classification, and relation state
    without recomputing astronomy independently of the transit engine.
    """

    source_body: str
    wrapper_kind: TransitWrapperKind
    search_kind: TransitSearchKind
    relation_kind: TransitRelationKind
    relation_basis: TransitRelationBasis
    target_kind: TransitTargetKind | None
    uses_dynamic_target: bool
    condition_state: TransitConditionState

    def __post_init__(self) -> None:
        if not self.source_body:
            raise ValueError("TransitConditionProfile invariant failed: source_body must not be empty")
        if self.relation_kind is TransitRelationKind.SIGN_INGRESS:
            if self.relation_basis is not TransitRelationBasis.SIGN_BOUNDARY:
                raise ValueError("TransitConditionProfile invariant failed: sign ingress must use sign_boundary basis")
            if self.target_kind is not None:
                raise ValueError("TransitConditionProfile invariant failed: ingress profile target_kind must be None")
            if self.search_kind is not TransitSearchKind.SIGN_INGRESS:
                raise ValueError("TransitConditionProfile invariant failed: ingress profile search_kind must be sign_ingress")
            if self.condition_state is not TransitConditionState.BOUNDARY_EVENT:
                raise ValueError("TransitConditionProfile invariant failed: ingress profile state must be boundary_event")
            if self.uses_dynamic_target:
                raise ValueError("TransitConditionProfile invariant failed: ingress profile must not be dynamic")
        elif self.relation_kind is TransitRelationKind.TARGET_CROSSING:
            if self.relation_basis is TransitRelationBasis.SIGN_BOUNDARY:
                raise ValueError("TransitConditionProfile invariant failed: target crossing must not use sign_boundary basis")
            if self.target_kind is None:
                raise ValueError("TransitConditionProfile invariant failed: target crossing must have target_kind")
            expected_state = (
                TransitConditionState.DYNAMIC_TARGET
                if self.uses_dynamic_target
                else TransitConditionState.STATIC_TARGET
            )
            if self.condition_state is not expected_state:
                raise ValueError("TransitConditionProfile invariant failed: target crossing state must match dynamic target truth")


@dataclass(slots=True)
class TransitChartConditionProfile:
    """
    Chart-wide aggregate over integrated transit condition profiles.

    This is a pure aggregation layer over existing per-event condition truth.
    It does not recompute event detection, target resolution, or search doctrine.
    """

    profiles: tuple[TransitConditionProfile, ...]
    static_target_count: int
    dynamic_target_count: int
    boundary_event_count: int
    target_crossing_count: int
    sign_ingress_count: int
    dynamic_relation_count: int
    strongest_bodies: tuple[str, ...]
    weakest_bodies: tuple[str, ...]

    def __post_init__(self) -> None:
        if self.profiles != tuple(sorted(self.profiles, key=_condition_profile_sort_key)):
            raise ValueError("TransitChartConditionProfile invariant failed: profiles must be deterministically ordered")
        state_counts = {
            TransitConditionState.STATIC_TARGET: 0,
            TransitConditionState.DYNAMIC_TARGET: 0,
            TransitConditionState.BOUNDARY_EVENT: 0,
        }
        relation_counts = {
            TransitRelationKind.TARGET_CROSSING: 0,
            TransitRelationKind.SIGN_INGRESS: 0,
        }
        dynamic_relation_count = 0
        body_counts: dict[str, int] = {}
        for profile in self.profiles:
            state_counts[profile.condition_state] += 1
            relation_counts[profile.relation_kind] += 1
            if profile.uses_dynamic_target:
                dynamic_relation_count += 1
            body_counts[profile.source_body] = body_counts.get(profile.source_body, 0) + 1

        if self.static_target_count != state_counts[TransitConditionState.STATIC_TARGET]:
            raise ValueError("TransitChartConditionProfile invariant failed: static_target_count must match profiles")
        if self.dynamic_target_count != state_counts[TransitConditionState.DYNAMIC_TARGET]:
            raise ValueError("TransitChartConditionProfile invariant failed: dynamic_target_count must match profiles")
        if self.boundary_event_count != state_counts[TransitConditionState.BOUNDARY_EVENT]:
            raise ValueError("TransitChartConditionProfile invariant failed: boundary_event_count must match profiles")
        if self.target_crossing_count != relation_counts[TransitRelationKind.TARGET_CROSSING]:
            raise ValueError("TransitChartConditionProfile invariant failed: target_crossing_count must match profiles")
        if self.sign_ingress_count != relation_counts[TransitRelationKind.SIGN_INGRESS]:
            raise ValueError("TransitChartConditionProfile invariant failed: sign_ingress_count must match profiles")
        if self.dynamic_relation_count != dynamic_relation_count:
            raise ValueError("TransitChartConditionProfile invariant failed: dynamic_relation_count must match profiles")

        ranked = tuple(
            body for body, _count in sorted(body_counts.items(), key=lambda item: (-item[1], item[0]))
        )
        weakest_ranked = tuple(
            body for body, _count in sorted(body_counts.items(), key=lambda item: (item[1], item[0]))
        )
        if self.strongest_bodies != ranked[: len(self.strongest_bodies)]:
            raise ValueError("TransitChartConditionProfile invariant failed: strongest_bodies must match derived ranking")
        if self.weakest_bodies != weakest_ranked[: len(self.weakest_bodies)]:
            raise ValueError("TransitChartConditionProfile invariant failed: weakest_bodies must match derived ranking")

    @property
    def profile_count(self) -> int:
        """Return the number of aggregated condition profiles."""

        return len(self.profiles)

    @property
    def strongest_count(self) -> int:
        """Return the number of strongest bodies reported."""

        return len(self.strongest_bodies)

    @property
    def weakest_count(self) -> int:
        """Return the number of weakest bodies reported."""

        return len(self.weakest_bodies)


class TransitConditionNetworkNodeKind(StrEnum):
    """Node kinds for the derived transit relation network."""

    BODY = "body"
    TARGET = "target"


@dataclass(slots=True)
class TransitConditionNetworkNode:
    """One node in the derived transit relation / condition network."""

    node_id: str
    node_kind: TransitConditionNetworkNodeKind
    name: str
    incoming_count: int
    outgoing_count: int
    total_degree: int

    def __post_init__(self) -> None:
        if not self.node_id:
            raise ValueError("TransitConditionNetworkNode invariant failed: node_id must not be empty")
        if not self.name:
            raise ValueError("TransitConditionNetworkNode invariant failed: name must not be empty")
        if self.incoming_count < 0 or self.outgoing_count < 0:
            raise ValueError("TransitConditionNetworkNode invariant failed: degree counts must be non-negative")
        if self.total_degree != self.incoming_count + self.outgoing_count:
            raise ValueError("TransitConditionNetworkNode invariant failed: total_degree must equal incoming plus outgoing")


@dataclass(slots=True)
class TransitConditionNetworkEdge:
    """One directed edge in the derived transit relation / condition network."""

    source_node_id: str
    target_node_id: str
    relation_kind: TransitRelationKind
    relation_basis: TransitRelationBasis
    condition_state: TransitConditionState
    uses_dynamic_target: bool

    def __post_init__(self) -> None:
        if not self.source_node_id or not self.target_node_id:
            raise ValueError("TransitConditionNetworkEdge invariant failed: endpoint ids must not be empty")
        if self.source_node_id == self.target_node_id:
            raise ValueError("TransitConditionNetworkEdge invariant failed: self-edges are not allowed")
        if self.relation_kind is TransitRelationKind.SIGN_INGRESS:
            if self.relation_basis is not TransitRelationBasis.SIGN_BOUNDARY:
                raise ValueError("TransitConditionNetworkEdge invariant failed: sign ingress must use sign_boundary basis")
            if self.condition_state is not TransitConditionState.BOUNDARY_EVENT:
                raise ValueError("TransitConditionNetworkEdge invariant failed: sign ingress must use boundary_event state")
            if self.uses_dynamic_target:
                raise ValueError("TransitConditionNetworkEdge invariant failed: sign ingress must not be dynamic")


@dataclass(slots=True)
class TransitConditionNetworkProfile:
    """Derived network over transit bodies and their reached targets/signs."""

    nodes: tuple[TransitConditionNetworkNode, ...]
    edges: tuple[TransitConditionNetworkEdge, ...]
    body_node_count: int
    target_node_count: int
    target_crossing_edge_count: int
    sign_ingress_edge_count: int
    dynamic_edge_count: int
    isolated_nodes: tuple[str, ...]
    most_connected_nodes: tuple[str, ...]

    def __post_init__(self) -> None:
        if self.nodes != tuple(sorted(self.nodes, key=lambda node: node.node_id)):
            raise ValueError("TransitConditionNetworkProfile invariant failed: nodes must be deterministically ordered")
        if self.edges != tuple(sorted(self.edges, key=_transit_network_edge_sort_key)):
            raise ValueError("TransitConditionNetworkProfile invariant failed: edges must be deterministically ordered")

        node_ids = {node.node_id for node in self.nodes}
        if len(node_ids) != len(self.nodes):
            raise ValueError("TransitConditionNetworkProfile invariant failed: node ids must be unique")
        for edge in self.edges:
            if edge.source_node_id not in node_ids or edge.target_node_id not in node_ids:
                raise ValueError("TransitConditionNetworkProfile invariant failed: edges must reference existing nodes")

        body_count = sum(1 for node in self.nodes if node.node_kind is TransitConditionNetworkNodeKind.BODY)
        target_count = sum(1 for node in self.nodes if node.node_kind is TransitConditionNetworkNodeKind.TARGET)
        if self.body_node_count != body_count:
            raise ValueError("TransitConditionNetworkProfile invariant failed: body_node_count must match nodes")
        if self.target_node_count != target_count:
            raise ValueError("TransitConditionNetworkProfile invariant failed: target_node_count must match nodes")

        edge_counts = {
            TransitRelationKind.TARGET_CROSSING: 0,
            TransitRelationKind.SIGN_INGRESS: 0,
        }
        dynamic_count = 0
        incoming: dict[str, int] = {node.node_id: 0 for node in self.nodes}
        outgoing: dict[str, int] = {node.node_id: 0 for node in self.nodes}
        for edge in self.edges:
            edge_counts[edge.relation_kind] += 1
            if edge.uses_dynamic_target:
                dynamic_count += 1
            outgoing[edge.source_node_id] += 1
            incoming[edge.target_node_id] += 1
        if self.target_crossing_edge_count != edge_counts[TransitRelationKind.TARGET_CROSSING]:
            raise ValueError("TransitConditionNetworkProfile invariant failed: target_crossing_edge_count must match edges")
        if self.sign_ingress_edge_count != edge_counts[TransitRelationKind.SIGN_INGRESS]:
            raise ValueError("TransitConditionNetworkProfile invariant failed: sign_ingress_edge_count must match edges")
        if self.dynamic_edge_count != dynamic_count:
            raise ValueError("TransitConditionNetworkProfile invariant failed: dynamic_edge_count must match edges")

        for node in self.nodes:
            if node.incoming_count != incoming[node.node_id] or node.outgoing_count != outgoing[node.node_id]:
                raise ValueError("TransitConditionNetworkProfile invariant failed: node degree counts must match edges")

        isolated = tuple(node.node_id for node in self.nodes if node.total_degree == 0)
        if self.isolated_nodes != isolated:
            raise ValueError("TransitConditionNetworkProfile invariant failed: isolated_nodes must match nodes")
        ranked = tuple(
            node.node_id for node in sorted(self.nodes, key=lambda node: (-node.total_degree, node.node_id))
        )
        if self.most_connected_nodes != ranked[: len(self.most_connected_nodes)]:
            raise ValueError("TransitConditionNetworkProfile invariant failed: most_connected_nodes must match ranking")

    @property
    def node_count(self) -> int:
        return len(self.nodes)

    @property
    def edge_count(self) -> int:
        return len(self.edges)


@dataclass(slots=True, frozen=True)
class TransitSearchPolicy:
    """
    Explicit doctrine for longitude-crossing and ingress search cadence.

    This governs local search cadence and solver tolerance only. It does not
    imply stronger astronomical accuracy than the delegated longitude engines.
    """

    step_days_override: float | None = None
    solver_tolerance_days: float = 1e-6


@dataclass(slots=True, frozen=True)
class ReturnSearchPolicy:
    """
    Explicit doctrine for body-return search windows and cadence.

    Per-body overrides are expressed as ordered ``(body, max_days)`` pairs so
    policy remains deterministic and inspectable.
    """

    step_days_override: float | None = None
    default_max_days: float | None = None
    per_body_max_days: tuple[tuple[str, float], ...] = ()
    solver_tolerance_days: float = 1e-6


@dataclass(slots=True, frozen=True)
class SyzygySearchPolicy:
    """Explicit doctrine for New Moon / Full Moon / prenatal syzygy search."""

    scan_step_days: float = 1.0
    solver_tolerance_days: float = 1e-6
    max_synodic_multiple: float = 1.1


@dataclass(slots=True, frozen=True)
class TransitComputationPolicy:
    """
    Lean backend policy surface for the transit subsystem.

    The default policy preserves current behavior exactly. Policy governs search
    doctrine and wrapper search envelopes, not the delegated longitude engines.
    """

    transit: TransitSearchPolicy = field(default_factory=TransitSearchPolicy)
    ingress: TransitSearchPolicy = field(default_factory=TransitSearchPolicy)
    returns: ReturnSearchPolicy = field(default_factory=ReturnSearchPolicy)
    syzygy: SyzygySearchPolicy = field(default_factory=SyzygySearchPolicy)


@dataclass(slots=True)
class LongitudeResolutionClassification:
    """Typed classification for preserved transit target-resolution truth."""

    target_kind: TransitTargetKind
    resolved_name: str

    def __post_init__(self) -> None:
        if not self.resolved_name:
            raise ValueError("LongitudeResolutionClassification invariant failed: resolved_name must not be empty")


@dataclass(slots=True)
class CrossingSearchClassification:
    """Typed classification for preserved transit search truth."""

    search_kind: TransitSearchKind
    wrapper_kind: TransitWrapperKind
    uses_bisection: bool
    uses_dynamic_target: bool

    def __post_init__(self) -> None:
        if not isinstance(self.uses_bisection, bool) or not isinstance(self.uses_dynamic_target, bool):
            raise ValueError("CrossingSearchClassification invariant failed: boolean flags must be bool")


@dataclass(slots=True)
class TransitComputationClassification:
    """Lean typed classification over preserved transit computation truth."""

    body: str
    target: LongitudeResolutionClassification
    search: CrossingSearchClassification

    def __post_init__(self) -> None:
        if not self.body:
            raise ValueError("TransitComputationClassification invariant failed: body must not be empty")


@dataclass(slots=True)
class IngressComputationClassification:
    """Lean typed classification over preserved ingress computation truth."""

    body: str
    sign: str
    search: CrossingSearchClassification

    def __post_init__(self) -> None:
        if not self.body:
            raise ValueError("IngressComputationClassification invariant failed: body must not be empty")
        if self.search.search_kind is not TransitSearchKind.SIGN_INGRESS:
            raise ValueError("IngressComputationClassification invariant failed: search_kind must be sign_ingress")


@dataclass(slots=True)
class LongitudeResolutionTruth:
    """
    Preserved target-resolution truth for one transit computation.

    This preserves how a target longitude was resolved at a specific Julian Day.
    It records delegated source kind and resolved longitude, but does not claim
    independent astronomical accuracy beyond the delegated longitude engines.
    """

    requested_spec: str | float
    resolved_kind: str
    resolved_name: str
    jd_ut: float
    longitude: float

    def __post_init__(self) -> None:
        if self.resolved_kind not in {kind.value for kind in TransitTargetKind}:
            raise ValueError("LongitudeResolutionTruth invariant failed: resolved_kind must be supported")
        if not self.resolved_name:
            raise ValueError("LongitudeResolutionTruth invariant failed: resolved_name must not be empty")
        if not math.isfinite(self.jd_ut):
            raise ValueError("LongitudeResolutionTruth invariant failed: jd_ut must be finite")
        if not math.isfinite(self.longitude):
            raise ValueError("LongitudeResolutionTruth invariant failed: longitude must be finite")


@dataclass(slots=True)
class CrossingSearchTruth:
    """
    Preserved search/bracketing truth for one detected longitude crossing.

    This preserves local solver state such as scan step, bracketing interval,
    and bisection tolerance. It describes search precision only. It does not
    state a stronger end-to-end model accuracy than the delegated longitude
    sources justify.
    """

    search_start_jd_ut: float
    search_end_jd_ut: float
    step_days: float
    bracket_start_jd_ut: float
    bracket_end_jd_ut: float
    crossing_jd_ut: float
    solver_tolerance_days: float

    def __post_init__(self) -> None:
        values = (
            self.search_start_jd_ut,
            self.search_end_jd_ut,
            self.step_days,
            self.bracket_start_jd_ut,
            self.bracket_end_jd_ut,
            self.crossing_jd_ut,
            self.solver_tolerance_days,
        )
        if not all(math.isfinite(value) for value in values):
            raise ValueError("CrossingSearchTruth invariant failed: all values must be finite")
        if self.step_days <= 0:
            raise ValueError("CrossingSearchTruth invariant failed: step_days must be positive")
        if self.solver_tolerance_days <= 0:
            raise ValueError("CrossingSearchTruth invariant failed: solver_tolerance_days must be positive")
        if self.search_start_jd_ut > self.search_end_jd_ut:
            raise ValueError("CrossingSearchTruth invariant failed: search interval must be ordered")
        if self.bracket_start_jd_ut > self.bracket_end_jd_ut:
            raise ValueError("CrossingSearchTruth invariant failed: bracket interval must be ordered")
        if not (self.bracket_start_jd_ut <= self.crossing_jd_ut <= self.bracket_end_jd_ut):
            raise ValueError("CrossingSearchTruth invariant failed: crossing_jd_ut must lie inside bracket")


@dataclass(slots=True)
class TransitComputationTruth:
    """
    Preserved doctrinal/computational truth for one transit crossing.

    This is Phase 1 truth preservation only. It records how the target was
    resolved and how the crossing was bracketed, without altering transit
    semantics or overclaiming numerical accuracy beyond delegated engines.
    """

    body: str
    requested_target: str | float
    direction_filter: str
    search_motion: str
    target_truth: LongitudeResolutionTruth
    search_truth: CrossingSearchTruth

    def __post_init__(self) -> None:
        if not self.body:
            raise ValueError("TransitComputationTruth invariant failed: body must not be empty")
        if self.direction_filter not in {"direct", "retrograde", "either"}:
            raise ValueError("TransitComputationTruth invariant failed: direction_filter must be supported")
        if self.search_motion not in {"forward", "backward"}:
            raise ValueError("TransitComputationTruth invariant failed: search_motion must be supported")


@dataclass(slots=True)
class IngressComputationTruth:
    """
    Preserved doctrinal/computational truth for one ingress event.

    This records the boundary sign and longitude plus the search bracket that
    produced the ingress, while preserving current ingress semantics intact.
    """

    body: str
    sign: str
    boundary_longitude: float
    search_truth: CrossingSearchTruth

    def __post_init__(self) -> None:
        if not self.body:
            raise ValueError("IngressComputationTruth invariant failed: body must not be empty")
        if self.sign not in SIGNS:
            raise ValueError("IngressComputationTruth invariant failed: sign must be valid")
        if not math.isfinite(self.boundary_longitude):
            raise ValueError("IngressComputationTruth invariant failed: boundary_longitude must be finite")


def _classify_resolution_truth(
    truth: LongitudeResolutionTruth,
) -> LongitudeResolutionClassification:
    """Classify preserved target-resolution truth without changing meaning."""

    return LongitudeResolutionClassification(
        target_kind=TransitTargetKind(truth.resolved_kind),
        resolved_name=truth.resolved_name,
    )


def _classify_transit_computation_truth(
    truth: TransitComputationTruth,
    *,
    wrapper_kind: TransitWrapperKind,
) -> TransitComputationClassification:
    """Classify preserved transit computation truth without changing semantics."""

    return TransitComputationClassification(
        body=truth.body,
        target=_classify_resolution_truth(truth.target_truth),
        search=CrossingSearchClassification(
            search_kind=TransitSearchKind.LONGITUDE_CROSSING,
            wrapper_kind=wrapper_kind,
            uses_bisection=True,
            uses_dynamic_target=truth.target_truth.resolved_kind != "numeric_longitude",
        ),
    )


def _classify_ingress_computation_truth(
    truth: IngressComputationTruth,
) -> IngressComputationClassification:
    """Classify preserved ingress computation truth without changing semantics."""

    return IngressComputationClassification(
        body=truth.body,
        sign=truth.sign,
        search=CrossingSearchClassification(
            search_kind=TransitSearchKind.SIGN_INGRESS,
            wrapper_kind=TransitWrapperKind.INGRESS,
            uses_bisection=True,
            uses_dynamic_target=False,
        ),
    )


def _build_transit_relation(truth: TransitComputationTruth) -> TransitRelation:
    """Formalize the already-computed body-to-target transit relation."""

    target_kind = TransitTargetKind(truth.target_truth.resolved_kind)
    return TransitRelation(
        source_body=truth.body,
        relation_kind=TransitRelationKind.TARGET_CROSSING,
        basis=TransitRelationBasis(target_kind.value),
        target_name=truth.target_truth.resolved_name,
        target_longitude=truth.target_truth.longitude,
        is_dynamic_target=target_kind is not TransitTargetKind.NUMERIC_LONGITUDE,
    )


def _build_ingress_relation(truth: IngressComputationTruth) -> TransitRelation:
    """Formalize the already-computed body-to-sign-boundary ingress relation."""

    return TransitRelation(
        source_body=truth.body,
        relation_kind=TransitRelationKind.SIGN_INGRESS,
        basis=TransitRelationBasis.SIGN_BOUNDARY,
        target_name=truth.sign,
        target_longitude=truth.boundary_longitude,
        is_dynamic_target=False,
    )


def _build_transit_condition_profile(
    classification: TransitComputationClassification,
    relation: TransitRelation,
) -> TransitConditionProfile:
    """Integrate preserved transit truth into one structural event profile."""

    return TransitConditionProfile(
        source_body=classification.body,
        wrapper_kind=classification.search.wrapper_kind,
        search_kind=classification.search.search_kind,
        relation_kind=relation.relation_kind,
        relation_basis=relation.basis,
        target_kind=classification.target.target_kind,
        uses_dynamic_target=classification.search.uses_dynamic_target,
        condition_state=(
            TransitConditionState.DYNAMIC_TARGET
            if classification.search.uses_dynamic_target
            else TransitConditionState.STATIC_TARGET
        ),
    )


def _build_ingress_condition_profile(
    classification: IngressComputationClassification,
    relation: TransitRelation,
) -> TransitConditionProfile:
    """Integrate preserved ingress truth into one structural event profile."""

    return TransitConditionProfile(
        source_body=classification.body,
        wrapper_kind=classification.search.wrapper_kind,
        search_kind=classification.search.search_kind,
        relation_kind=relation.relation_kind,
        relation_basis=relation.basis,
        target_kind=None,
        uses_dynamic_target=classification.search.uses_dynamic_target,
        condition_state=TransitConditionState.BOUNDARY_EVENT,
    )


def _condition_profile_sort_key(profile: TransitConditionProfile) -> tuple[str, str, str, str, str]:
    """Deterministic ordering key for transit condition profiles."""

    return (
        profile.source_body,
        profile.wrapper_kind.value,
        profile.search_kind.value,
        profile.relation_kind.value,
        profile.relation_basis.value,
    )


def _transit_network_target_node_id(relation: TransitRelation) -> str:
    """Build a deterministic target-node id from preserved relation truth."""

    if relation.relation_kind is TransitRelationKind.SIGN_INGRESS:
        return f"target:sign:{relation.target_name}"
    return f"target:{relation.basis.value}:{relation.target_name}"


def _transit_network_edge_sort_key(
    edge: TransitConditionNetworkEdge,
) -> tuple[str, str, str, str, str]:
    """Deterministic ordering key for transit network edges."""

    return (
        edge.source_node_id,
        edge.target_node_id,
        edge.relation_kind.value,
        edge.relation_basis.value,
        edge.condition_state.value,
    )

@dataclass(slots=True, frozen=True)
class TransitEvent:
    """
    RITE: The Transit Event Vessel

    THEOREM: Governs the storage of a single moment when a body crosses an exact
    ecliptic longitude.

    RITE OF PURPOSE:
        TransitEvent is the authoritative data vessel for a single longitude-crossing
        event produced by the Transit Engine. It captures the body name, the target
        longitude crossed, the Julian Day of crossing, and the direction of motion.
        Without it, callers would receive unstructured tuples with no field-level
        guarantees. It exists to give every higher-level consumer a single, named,
        immutable record of each transit crossing.

    LAW OF OPERATION:
        Responsibilities:
            - Store a single transit crossing as named, typed fields
            - Expose UTC datetime and CalendarDateTime views via read-only properties
            - Serve as the return type of next_transit() and find_transits()
        Non-responsibilities:
            - Computing transit times (delegates to next_transit / find_transits)
            - Resolving body positions (delegates to planets / nodes / asteroids)
            - Converting Julian Days to display strings (delegates to julian)
        Dependencies:
            - Populated by next_transit() and find_transits()
            - datetime_utc delegates to datetime_from_jd()
            - calendar_utc delegates to calendar_datetime_from_jd()
        Structural invariants:
            - longitude is in [0, 360)
            - direction is 'direct' or 'retrograde'
        Behavioral invariants:
            - All consumers treat TransitEvent fields as read-only after construction

    Canon: None (No applicable canon)

    [MACHINE_CONTRACT v1]
    {
      "scope": "class",
      "id": "moira.transits.TransitEvent",
      "risk": "high",
      "api": {
        "frozen": ["body", "longitude", "jd_ut", "direction"],
        "internal": ["datetime_utc", "calendar_utc"]
      },
      "state": {"mutable": false, "owners": ["next_transit", "find_transits"]},
      "effects": {
        "signals_emitted": [],
        "io": []
      },
      "concurrency": {"thread": "pure_computation", "cross_thread_calls": "safe_read_only"},
      "failures": {"policy": "raise"},
      "succession": {"stance": "terminal"},
      "agent": {"autofix": "allowed", "requires_human_for": ["api_change"]}
    }
    [/MACHINE_CONTRACT]
    """
    body:        str
    longitude:   float        # the target longitude that was crossed
    jd_ut:       float        # Julian Day of crossing
    direction:   str          # 'direct' or 'retrograde'
    computation_truth: TransitComputationTruth | None = None
    classification: TransitComputationClassification | None = None
    relation: TransitRelation | None = None
    condition_profile: TransitConditionProfile | None = None

    def __post_init__(self) -> None:
        if not self.body:
            raise ValueError("TransitEvent invariant failed: body must not be empty")
        if not math.isfinite(self.longitude):
            raise ValueError("TransitEvent invariant failed: longitude must be finite")
        if not math.isfinite(self.jd_ut):
            raise ValueError("TransitEvent invariant failed: jd_ut must be finite")
        if self.direction not in {"direct", "retrograde"}:
            raise ValueError("TransitEvent invariant failed: direction must be supported")
        if self.computation_truth is not None:
            if self.computation_truth.body != self.body:
                raise ValueError("TransitEvent invariant failed: computation_truth body must match body")
            if self.computation_truth.target_truth.longitude != self.longitude:
                raise ValueError("TransitEvent invariant failed: computation_truth target longitude must match longitude")
            if self.computation_truth.search_truth.crossing_jd_ut != self.jd_ut:
                raise ValueError("TransitEvent invariant failed: computation_truth crossing_jd_ut must match jd_ut")
        if self.classification is not None:
            if self.classification.body != self.body:
                raise ValueError("TransitEvent invariant failed: classification body must match body")
        if self.relation is not None:
            if self.relation.source_body != self.body:
                raise ValueError("TransitEvent invariant failed: relation source_body must match body")
            if self.relation.relation_kind is not TransitRelationKind.TARGET_CROSSING:
                raise ValueError("TransitEvent invariant failed: relation_kind must be target_crossing")
            if self.relation.target_longitude != self.longitude:
                raise ValueError("TransitEvent invariant failed: relation target_longitude must match longitude")
        if self.computation_truth is not None and self.classification is not None:
            if self.classification.target.target_kind.value != self.computation_truth.target_truth.resolved_kind:
                raise ValueError("TransitEvent invariant failed: classification target kind must match computation truth")
        if self.computation_truth is not None and self.relation is not None:
            if self.relation.target_name != self.computation_truth.target_truth.resolved_name:
                raise ValueError("TransitEvent invariant failed: relation target_name must match computation truth")
            if self.relation.basis.value != self.computation_truth.target_truth.resolved_kind:
                raise ValueError("TransitEvent invariant failed: relation basis must match computation truth")
        if self.classification is not None and self.relation is not None:
            if self.relation.basis.value != self.classification.target.target_kind.value:
                raise ValueError("TransitEvent invariant failed: relation basis must match classification target kind")
        if self.condition_profile is not None:
            if self.condition_profile.source_body != self.body:
                raise ValueError("TransitEvent invariant failed: condition_profile source_body must match body")
        if self.classification is not None and self.condition_profile is not None:
            if self.condition_profile.wrapper_kind is not self.classification.search.wrapper_kind:
                raise ValueError("TransitEvent invariant failed: condition_profile wrapper_kind must match classification")
            if self.condition_profile.target_kind is not self.classification.target.target_kind:
                raise ValueError("TransitEvent invariant failed: condition_profile target_kind must match classification")
        if self.relation is not None and self.condition_profile is not None:
            if self.condition_profile.relation_kind is not self.relation.relation_kind:
                raise ValueError("TransitEvent invariant failed: condition_profile relation_kind must match relation")
            if self.condition_profile.relation_basis is not self.relation.basis:
                raise ValueError("TransitEvent invariant failed: condition_profile relation_basis must match relation")

    @property
    def datetime_utc(self) -> datetime:
        return datetime_from_jd(self.jd_ut)

    @property
    def calendar_utc(self) -> CalendarDateTime:
        return calendar_datetime_from_jd(self.jd_ut)

    def __repr__(self) -> str:
        return (f"{self.body} at {self.longitude:.4f}°  "
                f"{format_jd_utc(self.jd_ut)}  "
                f"({self.direction})")

    @property
    def target_kind(self) -> TransitTargetKind | None:
        """Return the typed target kind when classification is available."""

        if self.classification is not None:
            return self.classification.target.target_kind
        if self.computation_truth is not None:
            return TransitTargetKind(self.computation_truth.target_truth.resolved_kind)
        return None

    @property
    def search_kind(self) -> TransitSearchKind | None:
        """Return the typed search kind when classification is available."""

        if self.classification is not None:
            return self.classification.search.search_kind
        return None

    @property
    def wrapper_kind(self) -> TransitWrapperKind | None:
        """Return the typed wrapper kind when classification is available."""

        if self.classification is not None:
            return self.classification.search.wrapper_kind
        return None

    @property
    def search_motion(self) -> str | None:
        """Return the explicit search motion when preserved computation truth is available."""

        if self.computation_truth is not None:
            return self.computation_truth.search_motion
        return None

    @property
    def uses_dynamic_target(self) -> bool | None:
        """Return whether the preserved target was dynamically resolved."""

        if self.classification is not None:
            return self.classification.search.uses_dynamic_target
        return None

    @property
    def relation_kind(self) -> TransitRelationKind | None:
        """Return the explicit relation kind when relation truth is available."""

        if self.relation is not None:
            return self.relation.relation_kind
        return None

    @property
    def relation_basis(self) -> TransitRelationBasis | None:
        """Return the explicit relation basis when relation truth is available."""

        if self.relation is not None:
            return self.relation.basis
        return None

    @property
    def relation_target_name(self) -> str | None:
        """Return the resolved relation target name when relation truth is available."""

        if self.relation is not None:
            return self.relation.target_name
        return None

    @property
    def has_relation(self) -> bool:
        """Return whether explicit relation truth is present."""

        return self.relation is not None

    @property
    def condition_state(self) -> TransitConditionState | None:
        """Return the integrated structural condition state when available."""

        if self.condition_profile is not None:
            return self.condition_profile.condition_state
        return None


@dataclass(slots=True, frozen=True)
class LunarPhaseEvent:
    """Lightweight calendar-facing Moon phase event."""

    phase_type: str
    jd_ut: float
    phase_angle: float

    def __post_init__(self) -> None:
        if not self.phase_type:
            raise ValueError("LunarPhaseEvent invariant failed: phase_type must not be empty")
        if not math.isfinite(self.jd_ut):
            raise ValueError("LunarPhaseEvent invariant failed: jd_ut must be finite")
        if not math.isfinite(self.phase_angle):
            raise ValueError("LunarPhaseEvent invariant failed: phase_angle must be finite")

    @property
    def calendar_utc(self) -> CalendarDateTime:
        return calendar_datetime_from_jd(self.jd_ut)


@dataclass(slots=True, frozen=True)
class IngressEvent:
    """
    RITE: The Ingress Event Vessel

    THEOREM: Governs the storage of a single moment when a body enters a new
    zodiac sign.

    RITE OF PURPOSE:
        IngressEvent is the authoritative data vessel for a single sign-ingress
        event produced by the Transit Engine. It captures the body name, the sign
        entered, the Julian Day of ingress, and the direction of motion. Without it,
        callers would receive unstructured tuples with no field-level guarantees. It
        exists to give every higher-level consumer a single, named, immutable record
        of each sign ingress.

    LAW OF OPERATION:
        Responsibilities:
            - Store a single sign ingress as named, typed fields
            - Expose the crossed boundary longitude via sign_longitude property
            - Expose UTC datetime and CalendarDateTime views via read-only properties
            - Serve as the return type of find_ingresses()
        Non-responsibilities:
            - Computing ingress times (delegates to find_ingresses)
            - Resolving body positions (delegates to planets)
            - Converting Julian Days to display strings (delegates to julian)
        Dependencies:
            - Populated by find_ingresses()
            - sign_longitude resolves from computation truth when available
        Structural invariants:
            - sign is a valid member of SIGNS
            - direction is 'direct' or 'retrograde'
        Behavioral invariants:
            - All consumers treat IngressEvent fields as read-only after construction

    Canon: None (No applicable canon)

    [MACHINE_CONTRACT v1]
    {
      "scope": "class",
      "id": "moira.transits.IngressEvent",
      "risk": "high",
      "api": {
        "frozen": ["body", "sign", "jd_ut", "direction"],
        "internal": ["sign_longitude", "datetime_utc", "calendar_utc"]
      },
      "state": {"mutable": false, "owners": ["find_ingresses"]},
      "effects": {
        "signals_emitted": [],
        "io": []
      },
      "concurrency": {"thread": "pure_computation", "cross_thread_calls": "safe_read_only"},
      "failures": {"policy": "raise"},
      "succession": {"stance": "terminal"},
      "agent": {"autofix": "allowed", "requires_human_for": ["api_change"]}
    }
    [/MACHINE_CONTRACT]
    """
    body:        str
    sign:        str          # sign being entered
    jd_ut:       float
    direction:   str          # 'direct' or 'retrograde'
    computation_truth: IngressComputationTruth | None = None
    classification: IngressComputationClassification | None = None
    relation: TransitRelation | None = None
    condition_profile: TransitConditionProfile | None = None

    def __post_init__(self) -> None:
        if not self.body:
            raise ValueError("IngressEvent invariant failed: body must not be empty")
        if self.sign not in SIGNS:
            raise ValueError("IngressEvent invariant failed: sign must be valid")
        if not math.isfinite(self.jd_ut):
            raise ValueError("IngressEvent invariant failed: jd_ut must be finite")
        if self.direction not in {"direct", "retrograde"}:
            raise ValueError("IngressEvent invariant failed: direction must be supported")
        if self.computation_truth is not None:
            if self.computation_truth.body != self.body:
                raise ValueError("IngressEvent invariant failed: computation_truth body must match body")
            if self.computation_truth.sign != self.sign:
                raise ValueError("IngressEvent invariant failed: computation_truth sign must match sign")
            if self.computation_truth.search_truth.crossing_jd_ut != self.jd_ut:
                raise ValueError("IngressEvent invariant failed: computation_truth crossing_jd_ut must match jd_ut")
        if self.classification is not None:
            if self.classification.body != self.body:
                raise ValueError("IngressEvent invariant failed: classification body must match body")
            if self.classification.sign != self.sign:
                raise ValueError("IngressEvent invariant failed: classification sign must match sign")
        if self.relation is not None:
            if self.relation.source_body != self.body:
                raise ValueError("IngressEvent invariant failed: relation source_body must match body")
            if self.relation.relation_kind is not TransitRelationKind.SIGN_INGRESS:
                raise ValueError("IngressEvent invariant failed: relation_kind must be sign_ingress")
            if self.relation.target_name != self.sign:
                raise ValueError("IngressEvent invariant failed: relation target_name must match sign")
            if self.relation.target_longitude != self.sign_longitude:
                raise ValueError("IngressEvent invariant failed: relation target_longitude must match sign_longitude")
        if self.computation_truth is not None and self.classification is not None:
            if self.classification.search.search_kind is not TransitSearchKind.SIGN_INGRESS:
                raise ValueError("IngressEvent invariant failed: classification search_kind must be sign_ingress")
        if self.computation_truth is not None and self.relation is not None:
            if self.relation.target_longitude != self.computation_truth.boundary_longitude:
                raise ValueError("IngressEvent invariant failed: relation target_longitude must match computation truth")
        if self.classification is not None and self.relation is not None:
            if self.relation.basis is not TransitRelationBasis.SIGN_BOUNDARY:
                raise ValueError("IngressEvent invariant failed: relation basis must be sign_boundary")
        if self.condition_profile is not None:
            if self.condition_profile.source_body != self.body:
                raise ValueError("IngressEvent invariant failed: condition_profile source_body must match body")
        if self.classification is not None and self.condition_profile is not None:
            if self.condition_profile.wrapper_kind is not self.classification.search.wrapper_kind:
                raise ValueError("IngressEvent invariant failed: condition_profile wrapper_kind must match classification")
        if self.relation is not None and self.condition_profile is not None:
            if self.condition_profile.relation_kind is not self.relation.relation_kind:
                raise ValueError("IngressEvent invariant failed: condition_profile relation_kind must match relation")
            if self.condition_profile.relation_basis is not self.relation.basis:
                raise ValueError("IngressEvent invariant failed: condition_profile relation_basis must match relation")

    @property
    def sign_longitude(self) -> float:
        if self.computation_truth is not None:
            return float(self.computation_truth.boundary_longitude)
        idx = SIGNS.index(self.sign)
        return float(idx * 30)

    @property
    def datetime_utc(self) -> datetime:
        return datetime_from_jd(self.jd_ut)

    @property
    def calendar_utc(self) -> CalendarDateTime:
        return calendar_datetime_from_jd(self.jd_ut)

    def __repr__(self) -> str:
        arrow = "→" if self.direction == "direct" else "←"
        return (f"{self.body} {arrow} {self.sign}  "
                f"{format_jd_utc(self.jd_ut)}")

    @property
    def search_kind(self) -> TransitSearchKind | None:
        """Return the typed search kind when classification is available."""

        if self.classification is not None:
            return self.classification.search.search_kind
        return None

    @property
    def wrapper_kind(self) -> TransitWrapperKind | None:
        """Return the typed wrapper kind when classification is available."""

        if self.classification is not None:
            return self.classification.search.wrapper_kind
        return None

    @property
    def relation_kind(self) -> TransitRelationKind | None:
        """Return the explicit relation kind when relation truth is available."""

        if self.relation is not None:
            return self.relation.relation_kind
        return None

    @property
    def relation_basis(self) -> TransitRelationBasis | None:
        """Return the explicit relation basis when relation truth is available."""

        if self.relation is not None:
            return self.relation.basis
        return None

    @property
    def has_relation(self) -> bool:
        """Return whether explicit relation truth is present."""

        return self.relation is not None

    @property
    def condition_state(self) -> TransitConditionState | None:
        """Return the integrated structural condition state when available."""

        if self.condition_profile is not None:
            return self.condition_profile.condition_state
        return None


# ---------------------------------------------------------------------------
# Low-level longitude sampler
# ---------------------------------------------------------------------------

def _resolve_longitude(spec: str | float, jd: float, reader: SpkReader) -> float:
    """
    Resolve a transit source/target specification to a tropical longitude.

    Supports:
    - numeric longitudes
    - planetary body names
    - catalogued asteroid and comet names, including family-qualified names
    - True Node / Mean Node / Lilith / True Lilith
    - named fixed stars resolvable by star_at()
    """
    return _resolve_longitude_truth(spec, jd, reader).longitude


def _resolve_longitude_truth(
    spec: str | float,
    jd: float,
    reader: SpkReader,
) -> LongitudeResolutionTruth:
    """Resolve a target specification and preserve how it was obtained."""

    _require_finite_jd(jd, "jd")

    if isinstance(spec, (int, float)):
        if not math.isfinite(float(spec)):
            raise ValueError("Transit input target longitude must be finite")
        return LongitudeResolutionTruth(
            requested_spec=spec,
            resolved_kind="numeric_longitude",
            resolved_name=f"{float(spec) % 360.0:.12f}",
            jd_ut=jd,
            longitude=float(spec) % 360.0,
        )

    name = str(spec).strip()
    if not name:
        raise ValueError("Transit input target specification must not be empty")

    canonical_planet = next(
        (body for body in Body.ALL_PLANETS if body.lower() == name.lower()),
        None,
    )
    if canonical_planet is not None:
        longitude = _native_default_apparent_longitude(canonical_planet, jd, reader)
        if longitude is None:
            longitude = planet_at(canonical_planet, jd, reader=reader).longitude
        return LongitudeResolutionTruth(
            requested_spec=spec,
            resolved_kind="planet",
            resolved_name=canonical_planet,
            jd_ut=jd,
            longitude=longitude,
        )

    if name == Body.TRUE_NODE:
        longitude = _true_node_longitude(reader, _ut1_to_ephemeris_tt(jd, reader))
        return LongitudeResolutionTruth(spec, "node", name, jd, longitude)
    if name == Body.MEAN_NODE:
        return LongitudeResolutionTruth(spec, "node", name, jd, mean_node(jd).longitude)
    if name == Body.LILITH:
        return LongitudeResolutionTruth(spec, "lilith", name, jd, mean_lilith(jd).longitude)
    if name == Body.TRUE_LILITH:
        return LongitudeResolutionTruth(spec, "lilith", name, jd, true_lilith(jd, reader=reader).longitude)

    small_body = resolve_small_body_identity(name)
    if small_body is not None:
        try:
            longitude = planet_at(small_body.qualified_name, jd, reader=reader).longitude
        except KeyError as exc:
            # The reader's own error names only NAIF segment numbers.
            raise KeyError(
                f"No loaded small-body kernel has {small_body.qualified_name} at this date; "
                "install the small-body kernel to use it"
            ) from exc
        return LongitudeResolutionTruth(
            requested_spec=spec,
            resolved_kind=small_body.family,
            resolved_name=small_body.qualified_name,
            jd_ut=jd,
            longitude=longitude,
        )

    try:
        return LongitudeResolutionTruth(
            requested_spec=spec,
            resolved_kind="fixed_star",
            resolved_name=name,
            jd_ut=jd,
            longitude=star_at(name, _ut1_to_ephemeris_tt(jd, reader), product="apparent", reader=reader).longitude,
        )
    except Exception as exc:
        raise ValueError(f"Transit target specification could not be resolved: {name}") from exc


def _lon(body: str | float, jd: float, reader: SpkReader) -> float:
    return _resolve_longitude(body, jd, reader)


def _signed_diff(a: float, b: float) -> float:
    """Signed angular difference a − b, normalised to (−180, +180]."""
    return (a - b + 180.0) % 360.0 - 180.0


def _validate_policy(policy: TransitComputationPolicy | None) -> TransitComputationPolicy:
    """Validate and normalize transit computation policy."""

    if policy is None:
        return TransitComputationPolicy()
    if not isinstance(policy, TransitComputationPolicy):
        raise ValueError("Transit computation policy must be a TransitComputationPolicy")

    if policy.transit.step_days_override is not None and policy.transit.step_days_override <= 0:
        raise ValueError("Transit search policy step_days_override must be positive")
    if policy.transit.solver_tolerance_days <= 0:
        raise ValueError("Transit search policy solver_tolerance_days must be positive")

    if policy.ingress.step_days_override is not None and policy.ingress.step_days_override <= 0:
        raise ValueError("Ingress search policy step_days_override must be positive")
    if policy.ingress.solver_tolerance_days <= 0:
        raise ValueError("Ingress search policy solver_tolerance_days must be positive")

    if policy.returns.step_days_override is not None and policy.returns.step_days_override <= 0:
        raise ValueError("Return search policy step_days_override must be positive")
    if policy.returns.default_max_days is not None and policy.returns.default_max_days <= 0:
        raise ValueError("Return search policy default_max_days must be positive")
    seen_return_bodies: set[str] = set()
    for body, max_days in policy.returns.per_body_max_days:
        if not body:
            raise ValueError("Return search policy per_body_max_days body must not be empty")
        if body in seen_return_bodies:
            raise ValueError("Return search policy per_body_max_days must not contain duplicate bodies")
        if max_days <= 0:
            raise ValueError("Return search policy per_body_max_days values must be positive")
        seen_return_bodies.add(body)

    if policy.syzygy.scan_step_days <= 0:
        raise ValueError("Syzygy search policy scan_step_days must be positive")
    if policy.syzygy.solver_tolerance_days <= 0:
        raise ValueError("Syzygy search policy solver_tolerance_days must be positive")
    if policy.syzygy.max_synodic_multiple <= 0:
        raise ValueError("Syzygy search policy max_synodic_multiple must be positive")

    return policy


def _return_window_days(
    body: str,
    policy: TransitComputationPolicy,
    *,
    jd_start: float | None = None,
    reader: SpkReader | None = None,
) -> float:
    """Resolve the doctrinal return-search window for one body.

    Explicit policy bounds always win. Major planets use their admitted
    sidereal-period scale. Catalogued asteroids and comets derive the same
    search scale from Moira's source-receipted osculating elements at the
    search epoch; that period controls only the bounded search envelope, not
    the geocentric longitude crossing that defines the return itself.
    """

    per_body = dict(policy.returns.per_body_max_days)
    if body in per_body:
        return per_body[body]
    if policy.returns.default_max_days is not None:
        return policy.returns.default_max_days

    canonical_planet = next(
        (candidate for candidate in Body.ALL_PLANETS if candidate.casefold() == body.casefold()),
        None,
    )
    if canonical_planet is not None:
        return _RETURN_SEARCH_DAYS[canonical_planet]

    identity = resolve_small_body_identity(body)
    if identity is None or jd_start is None or reader is None:
        return _DEFAULT_RETURN_SEARCH_DAYS

    from .orbits import OrbitalCenter, OrbitalFrame, osculating_elements

    elements = osculating_elements(
        identity.qualified_name,
        jd_start,
        center=OrbitalCenter.SUN,
        frame=OrbitalFrame.J2000_ECLIPTIC,
        reader=reader,
    )
    if elements.orbital_period_days is None:
        return _DEFAULT_RETURN_SEARCH_DAYS
    return max(
        _DEFAULT_RETURN_SEARCH_DAYS,
        elements.orbital_period_days * _RETURN_PERIOD_MULTIPLIER,
    )


def _require_non_empty_body(body: str, label: str = "body") -> None:
    """Fail clearly when a required body identifier is empty."""

    if not isinstance(body, str) or not body.strip():
        raise ValueError(f"Transit input {label} must be a non-empty string")


def _require_finite_jd(value: float, label: str) -> None:
    """Fail clearly when a required Julian Day is not finite."""

    if not math.isfinite(value):
        raise ValueError(f"Transit input {label} must be finite")


def _require_positive(value: float, label: str) -> None:
    """Fail clearly when a required positive scalar is invalid."""

    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"Transit input {label} must be positive and finite")


def _validate_direction(direction: str) -> None:
    """Validate public direction filters consistently."""

    if direction not in {"direct", "retrograde", "either"}:
        raise ValueError("Transit input direction must be 'direct', 'retrograde', or 'either'")


def _validate_search_motion(search_motion: str) -> None:
    """Validate public transit search-motion values consistently."""

    if search_motion not in {"forward", "backward"}:
        raise ValueError("Transit search_motion must be 'forward' or 'backward'")


def _validate_transit_range(jd_start: float, jd_end: float, *, allow_equal: bool = False) -> None:
    """Validate ordered transit search ranges."""

    _require_finite_jd(jd_start, "jd_start")
    _require_finite_jd(jd_end, "jd_end")
    if allow_equal:
        if jd_end < jd_start:
            raise ValueError("Transit input range must be ordered")
    elif jd_end <= jd_start:
        raise ValueError("Transit input range must be strictly increasing")


# ---------------------------------------------------------------------------
# Binary search: find exact crossing of a target longitude
# ---------------------------------------------------------------------------

def _find_crossing(
    body: str,
    target: str | float,
    jd_lo: float,
    jd_hi: float,
    reader: SpkReader,
    tol_days: float = 1e-6,   # ~0.086 seconds
) -> tuple[float, CrossingSearchTruth]:
    """
    Bisect to find when body crosses `target` longitude in [jd_lo, jd_hi].
    Assumes there is exactly one crossing in the interval.
    Returns jd of crossing plus preserved search truth.
    """
    search_start = jd_lo
    search_end = jd_hi
    sign_lo = _signed_diff(_lon(body, jd_lo, reader), _lon(target, jd_lo, reader))
    for _ in range(60):
        jd_mid = (jd_lo + jd_hi) / 2
        if jd_hi - jd_lo < tol_days:
            break
        sign_mid = _signed_diff(_lon(body, jd_mid, reader), _lon(target, jd_mid, reader))
        if sign_lo * sign_mid <= 0:
            jd_hi = jd_mid
        else:
            jd_lo = jd_mid
            sign_lo = sign_mid
    crossing_jd = (jd_lo + jd_hi) / 2
    return crossing_jd, CrossingSearchTruth(
        search_start_jd_ut=search_start,
        search_end_jd_ut=search_end,
        step_days=search_end - search_start,
        bracket_start_jd_ut=jd_lo,
        bracket_end_jd_ut=jd_hi,
        crossing_jd_ut=crossing_jd,
        solver_tolerance_days=tol_days,
    )


def _sun_sidereal_longitude(
    jd_ut: float,
    reader: SpkReader,
    ayanamsa_system: str | UserDefinedAyanamsa,
) -> float:
    """Resolve the Sun's sidereal longitude at *jd_ut* for one ayanamsa system."""

    sun_tropical = planet_at(Body.SUN, jd_ut, reader=reader).longitude
    return tropical_to_sidereal(sun_tropical, jd_ut, system=ayanamsa_system)


def _refine_solar_crossing(
    difference: Callable[[float], float],
    jd_lo: float, jd_hi: float,
    tol_days: float,
) -> tuple[float, float]:
    """Refine an increasing solar-longitude crossing inside a local bracket."""
    for _ in range(60):
        jd_mid = (jd_lo + jd_hi) / 2.0
        if jd_hi - jd_lo <= tol_days or jd_mid in (jd_lo, jd_hi):
            break
        diff_mid = difference(jd_mid)
        if diff_mid == 0.0:
            return jd_mid, jd_mid
        if diff_mid > 0.0:
            jd_hi = jd_mid
        else:
            jd_lo = jd_mid
    return jd_lo, jd_hi


# ---------------------------------------------------------------------------
# Public: find next/previous transit of a body to a longitude
# ---------------------------------------------------------------------------

def next_transit(
    body: str,
    target_lon: str | float,
    jd_start: float,
    direction: str = "either",
    max_days: float = 400.0,
    step_days: float | None = None,
    reader: SpkReader | None = None,
    policy: TransitComputationPolicy | None = None,
    search_motion: str = "forward",
) -> TransitEvent | None:
    """
    Find the next time *body* passes through *target_lon*.

    Parameters
    ----------
    body        : Body.* constant
    target_lon  : target ecliptic longitude (0–360°)
    jd_start    : search start Julian Day (UT)
    direction   : 'direct', 'retrograde', or 'either'
    search_motion: 'forward' (next transit) or 'backward' (previous transit)
    max_days    : maximum search window in days
    step_days   : step size for scanning (auto-selected if None)
    reader      : SpkReader instance

    Returns
    -------
    TransitEvent, or None if not found within max_days
    """
    _require_non_empty_body(body)
    _require_finite_jd(jd_start, "jd_start")
    _validate_direction(direction)
    _validate_search_motion(search_motion)
    _require_positive(max_days, "max_days")
    if step_days is not None:
        _require_positive(step_days, "step_days")
    policy = _validate_policy(policy)  # reject a bad policy before touching the ephemeris
    if isinstance(target_lon, (int, float)) and not math.isfinite(target_lon):
        raise ValueError("Transit input target longitude must be finite")
    if reader is None:
        reader = get_reader()

    # Auto step: fast movers need a small step; slow movers can use larger
    if step_days is None:
        step_days = policy.transit.step_days_override or _auto_step(body)

    jd = jd_start
    scan_step = step_days if search_motion == "forward" else -step_days
    search_start_jd = jd_start if search_motion == "forward" else jd_start - max_days
    search_end_jd = jd_start + max_days if search_motion == "forward" else jd_start
    lon_prev = _lon(body, jd, reader)

    while (jd < jd_start + max_days) if search_motion == "forward" else (jd > jd_start - max_days):
        jd_next = (
            min(jd + scan_step, search_end_jd)
            if search_motion == "forward"
            else max(jd + scan_step, search_start_jd)
        )
        lon_next = _lon(body, jd_next, reader)

        # Check for crossing: signed difference changes sign
        target_prev = _lon(target_lon, jd, reader)
        target_next = _lon(target_lon, jd_next, reader)
        diff_prev = _signed_diff(lon_prev, target_prev)
        diff_next = _signed_diff(lon_next, target_next)

        if (diff_prev * diff_next < 0
                and abs(diff_prev) < 90.0 and abs(diff_next) < 90.0):
            jd_cross, search_truth = _find_crossing(
                body,
                target_lon,
                min(jd, jd_next),
                max(jd, jd_next),
                reader,
                tol_days=policy.transit.solver_tolerance_days,
            )
            # Determine direction from speed at crossing
            lon_before = _lon(body, jd_cross - 0.25, reader)
            lon_after  = _lon(body, jd_cross + 0.25, reader)
            speed = _signed_diff(lon_after, lon_before) / 0.5
            mov = "direct" if speed >= 0 else "retrograde"

            if direction == "either" or direction == mov:
                target_truth = _resolve_longitude_truth(target_lon, jd_cross, reader)
                computation_truth = TransitComputationTruth(
                    body=body,
                    requested_target=target_lon,
                    direction_filter=direction,
                    search_motion=search_motion,
                    target_truth=target_truth,
                    search_truth=CrossingSearchTruth(
                        search_start_jd_ut=search_start_jd,
                        search_end_jd_ut=search_end_jd,
                        step_days=step_days,
                        bracket_start_jd_ut=search_truth.bracket_start_jd_ut,
                        bracket_end_jd_ut=search_truth.bracket_end_jd_ut,
                        crossing_jd_ut=search_truth.crossing_jd_ut,
                        solver_tolerance_days=search_truth.solver_tolerance_days,
                    ),
                )
                classification = _classify_transit_computation_truth(
                    computation_truth,
                    wrapper_kind=TransitWrapperKind.DIRECT_TRANSIT,
                )
                relation = _build_transit_relation(computation_truth)
                return TransitEvent(
                    body=body,
                    longitude=target_truth.longitude,
                    jd_ut=jd_cross,
                    direction=mov,
                    computation_truth=computation_truth,
                    classification=classification,
                    relation=relation,
                    condition_profile=_build_transit_condition_profile(classification, relation),
                )

        jd = jd_next
        lon_prev = lon_next

    return None


def find_transits(
    body: str,
    target_lon: str | float,
    jd_start: float,
    jd_end: float,
    step_days: float | None = None,
    reader: SpkReader | None = None,
    policy: TransitComputationPolicy | None = None,
    search_motion: str = "forward",
) -> list[TransitEvent]:
    """
    Find all transits of *body* to *target_lon* within a date range.

    Parameters
    ----------
    body        : Body.* constant
    target_lon  : target longitude (degrees)
    jd_start    : range start (JD UT)
    jd_end      : range end (JD UT)
    step_days   : scan step (auto if None)
    reader      : SpkReader instance

    Returns
    -------
    List of TransitEvent ordered by search motion:
    chronological for 'forward', reverse chronological for 'backward'
    """
    return _find_transits_to_targets(
        body,
        (target_lon,),
        jd_start,
        jd_end,
        step_days=step_days,
        reader=reader,
        policy=policy,
        search_motion=search_motion,
    )[0]


def _find_transits_to_targets(
    body: str,
    target_lons: Sequence[str | float],
    jd_start: float,
    jd_end: float,
    step_days: float | None = None,
    reader: SpkReader | None = None,
    policy: TransitComputationPolicy | None = None,
    search_motion: str = "forward",
) -> list[list[TransitEvent]]:
    """Run :func:`find_transits` for several targets over one body scan.

    The moving body's longitude is sampled once per grid step and each
    target's sign change is tested against that shared sample.  The grid,
    crossing test, bisection, and event assembly are exactly those of
    :func:`find_transits` for a single target, so the returned list at index
    ``i`` is identical to ``find_transits(body, target_lons[i], ...)``; only
    the repeated evaluation of the body's longitude is removed.
    """
    _require_non_empty_body(body)
    _validate_transit_range(jd_start, jd_end)
    _validate_search_motion(search_motion)
    if step_days is not None:
        _require_positive(step_days, "step_days")
    policy = _validate_policy(policy)  # reject a bad policy before touching the ephemeris
    if reader is None:
        reader = get_reader()
    if step_days is None:
        step_days = policy.transit.step_days_override or _auto_step(body)

    targets = tuple(target_lons)
    events_by_target: list[list[TransitEvent]] = [[] for _ in targets]
    jd = jd_start if search_motion == "forward" else jd_end
    lon_prev = _lon(body, jd, reader)

    while (jd < jd_end) if search_motion == "forward" else (jd > jd_start):
        jd_next = (
            min(jd + step_days, jd_end)
            if search_motion == "forward"
            else max(jd - step_days, jd_start)
        )
        lon_next = _lon(body, jd_next, reader)

        for target_index, target_lon in enumerate(targets):
            target_prev = _lon(target_lon, jd, reader)
            target_next = _lon(target_lon, jd_next, reader)
            diff_prev = _signed_diff(lon_prev, target_prev)
            diff_next = _signed_diff(lon_next, target_next)

            if (diff_prev * diff_next < 0
                    and abs(diff_prev) < 90.0 and abs(diff_next) < 90.0):
                events_by_target[target_index].append(
                    _transit_event_at_crossing(
                        body,
                        target_lon,
                        min(jd, jd_next),
                        max(jd, jd_next),
                        jd_start,
                        jd_end,
                        step_days,
                        reader,
                        policy,
                        search_motion,
                    )
                )

        jd = jd_next
        lon_prev = lon_next

    return events_by_target


def _transit_event_at_crossing(
    body: str,
    target_lon: str | float,
    bracket_lo: float,
    bracket_hi: float,
    jd_start: float,
    jd_end: float,
    step_days: float,
    reader: SpkReader,
    policy: TransitComputationPolicy,
    search_motion: str,
) -> TransitEvent:
    """Refine one bracketed crossing and assemble its TransitEvent."""
    jd_cross, search_truth = _find_crossing(
        body,
        target_lon,
        bracket_lo,
        bracket_hi,
        reader,
        tol_days=policy.transit.solver_tolerance_days,
    )
    lon_before = _lon(body, jd_cross - 0.25, reader)
    lon_after  = _lon(body, jd_cross + 0.25, reader)
    speed = _signed_diff(lon_after, lon_before) / 0.5
    mov = "direct" if speed >= 0 else "retrograde"
    target_truth = _resolve_longitude_truth(target_lon, jd_cross, reader)
    computation_truth = TransitComputationTruth(
        body=body,
        requested_target=target_lon,
        direction_filter="either",
        search_motion=search_motion,
        target_truth=target_truth,
        search_truth=CrossingSearchTruth(
            search_start_jd_ut=jd_start,
            search_end_jd_ut=jd_end,
            step_days=step_days,
            bracket_start_jd_ut=search_truth.bracket_start_jd_ut,
            bracket_end_jd_ut=search_truth.bracket_end_jd_ut,
            crossing_jd_ut=search_truth.crossing_jd_ut,
            solver_tolerance_days=search_truth.solver_tolerance_days,
        ),
    )
    classification = _classify_transit_computation_truth(
        computation_truth,
        wrapper_kind=TransitWrapperKind.TRANSIT_RANGE,
    )
    relation = _build_transit_relation(computation_truth)
    return TransitEvent(
        body=body,
        longitude=target_truth.longitude,
        jd_ut=jd_cross,
        direction=mov,
        computation_truth=computation_truth,
        classification=classification,
        relation=relation,
        condition_profile=_build_transit_condition_profile(classification, relation),
    )


# ---------------------------------------------------------------------------
# Public: sign ingresses
# ---------------------------------------------------------------------------

def find_ingresses(
    body: str,
    jd_start: float,
    jd_end: float,
    step_days: float | None = None,
    reader: SpkReader | None = None,
    policy: TransitComputationPolicy | None = None,
) -> list[IngressEvent]:
    """
    Find all sign ingresses of *body* within a date range.

    Returns
    -------
    List of IngressEvent (chronological)
    """
    _require_non_empty_body(body)
    _validate_transit_range(jd_start, jd_end)
    if step_days is not None:
        _require_positive(step_days, "step_days")
    policy = _validate_policy(policy)  # reject a bad policy before touching the ephemeris
    if reader is None:
        reader = get_reader()
    if step_days is None:
        step_days = policy.ingress.step_days_override or _auto_step(body)

    events: list[IngressEvent] = []
    jd = jd_start

    # Find all 30° boundary crossings (0, 30, 60, ..., 330)
    sign_boundaries = [i * 30.0 for i in range(12)]
    lon_prev = _lon(body, jd, reader)

    while jd < jd_end:
        jd_next = min(jd + step_days, jd_end)
        lon_next = _lon(body, jd_next, reader)

        for boundary in sign_boundaries:
            diff_prev = _signed_diff(lon_prev, boundary)
            diff_next = _signed_diff(lon_next, boundary)
            if (diff_prev * diff_next < 0
                and abs(diff_prev) < 90.0 and abs(diff_next) < 90.0):
                jd_cross, search_truth = _find_crossing(
                    body,
                    boundary,
                    jd,
                    jd_next,
                    reader,
                    tol_days=policy.ingress.solver_tolerance_days,
                )
                lon_before = _lon(body, jd_cross - 0.25, reader)
                lon_after  = _lon(body, jd_cross + 0.25, reader)
                speed = _signed_diff(lon_after, lon_before) / 0.5
                mov = "direct" if speed >= 0 else "retrograde"
                # Which sign is being entered?
                if mov == "direct":
                    sign_idx = int(boundary / 30) % 12
                else:
                    sign_idx = (int(boundary / 30) - 1) % 12
                computation_truth = IngressComputationTruth(
                    body=body,
                    sign=SIGNS[sign_idx],
                    boundary_longitude=boundary,
                    search_truth=CrossingSearchTruth(
                        search_start_jd_ut=jd_start,
                        search_end_jd_ut=jd_end,
                        step_days=step_days,
                        bracket_start_jd_ut=search_truth.bracket_start_jd_ut,
                        bracket_end_jd_ut=search_truth.bracket_end_jd_ut,
                        crossing_jd_ut=search_truth.crossing_jd_ut,
                        solver_tolerance_days=search_truth.solver_tolerance_days,
                    ),
                )
                classification = _classify_ingress_computation_truth(computation_truth)
                relation = _build_ingress_relation(computation_truth)
                events.append(IngressEvent(
                    body=body,
                    sign=SIGNS[sign_idx],
                    jd_ut=jd_cross,
                    direction=mov,
                    computation_truth=computation_truth,
                    classification=classification,
                    relation=relation,
                    condition_profile=_build_ingress_condition_profile(classification, relation),
                ))

        jd = jd_next
        lon_prev = lon_next

    events.sort(key=lambda e: e.jd_ut)
    return events


def next_ingress(
    body: str,
    jd_start: float,
    reader: SpkReader | None = None,
    policy: TransitComputationPolicy | None = None,
    max_days: float | None = None,
) -> IngressEvent | None:
    """
    Find the next sign ingress of *body* after jd_start (any sign).

    Convenience wrapper around find_ingresses for the single-event case.
    The search window is chosen automatically from the body's orbital speed
    and extended until an event is found, up to max_days.

    Parameters
    ----------
    body      : Body.* constant (e.g. Body.MARS)
    jd_start  : search start JD (UT)
    reader    : optional SpkReader
    policy    : optional TransitComputationPolicy
    max_days  : search horizon in days (default: 1.5× the body's sign-transit
                duration — sufficient for any direct or retrograde case)

    Returns
    -------
    The first IngressEvent after jd_start, or None if not found within max_days.
    """
    _require_non_empty_body(body)
    _require_finite_jd(jd_start, "jd_start")
    if max_days is not None:
        _require_positive(max_days, "max_days")
    policy = _validate_policy(policy)  # reject a bad policy before touching the ephemeris
    if reader is None:
        reader = get_reader()

    # Use a per-body ingress horizon rather than the return-search table.
    # Return windows are tuned to longitude returns and are not sufficient to
    # guarantee the next sign crossing for slow bodies such as Saturn.
    if max_days is None:
        max_days = _INGRESS_SEARCH_DAYS.get(body, 1000.0)

    events = find_ingresses(body, jd_start, jd_start + max_days,
                            reader=reader, policy=policy)
    return events[0] if events else None


def next_ingress_into(
    body: str,
    sign: str,
    jd_start: float,
    reader: SpkReader | None = None,
    policy: TransitComputationPolicy | None = None,
    max_days: float | None = None,
) -> IngressEvent | None:
    """
    Find the next time *body* enters a specific zodiac *sign* after jd_start.

    Useful for questions like "when does Jupiter next enter Aries?" or
    "when does the Sun next enter Capricorn (Winter Solstice)?".
    Handles retrograde ingresses correctly — if a planet crosses the sign
    boundary moving retrograde, that crossing is included.

    Parameters
    ----------
    body      : Body.* constant (e.g. Body.JUPITER)
    sign      : zodiac sign name (e.g. "Aries", "Capricorn")
    jd_start  : search start JD (UT)
    reader    : optional SpkReader
    policy    : optional TransitComputationPolicy
    max_days  : search horizon in days (default: generous per-body window)

    Returns
    -------
    The first IngressEvent where .sign == sign after jd_start,
    or None if not found within max_days.

    Raises
    ------
    ValueError if sign is not a valid zodiac sign name.
    """
    _require_non_empty_body(body)
    _require_finite_jd(jd_start, "jd_start")
    if max_days is not None:
        _require_positive(max_days, "max_days")
    if sign not in SIGNS:
        raise ValueError(
            f"next_ingress_into: '{sign}' is not a valid zodiac sign. "
            f"Expected one of: {', '.join(SIGNS)}"
        )
    policy = _validate_policy(policy)  # reject a bad policy before touching the ephemeris
    if reader is None:
        reader = get_reader()

    if max_days is None:
        max_days = _INGRESS_INTO_SEARCH_DAYS.get(body, 12000.0)

    # A slow body (Saturn, Pluto) may take many years to reach a specific sign.
    # Expand the window in chunks to avoid allocating a decade-long scan at once.
    chunk = min(max_days, _INGRESS_SEARCH_DAYS.get(body, 1000.0))
    jd_cursor = jd_start
    jd_limit  = jd_start + max_days

    while jd_cursor < jd_limit:
        jd_chunk_end = min(jd_cursor + chunk, jd_limit)
        events = find_ingresses(body, jd_cursor, jd_chunk_end,
                                reader=reader, policy=policy)
        for evt in events:
            if evt.sign == sign:
                return evt
        if not events:
            # No ingresses at all in this chunk — jump forward by chunk size
            jd_cursor = jd_chunk_end
        else:
            # Advance past the last found ingress
            jd_cursor = events[-1].jd_ut + _auto_step(body)

    return None


# ---------------------------------------------------------------------------
# Public: solar / lunar / generic planet returns
# ---------------------------------------------------------------------------

# Practical geocentric return-search envelopes in days. A complete return
# search must span at least one heliocentric sidereal period; the 1.5 margin
# admits geocentric retrograde loops without changing the event definition.
_RETURN_PERIOD_MULTIPLIER = 1.5
_DEFAULT_RETURN_SEARCH_DAYS = 400.0
_RETURN_SEARCH_DAYS: dict[str, float] = {
    Body.SUN:     370.0,
    Body.MOON:    35.0,
    Body.MERCURY: 400.0,
    Body.VENUS:   650.0,
    Body.MARS:    Body.SIDEREAL_PERIODS[Body.MARS] * _RETURN_PERIOD_MULTIPLIER,
    Body.JUPITER: Body.SIDEREAL_PERIODS[Body.JUPITER] * _RETURN_PERIOD_MULTIPLIER,
    Body.SATURN:  Body.SIDEREAL_PERIODS[Body.SATURN] * _RETURN_PERIOD_MULTIPLIER,
    Body.URANUS:  Body.SIDEREAL_PERIODS[Body.URANUS] * _RETURN_PERIOD_MULTIPLIER,
    Body.NEPTUNE: Body.SIDEREAL_PERIODS[Body.NEPTUNE] * _RETURN_PERIOD_MULTIPLIER,
    Body.PLUTO:   Body.SIDEREAL_PERIODS[Body.PLUTO] * _RETURN_PERIOD_MULTIPLIER,
}


# Per-body horizons for the next sign ingress after an arbitrary start point.
# These windows are intentionally wider than nominal sign dwell times so a
# station near a boundary does not produce a false "no ingress found".
_INGRESS_SEARCH_DAYS: dict[str, float] = {
    Body.MOON:    5.0,
    Body.SUN:     35.0,
    Body.MERCURY: 200.0,
    Body.VENUS:   320.0,
    Body.MARS:    900.0,
    Body.JUPITER: 600.0,
    Body.SATURN:  1500.0,
    Body.URANUS:  3200.0,
    Body.NEPTUNE: 6200.0,
    Body.PLUTO:   13000.0,
}


# Per-body horizons for "next ingress into a named sign". These must cover
# essentially a full zodiac cycle for the slow outer bodies, but are scanned
# in ingress-sized chunks above to keep the search bounded in practice.
_INGRESS_INTO_SEARCH_DAYS: dict[str, float] = {
    Body.MOON:    35.0,
    Body.SUN:     370.0,
    Body.MERCURY: 450.0,
    Body.VENUS:   700.0,
    Body.MARS:    900.0,
    Body.JUPITER: 5000.0,
    Body.SATURN:  12000.0,
    Body.URANUS:  35000.0,
    Body.NEPTUNE: 65000.0,
    Body.PLUTO:   100000.0,
}


def _planet_return_event(
    body: str,
    natal_lon: float,
    jd_start: float,
    direction: str = "direct",
    reader: SpkReader | None = None,
    policy: TransitComputationPolicy | None = None,
) -> TransitEvent:
    """Return the complete next-return event for one calculable body."""
    _require_non_empty_body(body)
    if not math.isfinite(natal_lon):
        raise ValueError("Transit input natal_lon must be finite")
    _require_finite_jd(jd_start, "jd_start")
    _validate_direction(direction)
    policy = _validate_policy(policy)  # reject a bad policy before touching the ephemeris
    if reader is None:
        reader = get_reader()

    max_days = _return_window_days(
        body,
        policy,
        jd_start=jd_start,
        reader=reader,
    )
    step = policy.returns.step_days_override or _auto_step(body)

    return_solver_policy = TransitComputationPolicy(
        transit=TransitSearchPolicy(
            step_days_override=step,
            solver_tolerance_days=policy.returns.solver_tolerance_days,
        ),
        ingress=policy.ingress,
        returns=policy.returns,
        syzygy=policy.syzygy,
    )

    event = next_transit(
        body, natal_lon, jd_start,
        direction=direction,
        max_days=max_days,
        step_days=step,
        reader=reader,
        policy=return_solver_policy,
    )
    if event is None:
        raise RuntimeError(
            f"Return of {body} to {natal_lon:.4f}° not found within "
            f"{max_days:.0f} days of JD {jd_start:.2f}"
        )
    classification = _classify_transit_computation_truth(
        event.computation_truth,
        wrapper_kind=TransitWrapperKind.PLANET_RETURN,
    )
    return replace(
        event,
        classification=classification,
        condition_profile=_build_transit_condition_profile(
            classification,
            event.relation,
        ),
    )


def planet_return(
    body: str,
    natal_lon: float,
    jd_start: float,
    direction: str = "direct",
    reader: SpkReader | None = None,
    policy: TransitComputationPolicy | None = None,
) -> float:
    """Find the next longitude return of one admitted physical body.

    ``body`` may be a major planet or any catalogued asteroid/comet that the
    active Moira reader can calculate. Family-qualified names such as
    ``"asteroid:Ceres"`` and ``"comet:1P/Halley"`` remain unambiguous.

    The default search envelope spans 1.5 times the body's sidereal or
    osculating period. An explicit :class:`ReturnSearchPolicy` bound remains
    a hard caller-selected limit.
    """
    event = _planet_return_event(
        body,
        natal_lon,
        jd_start,
        direction=direction,
        reader=reader,
        policy=policy,
    )
    return event.jd_ut


def solar_return(
    natal_sun_lon: float,
    year: int,
    reader: SpkReader | None = None,
    policy: TransitComputationPolicy | None = None,
) -> float:
    """
    Find the first tropical solar return in the requested Gregorian UT1 year.

    January 1 at 00:00 belongs to the new year. Raise ValueError when
    the year and caller's search limit contain no crossing. For a return
    relative to a specific start epoch, use planet_return instead.
    """
    return _solar_return_event(natal_sun_lon, year, reader=reader, policy=policy).jd_ut


def _solar_return_event(
    natal_sun_lon: float,
    year: int,
    *,
    reader: SpkReader | None = None,
    policy: TransitComputationPolicy | None = None,
) -> TransitEvent:
    """Find the calendar-owned crossing and preserve the actual search bracket."""
    if not math.isfinite(natal_sun_lon):
        raise ValueError("Transit input natal_sun_lon must be finite")
    policy = _validate_policy(policy)
    if reader is None:
        reader = get_reader()
    target = natal_sun_lon % 360.0
    crossing = _solar_year_crossing(year, target, lambda jd: _lon(Body.SUN, jd, reader), policy)
    truth = TransitComputationTruth(
        body=Body.SUN,
        requested_target=natal_sun_lon,
        direction_filter="direct",
        search_motion="forward",
        target_truth=_resolve_longitude_truth(natal_sun_lon, crossing.crossing_jd_ut, reader),
        search_truth=crossing,
    )
    classification = _classify_transit_computation_truth(
        truth, wrapper_kind=TransitWrapperKind.SOLAR_RETURN,
    )
    relation = _build_transit_relation(truth)
    return TransitEvent(
        Body.SUN, target, crossing.crossing_jd_ut, "direct", truth, classification, relation,
        _build_transit_condition_profile(classification, relation),
    )


def _solar_year_crossing(
    year: int,
    target: float,
    longitude_at: Callable[[float], float],
    policy: TransitComputationPolicy,
) -> CrossingSearchTruth:
    """Find the first solar longitude crossing in a Gregorian UT1 year."""
    if type(year) is not int:
        raise ValueError("Solar return year must be an integer")
    year_start = julian_day(year, 1, 1)
    year_end = julian_day(year + 1, 1, 1)
    crossing = _solar_crossing_in_window(target, longitude_at, year_start, year_end, policy)
    if crossing is None:
        raise ValueError(f"No solar return to {target:.4f}° in the search window for {year}")
    return crossing


def _solar_crossing_in_window(
    target: float,
    longitude_at: Callable[[float], float],
    start: float,
    end: float,
    policy: TransitComputationPolicy,
) -> CrossingSearchTruth | None:
    """Search for an increasing solar longitude in a half-open UT1 interval."""
    max_days = _return_window_days(Body.SUN, policy)
    step_days = policy.returns.step_days_override or _auto_step(Body.SUN)
    tolerance = policy.returns.solver_tolerance_days
    for value, name in ((max_days, "max_days"), (step_days, "step_days"),
                        (tolerance, "solver_tolerance_days")):
        _require_positive(value, name)
    # A scan segment must be shorter than a solar quadrant so the signed
    # difference brackets the target crossing and rejects its antipode.
    step_days = min(step_days, 60.0)

    start_lon = longitude_at(start)
    forward_arc = (target - start_lon) % 360.0
    # Keep a near-return seed for bounded searches. This estimate is less
    # than a full orbit from the start, so the forward phase checks ownership.
    jd_start = start + max(0.0, forward_arc * TROPICAL_YEAR / 360.0 - 10.0)
    if jd_start >= end:
        return None
    lon = longitude_at(jd_start) if jd_start > start else start_lon
    if (lon - start_lon) % 360.0 > forward_arc:
        jd_start, lon = start, start_lon

    def difference(jd: float) -> float:
        return math.remainder(longitude_at(jd) - target, 360.0)

    jd_end = min(end, jd_start + max_days)
    jd = jd_start
    diff = math.remainder(lon - target, 360.0)
    while diff != 0.0 and jd < jd_end:
        next_jd = min(jd + step_days, jd_end)
        if next_jd <= jd:
            raise ValueError("Solar return step_days is below Julian Day resolution")
        next_diff = difference(next_jd)
        if -90.0 < diff < 0.0 < next_diff < 90.0:
            bracket_start, bracket_end = _refine_solar_crossing(difference, jd, next_jd, tolerance)
            jd = min((bracket_start + bracket_end) / 2.0, math.nextafter(end, -math.inf))
            break
        jd, diff = next_jd, next_diff
    else:
        if diff != 0.0 or jd >= end:
            return None
        bracket_start = bracket_end = jd

    return CrossingSearchTruth(
        search_start_jd_ut=jd_start,
        search_end_jd_ut=jd_end,
        step_days=step_days,
        bracket_start_jd_ut=bracket_start,
        bracket_end_jd_ut=bracket_end,
        crossing_jd_ut=jd,
        solver_tolerance_days=tolerance,
    )


def solar_return_at_ordinal(
    birth_jd_ut1: float,
    ordinal: int,
    *,
    reader: SpkReader | None = None,
) -> float:
    """Find the tropical solar return by cycle from birth, which owns ordinal zero.

    Ordinals 1 through 120 are solved within seven days of the corresponding
    mean tropical anniversary. The anniversary centers delimit distinct solar
    circuits and the represented UT1 root sets the civil date.
    """
    _require_finite_jd(birth_jd_ut1, "birth_jd_ut1")
    if type(ordinal) is not int or not 0 <= ordinal <= 120:
        raise ValueError("Solar return ordinal must be a whole number between 0 and 120")
    if ordinal == 0:
        return birth_jd_ut1
    if reader is None:
        reader = get_reader()

    def longitude_at(jd: float) -> float:
        return _lon(Body.SUN, jd, reader)

    anniversary = birth_jd_ut1 + ordinal * TROPICAL_YEAR
    crossing = _solar_crossing_in_window(
        longitude_at(birth_jd_ut1), longitude_at, anniversary - 7, anniversary + 7,
        TransitComputationPolicy(),
    )
    if crossing is None:
        raise ValueError(f"No tropical solar return in anniversary window for ordinal {ordinal}")
    return crossing.crossing_jd_ut


def solar_return_chart(
    natal_sun_lon: float,
    year: int,
    latitude: float,
    longitude: float,
    house_system: str = HouseSystem.PLACIDUS,
    bodies: list[str] | None = None,
    reader: SpkReader | None = None,
    return_policy: TransitComputationPolicy | None = None,
    house_policy: HousePolicy | None = None,
) -> ChartContext:
    """
    Construct the chart for the exact Solar Return at a geographic site.

    This is a thin convenience wrapper over the existing Solar Return time
    search and chart-assembly pipeline. It introduces no new return doctrine
    or search math.
    """
    jd_return = solar_return(
        natal_sun_lon,
        year,
        reader=reader,
        policy=return_policy,
    )
    return create_chart(
        jd_return,
        latitude,
        longitude,
        house_system=house_system,
        bodies=bodies,
        reader=reader,
        policy=house_policy,
    )


def varshaphal(
    birth_jd: float,
    year: int,
    ayanamsa_system: str | UserDefinedAyanamsa = Ayanamsa.LAHIRI,
    reader: SpkReader | None = None,
    policy: TransitComputationPolicy | None = None,
) -> float:
    """
    Find the Julian Day of the sidereal solar return used for a basic Varshaphal.

    This computes the Sun's natal sidereal longitude under the selected
    ayanamsa and finds its first crossing in the Gregorian UT1 year. Sidereal
    longitude determines ownership at the year boundary.
    """
    _require_finite_jd(birth_jd, "birth_jd")
    policy = _validate_policy(policy)  # reject a bad policy before touching the ephemeris
    if reader is None:
        reader = get_reader()

    def longitude_at(jd: float) -> float:
        return _sun_sidereal_longitude(jd, reader, ayanamsa_system)

    return _solar_year_crossing(year, longitude_at(birth_jd), longitude_at, policy).crossing_jd_ut


def varshaphal_chart(
    birth_jd: float,
    year: int,
    latitude: float,
    longitude: float,
    ayanamsa_system: str | UserDefinedAyanamsa = Ayanamsa.LAHIRI,
    house_system: str = HouseSystem.PLACIDUS,
    bodies: list[str] | None = None,
    reader: SpkReader | None = None,
    return_policy: TransitComputationPolicy | None = None,
    house_policy: HousePolicy | None = None,
) -> ChartContext:
    """
    Construct the chart for the exact sidereal solar return moment.

    The returned vessel is the standard Moira chart snapshot at the Varshaphal
    instant. This wrapper owns only the sidereal return timing, not the wider
    Tajika interpretive layer.
    """
    jd_return = varshaphal(
        birth_jd,
        year,
        ayanamsa_system=ayanamsa_system,
        reader=reader,
        policy=return_policy,
    )
    return create_chart(
        jd_return,
        latitude,
        longitude,
        house_system=house_system,
        bodies=bodies,
        reader=reader,
        policy=house_policy,
    )


def lunar_return(
    natal_moon_lon: float,
    jd_start: float,
    reader: SpkReader | None = None,
    policy: TransitComputationPolicy | None = None,
) -> float:
    """
    Find the next lunar return after jd_start.

    Parameters
    ----------
    natal_moon_lon : natal Moon longitude (degrees)
    jd_start       : search from this Julian Day (UT)

    Returns
    -------
    Julian Day (UT) of the next exact lunar return
    """
    if not math.isfinite(natal_moon_lon):
        raise ValueError("Transit input natal_moon_lon must be finite")
    _require_finite_jd(jd_start, "jd_start")
    if reader is None:
        reader = get_reader()

    return planet_return(
        Body.MOON,
        natal_moon_lon,
        jd_start,
        direction="direct",
        reader=reader,
        policy=policy,
    )


# ---------------------------------------------------------------------------
# Internal: auto-select scan step per body
# ---------------------------------------------------------------------------

def _auto_step(body: str) -> float:
    """Return a suitable scan step in days for the given body."""
    # Average daily motion (degrees/day) × safety factor
    # Step = max_motion_per_step = ~5–10°
    _STEPS = {
        Body.MOON:    0.25,    # 13°/day → step covers ~3°
        Body.SUN:     0.5,
        Body.MERCURY: 0.5,
        Body.VENUS:   0.5,
        Body.MARS:    1.0,
        Body.JUPITER: 5.0,
        Body.SATURN:  5.0,
        Body.URANUS:  10.0,
        Body.NEPTUNE: 10.0,
        Body.PLUTO:   15.0,
        Body.TRUE_NODE:   0.25,  # osculating; can swing several degrees/day
        Body.TRUE_LILITH: 0.25,  # osculating apogee; same reason
    }
    return _STEPS.get(body, 1.0)


# ---------------------------------------------------------------------------
# Syzygy: last New Moon / Full Moon before a date
# ---------------------------------------------------------------------------

def _sun_moon_elongation(jd: float, reader: SpkReader) -> float:
    """Signed elongation Moon − Sun, normalised to (−180, +180]."""
    sun  = _lon(Body.SUN,  jd, reader)
    moon = _lon(Body.MOON, jd, reader)
    return _signed_diff(moon, sun)


def _find_phase_crossing_truth(
    target_elongation: float,
    jd_lo: float,
    jd_hi: float,
    reader: SpkReader,
    *,
    search_start_jd_ut: float,
    search_end_jd_ut: float,
    step_days: float,
    tol_days: float = 1e-6,
) -> tuple[float, CrossingSearchTruth]:
    """Return one phase root with the complete scan and final-bracket truth."""

    def diff(jd: float) -> float:
        return _signed_diff(_sun_moon_elongation(jd, reader), target_elongation)

    d_lo = diff(jd_lo)
    for _ in range(60):
        if jd_hi - jd_lo < tol_days:
            break
        jd_mid = (jd_lo + jd_hi) / 2
        d_mid  = diff(jd_mid)
        if d_lo * d_mid <= 0:
            jd_hi = jd_mid
        else:
            jd_lo = jd_mid
            d_lo  = d_mid
    crossing_jd = (jd_lo + jd_hi) / 2
    return crossing_jd, CrossingSearchTruth(
        search_start_jd_ut=search_start_jd_ut,
        search_end_jd_ut=search_end_jd_ut,
        step_days=step_days,
        bracket_start_jd_ut=jd_lo,
        bracket_end_jd_ut=jd_hi,
        crossing_jd_ut=crossing_jd,
        solver_tolerance_days=tol_days,
    )


def _exact_phase_crossing_truth(
    crossing_jd_ut: float,
    *,
    search_end_jd_ut: float,
    step_days: float,
    solver_tolerance_days: float,
) -> tuple[float, CrossingSearchTruth]:
    """Preserve an exact phase root found at a backward-scan boundary."""

    return crossing_jd_ut, CrossingSearchTruth(
        search_start_jd_ut=crossing_jd_ut,
        search_end_jd_ut=search_end_jd_ut,
        step_days=step_days,
        bracket_start_jd_ut=crossing_jd_ut,
        bracket_end_jd_ut=crossing_jd_ut,
        crossing_jd_ut=crossing_jd_ut,
        solver_tolerance_days=solver_tolerance_days,
    )


def _last_new_moon_search_truth(
    jd: float,
    reader: SpkReader | None = None,
    policy: TransitComputationPolicy | None = None,
) -> tuple[float, CrossingSearchTruth]:
    """Find the strictly preceding New Moon and preserve its full search truth.

    This private engine integration seam is intentionally suitable for typed
    doctrine modules such as :mod:`moira.mundane`.  It is not a public export.
    The returned Julian Day is always identical to
    ``search_truth.crossing_jd_ut``.
    """

    _require_finite_jd(jd, "jd")
    policy = _validate_policy(policy)  # reject a bad policy before touching the ephemeris
    if reader is None:
        reader = get_reader()

    synodic_month_days = 29.53058868
    jd_cur = jd
    elong = _sun_moon_elongation(jd_cur, reader)

    for _ in range(60):
        if jd_cur < jd and elong == 0.0:
            return _exact_phase_crossing_truth(
                jd_cur,
                search_end_jd_ut=jd,
                step_days=policy.syzygy.scan_step_days,
                solver_tolerance_days=policy.syzygy.solver_tolerance_days,
            )

        jd_prev = jd_cur - policy.syzygy.scan_step_days
        elong_prev = _sun_moon_elongation(jd_prev, reader)

        if elong_prev == 0.0:
            return _exact_phase_crossing_truth(
                jd_prev,
                search_end_jd_ut=jd,
                step_days=policy.syzygy.scan_step_days,
                solver_tolerance_days=policy.syzygy.solver_tolerance_days,
            )

        if elong_prev * elong < 0 and abs(elong_prev) < 90.0 and abs(elong) < 90.0:
            return _find_phase_crossing_truth(
                0.0,
                jd_prev,
                jd_cur,
                reader,
                search_start_jd_ut=jd_prev,
                search_end_jd_ut=jd,
                step_days=policy.syzygy.scan_step_days,
                tol_days=policy.syzygy.solver_tolerance_days,
            )

        jd_cur = jd_prev
        elong = elong_prev

        if jd - jd_cur > synodic_month_days * policy.syzygy.max_synodic_multiple:
            break

    raise RuntimeError("last_new_moon: no New Moon found in past synodic month")


def _last_full_moon_search_truth(
    jd: float,
    reader: SpkReader | None = None,
    policy: TransitComputationPolicy | None = None,
) -> tuple[float, CrossingSearchTruth]:
    """Find the strictly preceding Full Moon and preserve its full search truth.

    This private engine integration seam is intentionally suitable for typed
    doctrine modules such as :mod:`moira.mundane`.  It is not a public export.
    The returned Julian Day is always identical to
    ``search_truth.crossing_jd_ut``.
    """

    _require_finite_jd(jd, "jd")
    policy = _validate_policy(policy)  # reject a bad policy before touching the ephemeris
    if reader is None:
        reader = get_reader()

    synodic_month_days = 29.53058868
    jd_cur = jd
    elong = _sun_moon_elongation(jd_cur, reader)

    for _ in range(60):
        diff_cur = _signed_diff(elong, 180.0)
        if jd_cur < jd and diff_cur == 0.0:
            return _exact_phase_crossing_truth(
                jd_cur,
                search_end_jd_ut=jd,
                step_days=policy.syzygy.scan_step_days,
                solver_tolerance_days=policy.syzygy.solver_tolerance_days,
            )

        jd_prev = jd_cur - policy.syzygy.scan_step_days
        elong_prev = _sun_moon_elongation(jd_prev, reader)

        diff_prev = _signed_diff(elong_prev, 180.0)
        if diff_prev == 0.0:
            return _exact_phase_crossing_truth(
                jd_prev,
                search_end_jd_ut=jd,
                step_days=policy.syzygy.scan_step_days,
                solver_tolerance_days=policy.syzygy.solver_tolerance_days,
            )

        if diff_prev * diff_cur < 0 and abs(diff_prev) < 90.0 and abs(diff_cur) < 90.0:
            return _find_phase_crossing_truth(
                180.0,
                jd_prev,
                jd_cur,
                reader,
                search_start_jd_ut=jd_prev,
                search_end_jd_ut=jd,
                step_days=policy.syzygy.scan_step_days,
                tol_days=policy.syzygy.solver_tolerance_days,
            )

        jd_cur = jd_prev
        elong = elong_prev

        if jd - jd_cur > synodic_month_days * policy.syzygy.max_synodic_multiple:
            break

    raise RuntimeError("last_full_moon: no Full Moon found in past synodic month")


@dataclass(slots=True, frozen=True)
class SyzygySearchWithTruth:
    """Strictly preceding syzygy JD paired with its CrossingSearchTruth receipt."""

    jd_ut: float
    phase_kind: str
    target_elongation_deg: float
    reference_frame: str
    search_truth: CrossingSearchTruth


def last_new_moon_with_truth(
    jd: float,
    reader: SpkReader | None = None,
    policy: TransitComputationPolicy | None = None,
) -> SyzygySearchWithTruth:
    """
    Find the most recent New Moon (Sun-Moon conjunction) before *jd* and
    preserve its CrossingSearchTruth receipt.
    """
    crossing_jd, search_truth = _last_new_moon_search_truth(jd, reader, policy)
    return SyzygySearchWithTruth(
        jd_ut=crossing_jd,
        phase_kind="New Moon",
        target_elongation_deg=0.0,
        reference_frame="apparent_geocentric_true_ecliptic_of_date",
        search_truth=search_truth,
    )


def last_new_moon(
    jd: float,
    reader: SpkReader | None = None,
    policy: TransitComputationPolicy | None = None,
) -> float:
    """
    Find the most recent New Moon (Sun-Moon conjunction) before *jd*.

    Returns
    -------
    Julian Day (UT) of the New Moon.
    """
    return last_new_moon_with_truth(jd, reader, policy).jd_ut


def last_full_moon_with_truth(
    jd: float,
    reader: SpkReader | None = None,
    policy: TransitComputationPolicy | None = None,
) -> SyzygySearchWithTruth:
    """
    Find the most recent Full Moon (Sun-Moon opposition) before *jd* and
    preserve its CrossingSearchTruth receipt.
    """
    crossing_jd, search_truth = _last_full_moon_search_truth(jd, reader, policy)
    return SyzygySearchWithTruth(
        jd_ut=crossing_jd,
        phase_kind="Full Moon",
        target_elongation_deg=180.0,
        reference_frame="apparent_geocentric_true_ecliptic_of_date",
        search_truth=search_truth,
    )


def last_full_moon(
    jd: float,
    reader: SpkReader | None = None,
    policy: TransitComputationPolicy | None = None,
) -> float:
    """
    Find the most recent Full Moon (Sun-Moon opposition) before *jd*.

    Returns
    -------
    Julian Day (UT) of the Full Moon.
    """
    return last_full_moon_with_truth(jd, reader, policy).jd_ut


def prenatal_syzygy(
    jd: float,
    reader: SpkReader | None = None,
    policy: TransitComputationPolicy | None = None,
) -> tuple[float, str]:
    """
    Find the pre-natal syzygy: whichever of New Moon or Full Moon
    most recently preceded *jd*.

    Returns
    -------
    (jd_syzygy, phase) where phase is 'New Moon' or 'Full Moon'.
    """
    _require_finite_jd(jd, "jd")
    policy = _validate_policy(policy)  # reject a bad policy before touching the ephemeris
    if reader is None:
        reader = get_reader()

    jd_nm, _ = _last_new_moon_search_truth(jd, reader, policy)
    jd_fm, _ = _last_full_moon_search_truth(jd, reader, policy)
    if jd_nm >= jd_fm:
        return jd_nm, "New Moon"
    return jd_fm, "Full Moon"


def find_lunar_phases(
    jd_start: float,
    jd_end: float,
    reader: SpkReader | None = None,
) -> tuple[LunarPhaseEvent, ...]:
    """
    Return all eight Moon phases in a date range as a convenience calendar surface.

    This is a thin wrapper over the underlying phenomena engine. It preserves
    the exact solved JD and phase angle while presenting a simpler practitioner-
    facing vessel than the broader generic phenomena object.
    """

    _require_finite_jd(jd_start, "jd_start")
    _require_finite_jd(jd_end, "jd_end")
    if jd_end < jd_start:
        raise ValueError("jd_end must be >= jd_start")
    if reader is None:
        reader = get_reader()

    from .phenomena import moon_phases_in_range

    return tuple(
        LunarPhaseEvent(
            phase_type=event.phenomenon,
            jd_ut=event.jd_ut,
            phase_angle=event.value,
        )
        for event in moon_phases_in_range(jd_start, jd_end, reader=reader)
    )


def transit_relations(events: list[TransitEvent]) -> list[TransitRelation]:
    """Flatten explicit transit relations from detected transit events."""

    return [event.relation for event in events if event.relation is not None]


def ingress_relations(events: list[IngressEvent]) -> list[TransitRelation]:
    """Flatten explicit ingress relations from detected ingress events."""

    return [event.relation for event in events if event.relation is not None]


def transit_condition_profiles(events: list[TransitEvent]) -> list[TransitConditionProfile]:
    """Flatten integrated condition profiles from detected transit events."""

    return [event.condition_profile for event in events if event.condition_profile is not None]


def ingress_condition_profiles(events: list[IngressEvent]) -> list[TransitConditionProfile]:
    """Flatten integrated condition profiles from detected ingress events."""

    return [event.condition_profile for event in events if event.condition_profile is not None]


def transit_chart_condition_profile(
    transit_events: list[TransitEvent],
    ingress_events: list[IngressEvent] | None = None,
) -> TransitChartConditionProfile:
    """Aggregate transit and ingress condition profiles into one chart-wide vessel."""

    profiles = transit_condition_profiles(transit_events)
    if ingress_events is not None:
        profiles.extend(ingress_condition_profiles(ingress_events))
    ordered_profiles = tuple(sorted(profiles, key=_condition_profile_sort_key))

    body_counts: dict[str, int] = {}
    for profile in ordered_profiles:
        body_counts[profile.source_body] = body_counts.get(profile.source_body, 0) + 1

    strongest = tuple(body for body, _count in sorted(body_counts.items(), key=lambda item: (-item[1], item[0])))
    weakest = tuple(body for body, _count in sorted(body_counts.items(), key=lambda item: (item[1], item[0])))

    return TransitChartConditionProfile(
        profiles=ordered_profiles,
        static_target_count=sum(
            1 for profile in ordered_profiles if profile.condition_state is TransitConditionState.STATIC_TARGET
        ),
        dynamic_target_count=sum(
            1 for profile in ordered_profiles if profile.condition_state is TransitConditionState.DYNAMIC_TARGET
        ),
        boundary_event_count=sum(
            1 for profile in ordered_profiles if profile.condition_state is TransitConditionState.BOUNDARY_EVENT
        ),
        target_crossing_count=sum(
            1 for profile in ordered_profiles if profile.relation_kind is TransitRelationKind.TARGET_CROSSING
        ),
        sign_ingress_count=sum(
            1 for profile in ordered_profiles if profile.relation_kind is TransitRelationKind.SIGN_INGRESS
        ),
        dynamic_relation_count=sum(1 for profile in ordered_profiles if profile.uses_dynamic_target),
        strongest_bodies=strongest,
        weakest_bodies=weakest,
    )


def transit_condition_network_profile(
    transit_events: list[TransitEvent],
    ingress_events: list[IngressEvent] | None = None,
) -> TransitConditionNetworkProfile:
    """Project transit and ingress condition truth into a directed network."""

    all_events: list[TransitEvent | IngressEvent] = list(transit_events)
    if ingress_events is not None:
        all_events.extend(ingress_events)

    node_meta: dict[str, tuple[TransitConditionNetworkNodeKind, str]] = {}
    edges: list[TransitConditionNetworkEdge] = []

    for event in all_events:
        if event.relation is None or event.condition_profile is None:
            continue
        body_node_id = f"body:{event.body}"
        target_node_id = _transit_network_target_node_id(event.relation)
        node_meta[body_node_id] = (TransitConditionNetworkNodeKind.BODY, event.body)
        node_meta[target_node_id] = (TransitConditionNetworkNodeKind.TARGET, event.relation.target_name)
        edges.append(
            TransitConditionNetworkEdge(
                source_node_id=body_node_id,
                target_node_id=target_node_id,
                relation_kind=event.relation.relation_kind,
                relation_basis=event.relation.basis,
                condition_state=event.condition_profile.condition_state,
                uses_dynamic_target=event.condition_profile.uses_dynamic_target,
            )
        )

    ordered_edges = tuple(sorted(edges, key=_transit_network_edge_sort_key))
    incoming: dict[str, int] = {node_id: 0 for node_id in node_meta}
    outgoing: dict[str, int] = {node_id: 0 for node_id in node_meta}
    for edge in ordered_edges:
        outgoing[edge.source_node_id] += 1
        incoming[edge.target_node_id] += 1

    ordered_nodes = tuple(
        sorted(
            (
                TransitConditionNetworkNode(
                    node_id=node_id,
                    node_kind=node_kind,
                    name=name,
                    incoming_count=incoming[node_id],
                    outgoing_count=outgoing[node_id],
                    total_degree=incoming[node_id] + outgoing[node_id],
                )
                for node_id, (node_kind, name) in node_meta.items()
            ),
            key=lambda node: node.node_id,
        )
    )
    isolated = tuple(node.node_id for node in ordered_nodes if node.total_degree == 0)
    most_connected = tuple(
        node.node_id for node in sorted(ordered_nodes, key=lambda node: (-node.total_degree, node.node_id))
    )

    return TransitConditionNetworkProfile(
        nodes=ordered_nodes,
        edges=ordered_edges,
        body_node_count=sum(1 for node in ordered_nodes if node.node_kind is TransitConditionNetworkNodeKind.BODY),
        target_node_count=sum(1 for node in ordered_nodes if node.node_kind is TransitConditionNetworkNodeKind.TARGET),
        target_crossing_edge_count=sum(
            1 for edge in ordered_edges if edge.relation_kind is TransitRelationKind.TARGET_CROSSING
        ),
        sign_ingress_edge_count=sum(
            1 for edge in ordered_edges if edge.relation_kind is TransitRelationKind.SIGN_INGRESS
        ),
        dynamic_edge_count=sum(1 for edge in ordered_edges if edge.uses_dynamic_target),
        isolated_nodes=isolated,
        most_connected_nodes=most_connected,
    )

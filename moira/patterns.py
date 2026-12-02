"""
Moira — Aspect Pattern Engine
==============================

Archetype: Engine

Purpose
-------
Governs detection of classical and modern multi-body aspect configurations
within a natal chart, including T-Squares, Grand Trines, Yods, Kites,
Stelliums, source-qualified Huber figures, and opt-in exact harmonic layouts.

Boundary declaration
--------------------
Owns: pattern detection logic, orb arithmetic, deduplication of matched
      configurations, and the ``AspectPattern`` result vessel.
Delegates: aspect computation to ``moira.aspects``,
           angular distance arithmetic to ``moira.coordinates``.

Import-time side effects: None

External dependency assumptions
--------------------------------
No Qt main thread required. No database access. Pure computation over
pre-computed aspect lists and position dicts.

Orb doctrine
------------
Automatic aspect admission uses the standard catalog's default orbs.
Pattern-specific edge ceilings, including narrower limits for some templates,
are listed in each detector docstring and scaled by ``orb_factor``.

    Conjunction / Opposition : 8.0°
    Trine                    : 7.0°
    Square                   : 7.0°
    Sextile                  : 5.0°
    Quincunx (150°)          : 3.0°
    Semisquare (45°)         : 2.0°
    Sesquiquadrate (135°)    : 2.0°
    Quintile (72°)           : 2.0°
    Biquintile (144°)        : 2.0°
    Septile (51.43°)         : 1.5°
    Biseptile (102.86°)      : 1.5°
    Triseptile (154.29°)     : 1.5°

Public surface
--------------
``AspectPattern``           — vessel for a detected multi-body configuration.
``find_t_squares``          — detect T-Square configurations.
``find_grand_trines``       — detect Grand Trine configurations.
``find_grand_crosses``      — detect Grand Cross configurations.
``find_yods``               — detect Yod (Finger of God) configurations.
``find_mystic_rectangles``  — detect Mystic Rectangle configurations.
``find_kites``              — detect Kite configurations.
``find_stelliums``          — detect Stellium clusters.
``find_minor_grand_trines`` — detect Minor Grand Trine configurations.
``find_grand_sextiles``     — detect Grand Sextile (Star of David) configurations.
``find_thors_hammers``      — detect Thor's Hammer configurations.
``find_boomerang_yods``     — detect Boomerang Yod configurations.
``find_wedges``             — detect Wedge (Arrowhead) configurations.
``find_cradles``            — detect Cradle configurations.
``find_trapezes``           — detect Trapeze configurations.
``find_eyes``               — detect Eye (Cosmic Eye) configurations.
``find_irritation_triangles`` — detect Irritation Triangle configurations.
``find_hard_wedges``        — detect Hard Wedge configurations.
``find_dominant_triangles`` — detect Dominant Triangle configurations.
``find_grand_quintiles``    — detect Grand Quintile configurations.
``find_quintile_triangles`` — detect Quintile Triangle configurations.
``find_septile_triangles``  — detect Septile Triangle configurations.
``find_all_patterns``       — detect all registered patterns in one call.
``find_sextile_chains``     — retain the explicitly named legacy Trapeze geometry.
``find_*_learning_triangles`` — detect the three Huber learning sizes.
``find_search_triangles``   — detect the Huber Search Triangle.
``find_irritation_rectangles`` — detect the Huber Irritation Rectangle.
``find_geometric_patterns`` — match opt-in exact layouts and harmonic templates.
``find_mathematical_patterns`` — detect the ten registered mathematical constructions.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from fractions import Fraction
from functools import lru_cache
from itertools import combinations, permutations
from types import MappingProxyType
from typing import Mapping
from ._strenum import StrEnum

from .aspect_registry import ASPECT_DEFINITIONS, resolve_aspect
from .aspects import AspectData, find_aspects
from .coordinates import angular_distance
from .constants import Aspect
from .huber_patterns import HUBER_FIGURE_NAMES, HuberAspectLink, HuberFigureTruth, _find_figures
from .optional_aspects import _normalized_optional_sets, _optional_definitions
from .pattern_templates import (
    GeometricPatternTemplate, PatternGeometryTruth, HARMONIC_PATTERN_PRESETS,
    harmonic_pattern_templates, triangle_template, _aspect_turn,
    MATHEMATICAL_PATTERN_TEMPLATES, _MATHEMATICAL_PATTERN_ALIASES,
    _REGISTERED_GEOMETRY,
)
from .pattern_coherence import (
    FROZEN_REFERENCE_ORBS,
    POLICY_ID as PATTERN_COHERENCE_POLICY_ID,
    PatternCoherenceBand,
    PatternCoherenceResult,
    PatternMotionQualifier,
    PatternRequiredAspectLedger,
    evaluate_pattern_coherence,
)


__all__ = [
    "AspectPattern",
    "PatternBodyRoleTruth",
    "PatternDetectionTruth",
    "PatternSourceKind",
    "PatternSymmetryKind",
    "PatternBodyRoleKind",
    "PatternBodyRoleClassification",
    "PatternClassification",
    "PatternAspectRoleKind",
    "PatternAspectContribution",
    "PatternConditionState",
    "PatternConditionProfile",
    "PatternChartConditionProfile",
    "PatternConditionNetworkNode",
    "PatternConditionNetworkEdge",
    "PatternConditionNetworkProfile",
    "all_pattern_contributions",
    "pattern_chart_condition_profile",
    "pattern_condition_network_profile",
    "pattern_condition_profiles",
    "pattern_contributions",
    "PatternSelectionPolicy",
    "StelliumPolicy",
    "PatternComputationPolicy",
    "find_t_squares",
    "find_grand_trines",
    "find_grand_crosses",
    "find_yods",
    "find_mystic_rectangles",
    "find_kites",
    "find_stelliums",
    "find_minor_grand_trines",
    "find_grand_sextiles",
    "find_thors_hammers",
    "find_boomerang_yods",
    "find_wedges",
    "find_cradles",
    "find_trapezes",
    "find_eyes",
    "find_irritation_triangles",
    "find_hard_wedges",
    "find_dominant_triangles",
    "find_grand_quintiles",
    "find_quintile_triangles",
    "find_septile_triangles",
    "find_all_patterns",
    "HUBER_FIGURE_NAMES", "HuberAspectLink", "HuberFigureTruth", "find_huber_patterns",
    "find_small_learning_triangles", "find_medium_learning_triangles",
    "find_large_learning_triangles", "find_search_triangles",
    "find_irritation_rectangles", "find_sextile_chains",
    "GeometricPatternTemplate", "PatternGeometryTruth", "HARMONIC_PATTERN_PRESETS",
    "harmonic_pattern_templates", "triangle_template", "find_geometric_patterns",
    "PATTERN_ALIASES", "resolve_pattern",
    "MATHEMATICAL_PATTERN_TEMPLATES", "find_mathematical_patterns",
    "pattern_default_orbs",
    "FROZEN_REFERENCE_ORBS",
    "PATTERN_COHERENCE_POLICY_ID",
    "PatternCoherenceBand",
    "PatternCoherenceResult",
    "PatternMotionQualifier",
    "PatternRequiredAspectLedger",
    "evaluate_pattern_coherence",
]


# ---------------------------------------------------------------------------
# Result vessel
# ---------------------------------------------------------------------------


class PatternSourceKind(StrEnum):
    """Typed source classification for a detected pattern."""

    ASPECT = "aspect"
    POSITION = "position"


class PatternSymmetryKind(StrEnum):
    """Typed symmetry classification for a detected pattern."""

    SYMMETRIC = "symmetric"
    APEX_BEARING = "apex_bearing"


class PatternBodyRoleKind(StrEnum):
    """Typed body-role classification for a detected pattern."""

    MEMBER = "member"
    APEX = "apex"
    BASE = "base"
    SUPPORT = "support"
    TAIL = "tail"
    AXIS = "axis"
    CYCLE_MEMBER = "cycle_member"
    CLUSTER_MEMBER = "cluster_member"
    BOOMERANG = "boomerang"


class PatternAspectRoleKind(StrEnum):
    """Typed relational role for one contributing aspect inside a pattern."""

    MEMBER_LINK = "member_link"
    BASE_LINK = "base_link"
    APEX_LINK = "apex_link"
    AXIS_LINK = "axis_link"
    CYCLE_LINK = "cycle_link"
    SUPPORT_LINK = "support_link"


class PatternConditionState(StrEnum):
    """Structural integrated condition state for one detected pattern."""

    REINFORCED = "reinforced"
    MIXED = "mixed"
    WEAKENED = "weakened"


@dataclass(frozen=True, slots=True)
class PatternSelectionPolicy:
    """Policy governing which named pattern detectors are admitted."""

    include: tuple[str, ...] | None = None


@dataclass(frozen=True, slots=True)
class StelliumPolicy:
    """Policy governing the currently supported Stellium doctrine inputs."""

    min_bodies: int = 3
    orb: float = 8.0


@dataclass(frozen=True, slots=True)
class PatternComputationPolicy:
    """
    Lean backend policy surface for the pattern engine.

    Available named detectors are enabled by default. H13 mathematical names
    require the H13 optional set. Caller-supplied geometric templates, harmonic
    presets, and optional aspect sets require explicit selection. ``selection``
    filters named detectors; requested templates and presets are independent.
    """

    orb_factor: float = 1.0
    selection: PatternSelectionPolicy = field(default_factory=PatternSelectionPolicy)
    stellium: StelliumPolicy = field(default_factory=StelliumPolicy)
    dominant_only: bool = False
    optional_sets: tuple[str, ...] = ()
    templates: tuple[GeometricPatternTemplate, ...] = ()
    harmonic_presets: tuple[str, ...] = ()
    orbs: PatternOrbs | tuple[tuple[float, float], ...] = ()
    pattern_orbs: Mapping[str, float] | tuple[tuple[str, float], ...] = ()
    huber_catalogue: bool = False

    @property
    def is_default(self) -> bool:
        """Return True when this policy matches current default behavior."""

        return self == PatternComputationPolicy()

@dataclass(frozen=True, slots=True)
class PatternBodyRoleTruth:
    """Structured role truth for one body inside a detected pattern."""

    body: str
    role: str

    def __post_init__(self) -> None:
        PatternBodyRoleKind(self.role)


@dataclass(frozen=True, slots=True)
class PatternDetectionTruth:
    """
    Structured doctrinal/computational path for one detected pattern.

    This is Phase 1 truth preservation only. It records which detector matched,
    whether the match was aspect- or position-driven, and what body-role
    structure the detector assigned so later layers do not need to reconstruct
    hidden logic from the flattened `AspectPattern` vessel.
    """

    pattern_name: str
    detector: str
    source_kind: str
    orb_factor: float
    body_roles: tuple[PatternBodyRoleTruth, ...]
    centroid_longitude: float | None = None
    max_body_distance: float | None = None
    orb_limit: float | None = None
    applied_orbs: tuple[tuple[str, float], ...] = ()

    def __post_init__(self) -> None:
        if self.source_kind not in {"aspect", "position"}:
            raise ValueError("PatternDetectionTruth invariant failed: source_kind must be 'aspect' or 'position'")
        if not self.body_roles:
            raise ValueError("PatternDetectionTruth invariant failed: body_roles must not be empty")
        if len({role.body for role in self.body_roles}) != len(self.body_roles):
            raise ValueError("PatternDetectionTruth invariant failed: body_roles must not repeat bodies")
        if self.source_kind == "position":
            if self.centroid_longitude is None or self.max_body_distance is None or self.orb_limit is None:
                raise ValueError("PatternDetectionTruth invariant failed: position-based truth must preserve centroid and spread")


@dataclass(frozen=True, slots=True)
class PatternBodyRoleClassification:
    """Typed classification for one pattern body role."""

    body: str
    role: PatternBodyRoleKind


@dataclass(frozen=True, slots=True)
class PatternClassification:
    """
    Lean typed classification of an already-detected pattern.

    This classifies preserved detector truth. It does not alter pattern
    detection semantics or admission logic.
    """

    pattern_name: str
    detector: str
    source_kind: PatternSourceKind
    symmetry: PatternSymmetryKind
    body_count: int
    has_apex: bool
    body_roles: tuple[PatternBodyRoleClassification, ...]

    def __post_init__(self) -> None:
        if self.body_count != len(self.body_roles):
            raise ValueError("PatternClassification invariant failed: body_count must match body_roles")
        if len({role.body for role in self.body_roles}) != len(self.body_roles):
            raise ValueError("PatternClassification invariant failed: body_roles must not repeat bodies")
        if self.has_apex != any(role.role is PatternBodyRoleKind.APEX for role in self.body_roles):
            raise ValueError("PatternClassification invariant failed: has_apex must match body roles")


@dataclass(frozen=True, slots=True)
class PatternAspectContribution:
    """
    Formal relational contribution for one aspect inside a detected pattern.

    This is a backend-only relational layer derived from the existing pattern
    truth and classification. It does not recompute pattern doctrine.
    """

    pattern_name: str
    role: PatternAspectRoleKind
    body1: str
    body2: str
    aspect_name: str
    aspect_angle: float
    aspect: AspectData

    def __post_init__(self) -> None:
        if self.body1 == self.body2:
            raise ValueError("PatternAspectContribution invariant failed: body1 and body2 must differ")
        if {self.body1, self.body2} != {self.aspect.body1, self.aspect.body2}:
            raise ValueError("PatternAspectContribution invariant failed: bodies must match aspect endpoints")
        if self.aspect_name != self.aspect.aspect:
            raise ValueError("PatternAspectContribution invariant failed: aspect_name must match aspect.aspect")
        if self.aspect_angle != self.aspect.angle:
            raise ValueError("PatternAspectContribution invariant failed: aspect_angle must match aspect.angle")


@dataclass(frozen=True, slots=True)
class PatternConditionProfile:
    """
    Integrated structural condition profile for one detected pattern.

    This is a derived backend-only summary over preserved pattern truth,
    classification, and contribution structure. It does not recompute pattern
    doctrine or alter detection semantics.
    """

    pattern_name: str
    detector: str
    source_kind: PatternSourceKind
    symmetry: PatternSymmetryKind
    body_count: int
    has_apex: bool
    contribution_count: int
    all_contribution_count: int
    structured_contribution_count: int
    generic_contribution_count: int
    state: PatternConditionState

    def __post_init__(self) -> None:
        if self.body_count <= 0:
            raise ValueError("PatternConditionProfile invariant failed: body_count must be positive")
        if self.contribution_count < 0 or self.all_contribution_count < 0:
            raise ValueError("PatternConditionProfile invariant failed: contribution counts must be non-negative")
        if self.contribution_count > self.all_contribution_count:
            raise ValueError("PatternConditionProfile invariant failed: contribution_count must not exceed all_contribution_count")
        if self.structured_contribution_count < 0 or self.generic_contribution_count < 0:
            raise ValueError("PatternConditionProfile invariant failed: contribution role counts must be non-negative")
        if self.structured_contribution_count + self.generic_contribution_count != self.all_contribution_count:
            raise ValueError("PatternConditionProfile invariant failed: contribution role counts must cover all_contributions")
        if self.has_apex != (self.symmetry is PatternSymmetryKind.APEX_BEARING):
            raise ValueError("PatternConditionProfile invariant failed: has_apex must match symmetry")
        expected_state = (
            PatternConditionState.WEAKENED
            if self.all_contribution_count == 0
            else (
                PatternConditionState.REINFORCED
                if self.generic_contribution_count == 0
                else PatternConditionState.MIXED
            )
        )
        if self.state is not expected_state:
            raise ValueError("PatternConditionProfile invariant failed: state must match contribution structure")


@dataclass(frozen=True, slots=True)
class PatternChartConditionProfile:
    """
    Chart-wide structural condition profile aggregated from pattern profiles.

    This is a pure aggregation layer over ``PatternConditionProfile``. It does
    not perform fresh pattern detection or redefine local doctrine.
    """

    profiles: tuple[PatternConditionProfile, ...]
    reinforced_count: int
    mixed_count: int
    weakened_count: int
    structured_contribution_total: int
    generic_contribution_total: int
    strongest_patterns: tuple[str, ...]
    weakest_patterns: tuple[str, ...]

    def __post_init__(self) -> None:
        if self.reinforced_count < 0 or self.mixed_count < 0 or self.weakened_count < 0:
            raise ValueError("PatternChartConditionProfile invariant failed: state counts must be non-negative")
        if self.reinforced_count + self.mixed_count + self.weakened_count != len(self.profiles):
            raise ValueError("PatternChartConditionProfile invariant failed: state counts must cover profiles")
        if self.structured_contribution_total < 0 or self.generic_contribution_total < 0:
            raise ValueError("PatternChartConditionProfile invariant failed: contribution totals must be non-negative")
        if tuple(sorted(self.profiles, key=lambda profile: (profile.pattern_name, profile.detector, profile.body_count))) != self.profiles:
            raise ValueError("PatternChartConditionProfile invariant failed: profiles must be deterministically ordered")
        if tuple(sorted(self.strongest_patterns)) != self.strongest_patterns:
            raise ValueError("PatternChartConditionProfile invariant failed: strongest_patterns must be deterministically ordered")
        if tuple(sorted(self.weakest_patterns)) != self.weakest_patterns:
            raise ValueError("PatternChartConditionProfile invariant failed: weakest_patterns must be deterministically ordered")
        if self.structured_contribution_total != sum(profile.structured_contribution_count for profile in self.profiles):
            raise ValueError("PatternChartConditionProfile invariant failed: structured_contribution_total must match profiles")
        if self.generic_contribution_total != sum(profile.generic_contribution_count for profile in self.profiles):
            raise ValueError("PatternChartConditionProfile invariant failed: generic_contribution_total must match profiles")
        if self.profiles:
            strongest_rank = max(_pattern_profile_rank(profile) for profile in self.profiles)
            weakest_rank = min(_pattern_profile_rank(profile) for profile in self.profiles)
            expected_strongest = tuple(sorted(
                profile.pattern_name
                for profile in self.profiles
                if _pattern_profile_rank(profile) == strongest_rank
            ))
            expected_weakest = tuple(sorted(
                profile.pattern_name
                for profile in self.profiles
                if _pattern_profile_rank(profile) == weakest_rank
            ))
            if self.strongest_patterns != expected_strongest:
                raise ValueError("PatternChartConditionProfile invariant failed: strongest_patterns must match profiles")
            if self.weakest_patterns != expected_weakest:
                raise ValueError("PatternChartConditionProfile invariant failed: weakest_patterns must match profiles")

    @property
    def profile_count(self) -> int:
        """Return the number of aggregated pattern condition profiles."""

        return len(self.profiles)

    @property
    def strongest_count(self) -> int:
        """Return the number of strongest patterns."""

        return len(self.strongest_patterns)

    @property
    def weakest_count(self) -> int:
        """Return the number of weakest patterns."""

        return len(self.weakest_patterns)


@dataclass(frozen=True, slots=True)
class PatternConditionNetworkNode:
    """One node in the pattern-condition network."""

    node_id: str
    kind: str
    label: str
    incoming_count: int
    outgoing_count: int
    total_degree: int

    def __post_init__(self) -> None:
        if self.kind not in {"pattern", "body"}:
            raise ValueError("PatternConditionNetworkNode invariant failed: kind must be 'pattern' or 'body'")
        if self.incoming_count < 0 or self.outgoing_count < 0 or self.total_degree < 0:
            raise ValueError("PatternConditionNetworkNode invariant failed: degree counts must be non-negative")
        if self.total_degree != self.incoming_count + self.outgoing_count:
            raise ValueError("PatternConditionNetworkNode invariant failed: total_degree must match incoming plus outgoing")


@dataclass(frozen=True, slots=True)
class PatternConditionNetworkEdge:
    """One directed structural link in the pattern-condition network."""

    source_id: str
    target_id: str
    pattern_name: str
    role: PatternAspectRoleKind | PatternBodyRoleKind

    def __post_init__(self) -> None:
        if self.source_id == self.target_id:
            raise ValueError("PatternConditionNetworkEdge invariant failed: source_id and target_id must differ")


@dataclass(frozen=True, slots=True)
class PatternConditionNetworkProfile:
    """Deterministic network projection over pattern condition truth.

    ``most_connected_nodes`` is intentionally a body-level diagnostic, parallel
    to ``isolated_bodies``. Pattern nodes encode the detected structures
    themselves and otherwise dominate simple degree counts in the bipartite
    projection.
    """

    nodes: tuple[PatternConditionNetworkNode, ...]
    edges: tuple[PatternConditionNetworkEdge, ...]
    isolated_bodies: tuple[str, ...]
    most_connected_nodes: tuple[str, ...]

    def __post_init__(self) -> None:
        if tuple(sorted(self.nodes, key=lambda node: (node.kind, node.label, node.node_id))) != self.nodes:
            raise ValueError("PatternConditionNetworkProfile invariant failed: nodes must be deterministically ordered")
        if tuple(sorted(
            self.edges,
            key=lambda edge: (edge.pattern_name, edge.source_id, edge.target_id, edge.role.value),
        )) != self.edges:
            raise ValueError("PatternConditionNetworkProfile invariant failed: edges must be deterministically ordered")
        if tuple(sorted(self.isolated_bodies)) != self.isolated_bodies:
            raise ValueError("PatternConditionNetworkProfile invariant failed: isolated_bodies must be deterministically ordered")
        if tuple(sorted(self.most_connected_nodes)) != self.most_connected_nodes:
            raise ValueError("PatternConditionNetworkProfile invariant failed: most_connected_nodes must be deterministically ordered")
        if len({node.node_id for node in self.nodes}) != len(self.nodes):
            raise ValueError("PatternConditionNetworkProfile invariant failed: node ids must be unique")
        node_ids = {node.node_id for node in self.nodes}
        for edge in self.edges:
            if edge.source_id not in node_ids or edge.target_id not in node_ids:
                raise ValueError("PatternConditionNetworkProfile invariant failed: edges must reference existing nodes")
        incoming_counts = {node.node_id: 0 for node in self.nodes}
        outgoing_counts = {node.node_id: 0 for node in self.nodes}
        for edge in self.edges:
            outgoing_counts[edge.source_id] += 1
            incoming_counts[edge.target_id] += 1
        for node in self.nodes:
            if node.incoming_count != incoming_counts[node.node_id]:
                raise ValueError("PatternConditionNetworkProfile invariant failed: node incoming_count must match edges")
            if node.outgoing_count != outgoing_counts[node.node_id]:
                raise ValueError("PatternConditionNetworkProfile invariant failed: node outgoing_count must match edges")
        expected_isolated = tuple(sorted(
            node.label
            for node in self.nodes
            if node.kind == "body" and node.total_degree == 0
        ))
        if self.isolated_bodies != expected_isolated:
            raise ValueError("PatternConditionNetworkProfile invariant failed: isolated_bodies must match nodes")
        body_nodes = tuple(node for node in self.nodes if node.kind == "body")
        max_degree = max((node.total_degree for node in body_nodes), default=0)
        expected_most_connected = tuple(sorted(
            node.label
            for node in body_nodes
            if node.total_degree == max_degree and max_degree > 0
        ))
        if self.most_connected_nodes != expected_most_connected:
            raise ValueError("PatternConditionNetworkProfile invariant failed: most_connected_nodes must match nodes")

    @property
    def node_count(self) -> int:
        """Return the number of network nodes."""

        return len(self.nodes)

    @property
    def edge_count(self) -> int:
        """Return the number of network edges."""

        return len(self.edges)


@dataclass(frozen=True, slots=True)
class AspectPattern:
    """
    A detected multi-body aspect configuration.

    Fields
    ------
    name    : pattern name (e.g. "T-Square", "Grand Trine").
    bodies  : tuple of body names involved; apex planet is last for
              apex-bearing patterns (T-Square, Yod, Kite, etc.).
    aspects : tuple of the contributing AspectData instances.
    apex    : focal/apex planet name, or None for symmetric patterns.

    Structural invariants
    ---------------------
    - ``bodies`` is always non-empty.
    - ``aspects`` may be empty for Stelliums (position-based, not aspect-based).
    - ``apex`` is None for symmetric patterns (Grand Trine, Grand Cross, etc.).
    - The vessel is immutable.
    """
    name:    str
    bodies:  tuple[str, ...]
    aspects: tuple[AspectData, ...]
    apex:    str | None = None
    detection_truth: PatternDetectionTruth | None = None
    classification: PatternClassification | None = None
    all_contributions: tuple[PatternAspectContribution, ...] = ()
    contributions: tuple[PatternAspectContribution, ...] = ()
    condition_profile: PatternConditionProfile | None = None
    geometry: PatternGeometryTruth | None = None
    huber: HuberFigureTruth | None = None

    def __post_init__(self) -> None:
        if not self.bodies:
            raise ValueError("AspectPattern invariant failed: bodies must not be empty")
        if self.apex is not None and self.apex not in self.bodies:
            raise ValueError("AspectPattern invariant failed: apex must be one of bodies")
        if self.huber is not None:
            members = {body for vertex in self.huber.vertex_members for body in vertex} or set(self.huber.vertex_bodies)
            if self.name not in HUBER_FIGURE_NAMES or members != set(self.bodies):
                raise ValueError("AspectPattern Huber figure must match the registered name and bodies")
            drawn = {
                (frozenset((link.body1, link.body2)), link.angle_deg)
                for link in self.huber.links if link.state != "absent"
            }
            if drawn != {(frozenset((aspect.body1, aspect.body2)), aspect.angle) for aspect in self.aspects}:
                raise ValueError("AspectPattern aspects must match the drawn Huber links")
        if self.geometry is not None:
            if not isinstance(self.geometry, PatternGeometryTruth):
                raise ValueError("AspectPattern geometry must preserve template truth")
            if (self.geometry.template.name != self.name
                    or frozenset(self.geometry.vertex_bodies) != frozenset(self.bodies)):
                raise ValueError("AspectPattern geometry must match name and bodies")
            template = self.geometry.template
            vertices = self.geometry.vertex_bodies
            expected_apex = None if template.apex_index is None else vertices[template.apex_index]
            if self.apex != expected_apex:
                raise ValueError("AspectPattern apex must match its geometric vertex")
            if len(self.aspects) != len(template.edges) or any(
                sum({aspect.body1, aspect.body2} == {vertices[i], vertices[j]}
                    and abs(aspect.angle - float(turn * 360)) <= 1e-6
                    for aspect in self.aspects) != 1
                for i, j, turn in template.edges
            ):
                raise ValueError("AspectPattern aspects must cover the complete geometric layout")
        if self.detection_truth is not None:
            if self.detection_truth.pattern_name != self.name:
                raise ValueError("AspectPattern invariant failed: detection_truth pattern_name must match name")
            truth_bodies = tuple(role.body for role in self.detection_truth.body_roles)
            if frozenset(truth_bodies) != frozenset(self.bodies):
                raise ValueError("AspectPattern invariant failed: detection_truth body roles must match pattern bodies")
            if self.apex is not None and not any(
                role.body == self.apex and role.role == "apex"
                for role in self.detection_truth.body_roles
            ):
                raise ValueError("AspectPattern invariant failed: apex-bearing patterns must preserve an apex body role")
        if self.classification is not None:
            if self.classification.pattern_name != self.name:
                raise ValueError("AspectPattern invariant failed: classification pattern_name must match name")
            if self.classification.body_count != len(self.bodies):
                raise ValueError("AspectPattern invariant failed: classification body_count must match bodies")
            if self.classification.has_apex != (self.apex is not None):
                raise ValueError("AspectPattern invariant failed: classification has_apex must match apex presence")
        if self.detection_truth is not None and self.classification is not None:
            if self.classification.detector != self.detection_truth.detector:
                raise ValueError("AspectPattern invariant failed: classification detector must match detection truth")
            if self.classification.source_kind.value != self.detection_truth.source_kind:
                raise ValueError("AspectPattern invariant failed: classification source_kind must match detection truth")
            expected_roles = tuple(
                PatternBodyRoleClassification(body=role.body, role=PatternBodyRoleKind(role.role))
                for role in self.detection_truth.body_roles
            )
            if self.classification.body_roles != expected_roles:
                raise ValueError("AspectPattern invariant failed: classification body_roles must match detection truth")
        aspect_signatures = {
            _aspect_signature(aspect)
            for aspect in self.aspects
        }
        if self.all_contributions:
            all_contribution_signatures = {
                _aspect_signature(contribution.aspect)
                for contribution in self.all_contributions
            }
            if len(all_contribution_signatures) != len(self.all_contributions):
                raise ValueError("AspectPattern invariant failed: all_contributions must not repeat aspects")
            if all_contribution_signatures != aspect_signatures:
                raise ValueError("AspectPattern invariant failed: all_contributions must match pattern aspects")
            if any(contribution.pattern_name != self.name for contribution in self.all_contributions):
                raise ValueError("AspectPattern invariant failed: all_contributions must match pattern name")
            expected_bodies = frozenset(self.bodies)
            if any({contribution.body1, contribution.body2} - expected_bodies for contribution in self.all_contributions):
                raise ValueError("AspectPattern invariant failed: all_contributions must only reference pattern bodies")
        if self.contributions:
            contribution_signatures = {
                _contribution_signature(contribution)
                for contribution in self.contributions
            }
            if len(contribution_signatures) != len(self.contributions):
                raise ValueError("AspectPattern invariant failed: contributions must not repeat aspect relations")
            if self.all_contributions:
                all_contribution_signatures = {
                    _contribution_signature(contribution)
                    for contribution in self.all_contributions
                }
                if not contribution_signatures <= all_contribution_signatures:
                    raise ValueError("AspectPattern invariant failed: contributions must be a subset of all_contributions")
                if contribution_signatures != all_contribution_signatures:
                    raise ValueError("AspectPattern invariant failed: contributions must match all_contributions under current doctrine")
            elif {
                _aspect_signature(contribution.aspect)
                for contribution in self.contributions
            } != aspect_signatures:
                raise ValueError("AspectPattern invariant failed: contributions must match pattern aspects")
            if any(contribution.pattern_name != self.name for contribution in self.contributions):
                raise ValueError("AspectPattern invariant failed: contributions must match pattern name")
            expected_bodies = frozenset(self.bodies)
            if any({contribution.body1, contribution.body2} - expected_bodies for contribution in self.contributions):
                raise ValueError("AspectPattern invariant failed: contributions must only reference pattern bodies")
        if self.condition_profile is not None:
            if self.classification is None:
                raise ValueError("AspectPattern invariant failed: condition_profile requires classification")
            if self.condition_profile.pattern_name != self.name:
                raise ValueError("AspectPattern invariant failed: condition_profile pattern_name must match name")
            if self.condition_profile.detector != self.classification.detector:
                raise ValueError("AspectPattern invariant failed: condition_profile detector must match classification")
            if self.condition_profile.source_kind is not self.classification.source_kind:
                raise ValueError("AspectPattern invariant failed: condition_profile source_kind must match classification")
            if self.condition_profile.symmetry is not self.classification.symmetry:
                raise ValueError("AspectPattern invariant failed: condition_profile symmetry must match classification")
            if self.condition_profile.body_count != len(self.bodies):
                raise ValueError("AspectPattern invariant failed: condition_profile body_count must match bodies")
            if self.condition_profile.has_apex != (self.apex is not None):
                raise ValueError("AspectPattern invariant failed: condition_profile has_apex must match apex presence")
            if self.condition_profile.contribution_count != len(self.contributions):
                raise ValueError("AspectPattern invariant failed: condition_profile contribution_count must match contributions")
            if self.condition_profile.all_contribution_count != len(self.all_contributions):
                raise ValueError("AspectPattern invariant failed: condition_profile all_contribution_count must match all_contributions")
            expected_structured_count = sum(
                contribution.role is not PatternAspectRoleKind.MEMBER_LINK
                for contribution in self.all_contributions
            )
            if self.condition_profile.structured_contribution_count != expected_structured_count:
                raise ValueError("AspectPattern invariant failed: condition_profile structured_contribution_count must match contributions")
            if self.condition_profile.generic_contribution_count != len(self.all_contributions) - expected_structured_count:
                raise ValueError("AspectPattern invariant failed: condition_profile generic_contribution_count must match contributions")

    def __repr__(self) -> str:
        parts = " - ".join(self.bodies)
        apex_str = f" [apex: {self.apex}]" if self.apex else ""
        return f"{self.name}: {parts}{apex_str}"

    @property
    def detector(self) -> str | None:
        """Return the detector name when preserved truth is available."""

        if self.classification is not None:
            return self.classification.detector
        if self.detection_truth is not None:
            return self.detection_truth.detector
        return None

    @property
    def source_kind(self) -> PatternSourceKind | None:
        """Return the typed source kind when classification is available."""

        if self.classification is not None:
            return self.classification.source_kind
        if self.detection_truth is not None:
            return PatternSourceKind(self.detection_truth.source_kind)
        return None

    @property
    def symmetry_kind(self) -> PatternSymmetryKind | None:
        """Return the typed symmetry classification when available."""

        if self.classification is not None:
            return self.classification.symmetry
        if self.apex is not None:
            return PatternSymmetryKind.APEX_BEARING
        if self.detection_truth is not None:
            return PatternSymmetryKind.SYMMETRIC
        return None

    @property
    def body_role_kinds(self) -> tuple[PatternBodyRoleKind, ...]:
        """Return the typed body-role kinds for this pattern when available."""

        if self.classification is not None:
            return tuple(role.role for role in self.classification.body_roles)
        if self.detection_truth is not None:
            return tuple(PatternBodyRoleKind(role.role) for role in self.detection_truth.body_roles)
        return ()

    @property
    def is_position_based(self) -> bool:
        """Return True when this pattern was detected from positions rather than aspects."""

        return self.source_kind is PatternSourceKind.POSITION

    @property
    def is_apex_bearing(self) -> bool:
        """Return True when this pattern has an explicit apex-bearing structure."""

        return self.symmetry_kind is PatternSymmetryKind.APEX_BEARING

    @property
    def contribution_roles(self) -> tuple[PatternAspectRoleKind, ...]:
        """Return the typed contribution roles for this pattern."""

        return tuple(contribution.role for contribution in self.contributions)

    @property
    def admitted_contributions(self) -> tuple[PatternAspectContribution, ...]:
        """Return the admitted contributing aspect relations for this pattern."""

        return self.contributions

    @property
    def all_contribution_roles(self) -> tuple[PatternAspectRoleKind, ...]:
        """Return the roles for the full preserved contribution surface."""

        return tuple(contribution.role for contribution in self.all_contributions)

    @property
    def contribution_count(self) -> int:
        """Return the admitted contribution count."""

        return len(self.contributions)

    @property
    def all_contribution_count(self) -> int:
        """Return the full preserved contribution count."""

        return len(self.all_contributions)

    @property
    def has_contributions(self) -> bool:
        """Return True when the pattern has admitted aspect contributions."""

        return bool(self.contributions)

    @property
    def condition_state(self) -> PatternConditionState | None:
        """Return the integrated structural condition state when available."""

        if self.condition_profile is None:
            return None
        return self.condition_profile.state

    def evaluate_coherence(
        self,
        *,
        positions: Mapping[str, float] | None = None,
        speeds: Mapping[str, float] | None = None,
        reference_frame: str = "geocentric_ecliptic",
        timescale: str = "UT1",
        exact_tolerance_deg: float = 1e-9,
        rate_tolerance_deg_per_day: float = 1e-12,
    ) -> PatternCoherenceResult:
        """
        Evaluate qualitative geometric coherence and instantaneous motion state.

        Delegates to ``moira.pattern_coherence.evaluate_pattern_coherence``.
        """
        return evaluate_pattern_coherence(
            self,
            positions=positions,
            speeds=speeds,
            reference_frame=reference_frame,
            timescale=timescale,
            exact_tolerance_deg=exact_tolerance_deg,
            rate_tolerance_deg_per_day=rate_tolerance_deg_per_day,
        )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _build_aspect_map(
    aspects: list[AspectData],
) -> dict[tuple[str, str], tuple[AspectData, ...]]:
    """Build a deterministic bidirectional pair-to-aspects lookup."""

    buckets: dict[tuple[str, str], list[AspectData]] = {}
    for asp in aspects:
        buckets.setdefault((asp.body1, asp.body2), []).append(asp)
        buckets.setdefault((asp.body2, asp.body1), []).append(asp)
    return {
        pair: tuple(
            sorted(
                candidates,
                key=lambda item: (_aspect_signature(item), repr(item)),
            )
        )
        for pair, candidates in buckets.items()
    }


def _get_aspect(
    aspect_map: dict[tuple[str, str], tuple[AspectData, ...]],
    b1: str,
    b2: str,
    target_angle: float,
    orb: float,
) -> AspectData | None:
    """
    Return the aspect between b1 and b2 if it was admitted within ``orb``
    degrees of ``target_angle``, else None.

    Admission test: asp.angle matches target_angle and asp.orb <= orb.
    The asp.orb field encodes angular deviation from the aspect definition
    that admitted the pair, so it is only meaningful after checking that the
    admitted aspect is the same angle this pattern edge requested.
    """
    admitted = [
        aspect
        for aspect in aspect_map.get((b1, b2), ())
        if abs(float(aspect.angle) - float(target_angle)) <= 1e-6
        and aspect.orb <= orb
    ]
    if not admitted:
        return None
    return min(
        admitted,
        key=lambda item: (_aspect_signature(item), repr(item)),
    )


def _dedup_patterns(patterns: list[AspectPattern]) -> list[AspectPattern]:
    """
    Remove duplicate patterns.  Two patterns are duplicates when they share
    the same name and the same body set.  The first occurrence is kept.
    """
    seen: set[tuple[str, frozenset[str]]] = set()
    unique: list[AspectPattern] = []
    for p in patterns:
        key = (p.name, frozenset(p.bodies))
        if key not in seen:
            seen.add(key)
            unique.append(p)
    return unique


def _validate_positions(positions: dict[str, float]) -> dict[str, float]:
    """Validate chart positions for pattern computation."""

    normalized: dict[str, float] = {}
    for body, longitude in positions.items():
        if not isinstance(body, str) or not body.strip():
            raise ValueError("Pattern positions must use non-empty body names")
        if not isinstance(longitude, (int, float)) or not math.isfinite(longitude):
            raise ValueError("Pattern positions must use finite longitudes")
        normalized_name = body.strip()
        if normalized_name in normalized:
            raise ValueError("Pattern positions must not repeat body names")
        normalized[normalized_name] = float(longitude)
    return dict(sorted(normalized.items()))


def _validate_aspects(aspects: list[AspectData]) -> list[AspectData]:
    """Validate pre-computed aspects for pattern computation."""

    validated: list[AspectData] = []
    for aspect in aspects:
        if not aspect.body1 or not aspect.body2:
            raise ValueError("Pattern aspects must use non-empty body names")
        if aspect.body1 == aspect.body2:
            raise ValueError("Pattern aspects must connect two distinct bodies")
        if not math.isfinite(aspect.angle) or not math.isfinite(aspect.orb) or not math.isfinite(aspect.allowed_orb):
            raise ValueError("Pattern aspects must use finite angles and orbs")
        if aspect.orb < 0 or aspect.allowed_orb < 0:
            raise ValueError("Pattern aspects must use non-negative orbs")
        validated.append(aspect)
    return validated


def _bodies_from(aspects: list[AspectData]) -> list[str]:
    """Sorted unique body list from an aspect list."""
    return sorted({asp.body1 for asp in aspects} | {asp.body2 for asp in aspects})


def _aspect_signature(aspect: AspectData) -> tuple[str, str, str, float, float, float]:
    """Return a deterministic signature for one admitted aspect relation."""

    bodies = tuple(sorted((aspect.body1, aspect.body2)))
    return (
        bodies[0],
        bodies[1],
        aspect.aspect,
        aspect.angle,
        aspect.orb,
        aspect.allowed_orb,
    )


def _aspect_endpoint_signature(aspect: AspectData) -> tuple[str, str]:
    """Return a canonical unordered endpoint signature for one aspect."""

    return tuple(sorted((aspect.body1, aspect.body2)))


def _contribution_signature(
    contribution: PatternAspectContribution,
) -> tuple[str, str, str, str, str, float, float, float]:
    """Return a deterministic signature for one formal pattern contribution."""

    return (
        contribution.pattern_name,
        contribution.role.value,
        contribution.body1,
        contribution.body2,
        contribution.aspect_name,
        contribution.aspect_angle,
        contribution.aspect.orb,
        contribution.aspect.allowed_orb,
    )


def _derive_pattern_condition_state(
    *,
    all_contributions: tuple[PatternAspectContribution, ...],
) -> PatternConditionState:
    """Derive a structural condition state from preserved contribution truth."""

    if not all_contributions:
        return PatternConditionState.WEAKENED
    structured_count = sum(
        contribution.role is not PatternAspectRoleKind.MEMBER_LINK
        for contribution in all_contributions
    )
    if structured_count == len(all_contributions):
        return PatternConditionState.REINFORCED
    return PatternConditionState.MIXED


def _build_pattern_condition_profile(
    *,
    name: str,
    classification: PatternClassification,
    contributions: tuple[PatternAspectContribution, ...],
    all_contributions: tuple[PatternAspectContribution, ...],
) -> PatternConditionProfile:
    """Build the integrated per-pattern condition profile."""

    structured_count = sum(
        contribution.role is not PatternAspectRoleKind.MEMBER_LINK
        for contribution in all_contributions
    )
    return PatternConditionProfile(
        pattern_name=name,
        detector=classification.detector,
        source_kind=classification.source_kind,
        symmetry=classification.symmetry,
        body_count=classification.body_count,
        has_apex=classification.has_apex,
        contribution_count=len(contributions),
        all_contribution_count=len(all_contributions),
        structured_contribution_count=structured_count,
        generic_contribution_count=len(all_contributions) - structured_count,
        state=_derive_pattern_condition_state(all_contributions=all_contributions),
    )


def _pattern_profile_rank(
    profile: PatternConditionProfile,
) -> tuple[int, int, int, str, str]:
    """Return a deterministic structural ranking key for one pattern profile."""

    state_rank = {
        PatternConditionState.REINFORCED: 2,
        PatternConditionState.MIXED: 1,
        PatternConditionState.WEAKENED: 0,
    }[profile.state]
    return (
        state_rank,
        profile.structured_contribution_count,
        profile.body_count,
        profile.pattern_name,
        profile.detector,
    )


def _pattern_node_id(pattern_name: str) -> str:
    """Return the stable node id for a pattern node."""

    return f"pattern:{pattern_name}"


def _body_node_id(body: str) -> str:
    """Return the stable node id for a body node."""

    return f"body:{body}"


def _build_body_roles(
    bodies: tuple[str, ...],
    *,
    apex: str | None = None,
    role_overrides: dict[str, str] | None = None,
) -> tuple[PatternBodyRoleTruth, ...]:
    """Build deterministic body-role truth for one detected pattern."""

    role_overrides = role_overrides or {}
    roles: list[PatternBodyRoleTruth] = []
    for body in bodies:
        if body in role_overrides:
            role = role_overrides[body]
        elif apex is not None and body == apex:
            role = "apex"
        else:
            role = "member"
        roles.append(PatternBodyRoleTruth(body=body, role=role))
    return tuple(roles)


PatternOrbs = Mapping[str | float, float] | tuple[tuple[float, float], ...] | None

# Default detection limits for the patterns with their own doctrine. Every other
# layout uses the aspect catalog's default orb. All of these scale by orb_factor.
_DETECTOR_ORBS: Mapping[str, Mapping[str, float]] = MappingProxyType({
    "T-Square": {"Opposition": 8.0, "Square": 7.0},
    "Grand Trine": {"Trine": 7.0},
    "Grand Cross": {"Opposition": 8.0, "Square": 7.0},
    "Yod": {"Sextile": 3.0, "Quincunx": 3.0},
    "Mystic Rectangle": {"Trine": 7.0, "Sextile": 5.0, "Opposition": 8.0},
    "Kite": {"Trine": 7.0, "Sextile": 5.0, "Opposition": 8.0},
    "Minor Grand Trine": {"Trine": 7.0, "Sextile": 3.0},
    "Grand Sextile": {"Sextile": 3.0, "Trine": 7.0, "Opposition": 8.0},
    "Thor's Hammer": {"Square": 5.0, "Sesquiquadrate": 2.0},
    "Boomerang Yod": {"Sextile": 3.0, "Quincunx": 3.0, "Opposition": 5.0},
    "Wedge": {"Opposition": 8.0, "Trine": 5.0, "Sextile": 5.0},
    "Cradle": {"Opposition": 8.0, "Trine": 7.0, "Sextile": 5.0},
    "Sextile Chain": {"Opposition": 8.0, "Sextile": 5.0},
    "Hard Wedge": {"Opposition": 8.0, "Semisquare": 2.0, "Sesquiquadrate": 2.0},
    "Quintile Triangle": {"Quintile": 2.0, "Biquintile": 2.0},
    "Septile Triangle": {"Septile": 1.5, "Biseptile": 1.5, "Triseptile": 1.5},
})


def _checked_orb(label: object, value: object) -> float:
    """Return one explicit orb, refusing anything but a positive finite number."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise ValueError(f"Pattern orb for {label!r} must be a positive finite number")
    return float(value)


def _normalized_pattern_orbs(orbs: PatternOrbs) -> dict[float, float]:
    """Return exact limits keyed by catalog angle, from aspect names or catalog angles."""
    if not orbs:
        return {}
    items = orbs.items() if isinstance(orbs, Mapping) else orbs
    normalized: dict[float, float] = {}
    for key, value in items:
        if isinstance(key, str):
            angle = resolve_aspect(key).angle
        elif isinstance(key, (int, float)) and not isinstance(key, bool):
            angle = next((d.angle for d in ASPECT_DEFINITIONS if abs(d.angle - key) <= 1e-9), None)
            if angle is None:
                raise ValueError(f"Pattern orbs angle {key!r} is not a catalog aspect")
        else:
            raise ValueError("Pattern orbs must be keyed by aspect name or catalog angle")
        normalized[angle] = _checked_orb(key, value)
    return normalized


def _resolved_limit(
    default: float, angle: float, orb_factor: float, orbs: dict[float, float], pattern_orb: float | None,
) -> float:
    """Apply the one precedence rule: pattern orb, then aspect orbs, then the factor."""
    if pattern_orb is not None:
        return _checked_orb("pattern_orb", pattern_orb)
    if orbs:
        return orbs.get(angle, default)
    return default * orb_factor


def _detector_orb(
    pattern: str, aspect: str, orb_factor: float, orbs: PatternOrbs, pattern_orb: float | None = None,
) -> float:
    """Return one named detector's limit under the precedence rule."""
    angle = resolve_aspect(aspect).angle
    return _resolved_limit(_DETECTOR_ORBS[pattern][aspect], angle, orb_factor, _normalized_pattern_orbs(orbs), pattern_orb)


def _catalog_orb(definition, orb_factor: float, orbs: dict[float, float] | None, pattern_orb: float | None = None) -> float:
    """Return one catalog limit under the precedence rule."""
    return _resolved_limit(definition.default_orb, definition.angle, orb_factor, orbs or {}, pattern_orb)


def _aspect_scan_orbs(
    orb_factor: float, orbs: PatternOrbs, pattern_orbs: Mapping[str, float] | tuple | None = None,
) -> dict[float, float] | None:
    """Widen the aspect search to every explicit limit, leaving the default search untouched."""
    normalized = _normalized_pattern_orbs(orbs)
    widest_pattern_orb = max(dict(pattern_orbs or ()).values(), default=None)
    if not normalized and widest_pattern_orb is None:
        return None
    return {
        d.angle: max(_catalog_orb(d, orb_factor, normalized), widest_pattern_orb or 0.0)
        for d in ASPECT_DEFINITIONS
    }


def _applied_orbs(
    name: str, aspects: tuple[AspectData, ...], orb_factor: float, orbs: PatternOrbs, pattern_orb: float | None = None,
) -> tuple[tuple[str, float], ...]:
    """Record the limit each aspect in this pattern was admitted under."""
    normalized = _normalized_pattern_orbs(orbs)
    applied: dict[str, float] = {}
    for aspect in aspects:
        if name in _DETECTOR_ORBS and aspect.aspect in _DETECTOR_ORBS[name]:
            applied[aspect.aspect] = _detector_orb(name, aspect.aspect, orb_factor, normalized, pattern_orb)
        else:
            applied[aspect.aspect] = _catalog_orb(resolve_aspect(aspect.aspect), orb_factor, normalized, pattern_orb)
    return tuple(sorted(applied.items()))


def _make_pattern(
    *,
    name: str,
    bodies: tuple[str, ...],
    aspects: tuple[AspectData, ...],
    detector: str,
    orb_factor: float,
    apex: str | None = None,
    source_kind: str = "aspect",
    role_overrides: dict[str, str] | None = None,
    aspect_role_overrides: dict[tuple[str, str], PatternAspectRoleKind] | None = None,
    centroid_longitude: float | None = None,
    max_body_distance: float | None = None,
    orb_limit: float | None = None,
    geometry: PatternGeometryTruth | None = None,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
    huber: HuberFigureTruth | None = None,
) -> AspectPattern:
    """Construct an AspectPattern with preserved detector-path truth."""

    detection_truth = PatternDetectionTruth(
        pattern_name=name,
        detector=detector,
        source_kind=source_kind,
        orb_factor=orb_factor,
        body_roles=_build_body_roles(bodies, apex=apex, role_overrides=role_overrides),
        centroid_longitude=centroid_longitude,
        max_body_distance=max_body_distance,
        orb_limit=orb_limit,
        applied_orbs=() if huber is not None else _applied_orbs(name, aspects, orb_factor, orbs, pattern_orb),
    )
    classification = _classify_pattern_truth(name=name, bodies=bodies, apex=apex, detection_truth=detection_truth)
    contributions = _build_pattern_contributions(
        name=name,
        aspects=aspects,
        classification=classification,
        role_overrides=aspect_role_overrides,
    )
    condition_profile = _build_pattern_condition_profile(
        name=name,
        classification=classification,
        contributions=contributions,
        all_contributions=contributions,
    )
    return AspectPattern(
        name=name,
        bodies=bodies,
        aspects=aspects,
        apex=apex,
        detection_truth=detection_truth,
        classification=classification,
        all_contributions=contributions,
        contributions=contributions,
        condition_profile=condition_profile,
        geometry=geometry,
        huber=huber,
    )


def _classify_pattern_truth(
    *,
    name: str,
    bodies: tuple[str, ...],
    apex: str | None,
    detection_truth: PatternDetectionTruth,
) -> PatternClassification:
    """Classify preserved pattern truth without changing its meaning."""

    return PatternClassification(
        pattern_name=name,
        detector=detection_truth.detector,
        source_kind=PatternSourceKind(detection_truth.source_kind),
        symmetry=(
            PatternSymmetryKind.APEX_BEARING
            if apex is not None
            else PatternSymmetryKind.SYMMETRIC
        ),
        body_count=len(bodies),
        has_apex=apex is not None,
        body_roles=tuple(
            PatternBodyRoleClassification(body=role.body, role=PatternBodyRoleKind(role.role))
            for role in detection_truth.body_roles
        ),
    )


def _classify_contribution_role(
    aspect: AspectData,
    *,
    classification: PatternClassification,
) -> PatternAspectRoleKind:
    """Classify one contributing aspect from already-preserved body-role truth."""

    roles_by_body = {role.body: role.role for role in classification.body_roles}
    endpoint_roles = {roles_by_body[aspect.body1], roles_by_body[aspect.body2]}
    if PatternBodyRoleKind.APEX in endpoint_roles:
        return PatternAspectRoleKind.APEX_LINK
    if endpoint_roles == {PatternBodyRoleKind.BASE}:
        return PatternAspectRoleKind.BASE_LINK
    if endpoint_roles == {PatternBodyRoleKind.AXIS}:
        return PatternAspectRoleKind.AXIS_LINK
    if endpoint_roles == {PatternBodyRoleKind.CYCLE_MEMBER}:
        return PatternAspectRoleKind.CYCLE_LINK
    if endpoint_roles & {PatternBodyRoleKind.SUPPORT, PatternBodyRoleKind.TAIL, PatternBodyRoleKind.BOOMERANG}:
        return PatternAspectRoleKind.SUPPORT_LINK
    return PatternAspectRoleKind.MEMBER_LINK


def _build_pattern_contributions(
    *,
    name: str,
    aspects: tuple[AspectData, ...],
    classification: PatternClassification,
    role_overrides: dict[tuple[str, str], PatternAspectRoleKind] | None = None,
) -> tuple[PatternAspectContribution, ...]:
    """Build the formal contributing aspect relations for one detected pattern."""

    aspect_endpoints = {_aspect_endpoint_signature(aspect) for aspect in aspects}
    if role_overrides is None:
        role_overrides = {}
    elif set(role_overrides) != aspect_endpoints:
        raise ValueError("Pattern contribution role overrides must cover pattern aspects exactly")
    return tuple(
        PatternAspectContribution(
            pattern_name=name,
            role=role_overrides.get(
                _aspect_endpoint_signature(aspect),
                _classify_contribution_role(aspect, classification=classification),
            ),
            body1=aspect.body1,
            body2=aspect.body2,
            aspect_name=aspect.aspect,
            aspect_angle=aspect.angle,
            aspect=aspect,
        )
        for aspect in aspects
    )


# ---------------------------------------------------------------------------
# Exact geometric template matching
# ---------------------------------------------------------------------------

_HUBER_SOURCE = (
    "APA Diploma Course, Figure 2.3.41, p. 93; "
    "https://astrologicalpsychology.org/wp-content/uploads/2023/12/"
    "33ea1-figures_2.3.40-43_aspect_figures.pdf"
)
_NAMED_LAYOUTS = {
    "Eye": ((0, 30, 60), 1),
    "Irritation Triangle": ((0, 30, 180), 1),
    "Dominant Triangle": ((0, 90, 210), None),
    "Trapeze": ((0, 90, 150, 240), None),
    "Small Learning Triangle": ((0, 30, 90), None),
    "Medium Learning Triangle": ((0, 30, 120), None),
    "Large Learning Triangle": ((0, 60, 150), None),
    "Search Triangle": ((0, 30, 150), None),
    "Irritation Rectangle": ((0, 30, 180, 210), None),
    "Grand Quintile": ((0, 72, 144, 216, 288), None),
}
_NAMED_TEMPLATES = {
    name: GeometricPatternTemplate(
        name, tuple(Fraction(degree, 360) for degree in degrees), apex,
        "regular pentagon geometry" if name == "Grand Quintile" else _HUBER_SOURCE,
    )
    for name, (degrees, apex) in _NAMED_LAYOUTS.items()
}
_NAMED_TEMPLATES.update(MATHEMATICAL_PATTERN_TEMPLATES)


def _template_catalog(optional_sets: tuple[str, ...]):
    """Index only explicitly selected catalog members by exact turn fraction."""
    return {_aspect_turn(definition.name): definition
            for definition in tuple(Aspect.ALL) + _optional_definitions(optional_sets)}


def _check_templates(templates, catalog) -> None:
    """Reject malformed, repeated, or unavailable template definitions before matching."""
    if not isinstance(templates, tuple) or any(
        not isinstance(template, GeometricPatternTemplate) for template in templates
    ):
        raise ValueError("templates must be a tuple of GeometricPatternTemplate values")
    if len({_pattern_name_key(template.name) for template in templates}) != len(templates):
        raise ValueError("Template names must be unique")
    for template in templates:
        missing = sorted({turn for _, _, turn in template.edges if turn not in catalog})
        if missing:
            raise ValueError(
                f"Template {template.name!r} requires unavailable aspect fractions "
                f"{', '.join(map(str, missing))}; enable the required optional_sets"
            )


def _geometry_orientation(template, assigned, positions, catalog, orb_factor, orbs=None, pattern_orb=None):
    """Describe orientation against increasing longitude, retaining broad-orb ambiguity."""
    if positions is None:
        return None
    if template.reflection_symmetric:
        return "symmetric"
    forward = reflected = True
    origin = positions[assigned[0]]
    for index, body in enumerate(assigned[1:], 1):
        phase = template.phases[index]
        delta = (positions[body] - origin) % 360
        limit = _catalog_orb(catalog[min(phase, 1 - phase)], orb_factor, orbs, pattern_orb)
        forward &= angular_distance(delta, float(phase * 360)) <= limit + 1e-9
        reflected &= angular_distance(delta, float((1 - phase) * 360)) <= limit + 1e-9
    if forward != reflected:
        return "forward" if forward else "reflected"
    return "ambiguous"


def _match_geometric_template(
    template, aspect_map, bodies, catalog, orb_factor, positions, detector, edge_cache, orbs=None, pattern_orb=None,
) -> list[AspectPattern]:
    """Backtrack over compatible edges, requiring the complete geometric pair ledger."""
    orbs = _normalized_pattern_orbs(orbs)
    count = len(template.phases)
    if len(bodies) < count:
        return []
    edge_turns = {(i, j): turn for i, j, turn in template.edges}
    neighbors = {}
    for turn in set(edge_turns.values()):
        definition = catalog[turn]
        for first in bodies:
            compatible = set()
            for second in bodies:
                if first == second:
                    continue
                key = (turn, pattern_orb, *sorted((first, second)))
                if key not in edge_cache:
                    aspect = _get_aspect(
                        aspect_map, first, second, definition.angle,
                        _catalog_orb(definition, orb_factor, orbs, pattern_orb),
                    )
                    if aspect is not None and aspect.orb > aspect.allowed_orb + 1e-9:
                        aspect = None
                    if aspect is not None and positions is not None:
                        separation = angular_distance(positions[first], positions[second])
                        if (abs(separation - aspect.separation) > 1e-7
                                or abs(abs(separation - definition.angle) - aspect.orb) > 1e-7):
                            aspect = None
                    edge_cache[key] = aspect
                if edge_cache[key] is not None:
                    compatible.add(second)
            neighbors[turn, first] = compatible
    results = []
    seen = set()

    def visit(assigned):
        """Extend one deterministic vertex assignment using all previously bound edges."""
        index = len(assigned)
        if index == count:
            body_set = frozenset(assigned)
            if body_set in seen:
                return
            seen.add(body_set)
            aspects = tuple(edge_cache[(turn, pattern_orb, *sorted((assigned[i], assigned[j])))]
                            for i, j, turn in template.edges)
            apex = None if template.apex_index is None else assigned[template.apex_index]
            ordered = tuple(sorted(body_set - {apex})) + ((apex,) if apex is not None else ())
            roles = {body: "cycle_member" if apex is None else "base" for body in assigned}
            aspect_roles = None
            if apex is not None:
                roles[apex] = "apex"
            else:
                aspect_roles = {
                    _aspect_endpoint_signature(aspect): (
                        PatternAspectRoleKind.CYCLE_LINK
                        if j == i + 1 or (i == 0 and j == count - 1)
                        else (PatternAspectRoleKind.AXIS_LINK if turn == Fraction(1, 2)
                              else PatternAspectRoleKind.SUPPORT_LINK)
                    )
                    for (i, j, turn), aspect in zip(template.edges, aspects)
                }
            results.append(_make_pattern(
                name=template.name, bodies=ordered, aspects=aspects, apex=apex,
                detector=detector, orb_factor=orb_factor, orbs=orbs, pattern_orb=pattern_orb, role_overrides=roles,
                aspect_role_overrides=aspect_roles,
                geometry=PatternGeometryTruth(
                    template, tuple(assigned),
                    _geometry_orientation(template, assigned, positions, catalog, orb_factor, orbs, pattern_orb),
                ),
            ))
            return
        candidates = set(bodies) - set(assigned)
        for previous, body in enumerate(assigned):
            candidates &= neighbors[edge_turns[previous, index], body]
        for body in sorted(candidates):
            visit((*assigned, body))

    visit(())
    return results


def find_geometric_patterns(
    positions: dict[str, float],
    templates: tuple[GeometricPatternTemplate, ...],
    *,
    aspects: list[AspectData] | None = None,
    optional_sets: tuple[str, ...] = (),
    orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orbs: Mapping[str, float] | None = None,
) -> list[AspectPattern]:
    """Match exact closed layouts using selected catalog aspects and their default orbs.

    Every pair must be admitted within both its catalog orb times orb_factor
    and its supplied allowed_orb, with separation truth consistent with the
    positions. Optional aspects are never enabled implicitly by a template.
    Results preserve exact phases, the body-to-vertex mapping, and orientation;
    no qualitative or interpretive strength is assigned.
    """
    positions = _validate_positions(positions)
    policy = _validate_policy(PatternComputationPolicy(
        orb_factor=orb_factor, optional_sets=optional_sets, templates=templates, orbs=orbs or (),
        pattern_orbs=pattern_orbs or (),
    ))
    catalog = _template_catalog(policy.optional_sets)
    _check_templates(templates, catalog)
    if aspects is None:
        aspects = find_aspects(positions, tier=2, optional_sets=policy.optional_sets,
                               orb_factor=orb_factor,
                               orbs=_aspect_scan_orbs(orb_factor, policy.orbs, policy.pattern_orbs))
    else:
        aspects = _validate_aspects(aspects)
    aspect_map = _build_aspect_map(aspects)
    cache = {}
    found = []
    for template in templates:
        found.extend(_match_geometric_template(
            template, aspect_map, sorted(positions), catalog, orb_factor, positions,
            "find_geometric_patterns", cache, policy.orbs, dict(policy.pattern_orbs).get(template.name),
        ))
    return sorted(found, key=lambda pattern: (pattern.name, pattern.bodies))


def _find_named_template(
    aspects, name, orb_factor, detector, positions=None, optional_sets=(), orbs=None, pattern_orb=None,
):
    """Use shared geometry for a source-qualified built-in detector."""
    _validate_policy(PatternComputationPolicy(orb_factor=orb_factor))
    aspects = _validate_aspects(aspects)
    bodies = _bodies_from(aspects) if positions is None else sorted(positions)
    catalog = _template_catalog(optional_sets)
    _check_templates((_NAMED_TEMPLATES[name],), catalog)
    return _match_geometric_template(
        _NAMED_TEMPLATES[name], _build_aspect_map(aspects), bodies,
        catalog, orb_factor, positions, detector, {}, orbs, pattern_orb,
    )


def find_mathematical_patterns(
    positions: dict[str, float],
    *,
    include: list[str] | None = None,
    optional_sets: tuple[str, ...] = (),
    orb_factor: float = 1.0,
    aspects: list[AspectData] | None = None,
    dominant_only: bool = False,
) -> list[AspectPattern]:
    """Find the ten named mathematical constructions, subject to catalog availability.

    Eight use standard aspects. The two H13 Spectrum layouts require explicit
    H13 selection; default searches omit unavailable layouts. An explicit
    request without the required set raises ValueError. Names describe exact
    geometric constructions, with no assigned interpretive meaning.
    """
    optional_sets = _normalized_optional_sets(optional_sets)
    if include is None:
        names = [name for name, template in MATHEMATICAL_PATTERN_TEMPLATES.items()
                 if set(template.required_optional_sets) <= set(optional_sets)]
    else:
        names = [resolve_pattern(name) for name in include]
        if any(name not in MATHEMATICAL_PATTERN_TEMPLATES for name in names):
            raise ValueError("Mathematical pattern selection must name a mathematical construction")
    return find_all_patterns(
        positions, aspects=aspects, include=names, optional_sets=optional_sets,
        orb_factor=orb_factor, dominant_only=dominant_only,
    )


def find_small_learning_triangles(aspects: list[AspectData], orb_factor: float = 1.0, orbs: PatternOrbs = None, pattern_orb: float | None = None) -> list[AspectPattern]:
    """Huber Small Learning Triangle: 30, 60, 90 degrees; catalog orbs times orb_factor."""
    return _find_named_template(aspects, "Small Learning Triangle", orb_factor,
                                "find_small_learning_triangles", orbs=orbs, pattern_orb=pattern_orb)


def find_medium_learning_triangles(aspects: list[AspectData], orb_factor: float = 1.0, orbs: PatternOrbs = None, pattern_orb: float | None = None) -> list[AspectPattern]:
    """Huber Medium Learning Triangle: 30, 90, 120 degrees; catalog orbs times orb_factor."""
    return _find_named_template(aspects, "Medium Learning Triangle", orb_factor,
                                "find_medium_learning_triangles", orbs=orbs, pattern_orb=pattern_orb)


def find_large_learning_triangles(aspects: list[AspectData], orb_factor: float = 1.0, orbs: PatternOrbs = None, pattern_orb: float | None = None) -> list[AspectPattern]:
    """Huber Large Learning Triangle: 60, 90, 150 degrees; catalog orbs times orb_factor."""
    return _find_named_template(aspects, "Large Learning Triangle", orb_factor,
                                "find_large_learning_triangles", orbs=orbs, pattern_orb=pattern_orb)


def find_search_triangles(aspects: list[AspectData], orb_factor: float = 1.0, orbs: PatternOrbs = None, pattern_orb: float | None = None) -> list[AspectPattern]:
    """Huber Search Triangle: 30, 120, 150 degrees; catalog orbs times orb_factor."""
    return _find_named_template(aspects, "Search Triangle", orb_factor, "find_search_triangles", orbs=orbs, pattern_orb=pattern_orb)


def find_irritation_rectangles(aspects: list[AspectData], orb_factor: float = 1.0, orbs: PatternOrbs = None, pattern_orb: float | None = None) -> list[AspectPattern]:
    """Huber Irritation Rectangle: two each of 30, 150, 180 degrees; catalog orbs."""
    return _find_named_template(aspects, "Irritation Rectangle", orb_factor,
                                "find_irritation_rectangles", orbs=orbs, pattern_orb=pattern_orb)


# ---------------------------------------------------------------------------
# Pattern detectors — classical
# ---------------------------------------------------------------------------

def find_t_squares(
    aspects: list[AspectData],
    orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """
    T-Square: body_A opposition body_B, both square body_C (apex).

    Orbs: opposition 8° * orb_factor, square 7° * orb_factor.
    """
    opp_orb = _detector_orb("T-Square", "Opposition", orb_factor, orbs, pattern_orb)
    sq_orb  = _detector_orb("T-Square", "Square", orb_factor, orbs, pattern_orb)
    aspect_map = _build_aspect_map(aspects)
    bodies = _bodies_from(aspects)
    results: list[AspectPattern] = []

    for a, b, c in combinations(bodies, 3):
        for apex, p1, p2 in [(c, a, b), (a, b, c), (b, a, c)]:
            opp_asp = _get_aspect(aspect_map, p1, p2, 180.0, opp_orb)
            sq1_asp = _get_aspect(aspect_map, p1, apex, 90.0, sq_orb)
            sq2_asp = _get_aspect(aspect_map, p2, apex, 90.0, sq_orb)
            if opp_asp and sq1_asp and sq2_asp:
                results.append(_make_pattern(
                    name="T-Square",
                    bodies=(*sorted([p1, p2]), apex),
                    aspects=(opp_asp, sq1_asp, sq2_asp),
                    apex=apex,
                    detector="find_t_squares",
                    orb_factor=orb_factor,
                    orbs=orbs,
                    pattern_orb=pattern_orb,
                    role_overrides={p1: "base", p2: "base"},
                ))
                break

    return _dedup_patterns(results)


def find_grand_trines(
    aspects: list[AspectData],
    orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """
    Grand Trine: three bodies all trine (120°) each other.

    Orb: 7° * orb_factor.
    """
    trine_orb = _detector_orb("Grand Trine", "Trine", orb_factor, orbs, pattern_orb)
    aspect_map = _build_aspect_map(aspects)
    bodies = _bodies_from(aspects)
    results: list[AspectPattern] = []

    for a, b, c in combinations(bodies, 3):
        t_ab = _get_aspect(aspect_map, a, b, 120.0, trine_orb)
        t_bc = _get_aspect(aspect_map, b, c, 120.0, trine_orb)
        t_ac = _get_aspect(aspect_map, a, c, 120.0, trine_orb)
        if t_ab and t_bc and t_ac:
            results.append(_make_pattern(
                name="Grand Trine",
                bodies=tuple(sorted([a, b, c])),
                aspects=(t_ab, t_bc, t_ac),
                detector="find_grand_trines",
                orb_factor=orb_factor,
                orbs=orbs,
                pattern_orb=pattern_orb,
                role_overrides={body: "cycle_member" for body in (a, b, c)},
            ))

    return _dedup_patterns(results)


def find_grand_crosses(
    aspects: list[AspectData],
    orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """
    Grand Cross: two oppositions and four squares forming a closed cross.

    Orbs: opposition 8° * orb_factor, square 7° * orb_factor.
    """
    opp_orb = _detector_orb("Grand Cross", "Opposition", orb_factor, orbs, pattern_orb)
    sq_orb  = _detector_orb("Grand Cross", "Square", orb_factor, orbs, pattern_orb)
    aspect_map = _build_aspect_map(aspects)
    bodies = _bodies_from(aspects)
    results: list[AspectPattern] = []

    for a, b, c, d in combinations(bodies, 4):
        pairs = [((a, b), (c, d)), ((a, c), (b, d)), ((a, d), (b, c))]
        for (p, q), (r, s) in pairs:
            opp1 = _get_aspect(aspect_map, p, q, 180.0, opp_orb)
            opp2 = _get_aspect(aspect_map, r, s, 180.0, opp_orb)
            if not (opp1 and opp2):
                continue
            sq_pr = _get_aspect(aspect_map, p, r, 90.0, sq_orb)
            sq_rq = _get_aspect(aspect_map, r, q, 90.0, sq_orb)
            sq_qs = _get_aspect(aspect_map, q, s, 90.0, sq_orb)
            sq_sp = _get_aspect(aspect_map, s, p, 90.0, sq_orb)
            if sq_pr and sq_rq and sq_qs and sq_sp:
                results.append(_make_pattern(
                    name="Grand Cross",
                    bodies=tuple(sorted([a, b, c, d])),
                    aspects=(opp1, opp2, sq_pr, sq_rq, sq_qs, sq_sp),
                    detector="find_grand_crosses",
                    orb_factor=orb_factor,
                    orbs=orbs,
                    pattern_orb=pattern_orb,
                    role_overrides={body: "cycle_member" for body in (a, b, c, d)},
                    aspect_role_overrides={
                        _aspect_endpoint_signature(opp1): PatternAspectRoleKind.AXIS_LINK,
                        _aspect_endpoint_signature(opp2): PatternAspectRoleKind.AXIS_LINK,
                        _aspect_endpoint_signature(sq_pr): PatternAspectRoleKind.CYCLE_LINK,
                        _aspect_endpoint_signature(sq_rq): PatternAspectRoleKind.CYCLE_LINK,
                        _aspect_endpoint_signature(sq_qs): PatternAspectRoleKind.CYCLE_LINK,
                        _aspect_endpoint_signature(sq_sp): PatternAspectRoleKind.CYCLE_LINK,
                    },
                ))
                break

    return _dedup_patterns(results)


def find_yods(
    aspects: list[AspectData],
    orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """
    Yod (Finger of God): A sextile B, both quincunx (150°) C (apex).

    Orbs: sextile 3° * orb_factor, quincunx 3° * orb_factor.
    """
    sext_orb = _detector_orb("Yod", "Sextile", orb_factor, orbs, pattern_orb)
    qncx_orb = _detector_orb("Yod", "Quincunx", orb_factor, orbs, pattern_orb)
    aspect_map = _build_aspect_map(aspects)
    bodies = _bodies_from(aspects)
    results: list[AspectPattern] = []

    for a, b, c in combinations(bodies, 3):
        for apex, p1, p2 in [(c, a, b), (a, b, c), (b, a, c)]:
            sext = _get_aspect(aspect_map, p1, p2, 60.0, sext_orb)
            q1   = _get_aspect(aspect_map, p1, apex, 150.0, qncx_orb)
            q2   = _get_aspect(aspect_map, p2, apex, 150.0, qncx_orb)
            if sext and q1 and q2:
                results.append(_make_pattern(
                    name="Yod",
                    bodies=(*sorted([p1, p2]), apex),
                    aspects=(sext, q1, q2),
                    apex=apex,
                    detector="find_yods",
                    orb_factor=orb_factor,
                    orbs=orbs,
                    pattern_orb=pattern_orb,
                    role_overrides={p1: "base", p2: "base"},
                ))
                break

    return _dedup_patterns(results)


def find_mystic_rectangles(
    aspects: list[AspectData],
    orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """
    Mystic Rectangle: two trines + two sextiles + two oppositions.
    Adjacent sides alternate trine/sextile; diagonals are oppositions.

    Orbs: trine 7°, sextile 5°, opposition 8° — all * orb_factor.
    """
    trine_orb = _detector_orb("Mystic Rectangle", "Trine", orb_factor, orbs, pattern_orb)
    sext_orb  = _detector_orb("Mystic Rectangle", "Sextile", orb_factor, orbs, pattern_orb)
    opp_orb   = _detector_orb("Mystic Rectangle", "Opposition", orb_factor, orbs, pattern_orb)
    aspect_map = _build_aspect_map(aspects)
    bodies = _bodies_from(aspects)
    results: list[AspectPattern] = []

    for group in combinations(bodies, 4):
        matched = False
        for p, r in combinations(group, 2):
            o_pr = _get_aspect(aspect_map, p, r, 180.0, opp_orb)
            if o_pr is None:
                continue
            remaining = tuple(body for body in group if body not in {p, r})
            o_qs = _get_aspect(aspect_map, remaining[0], remaining[1], 180.0, opp_orb)
            if o_qs is None:
                continue
            for q, s in (remaining, tuple(reversed(remaining))):
                t_pq = _get_aspect(aspect_map, p, q, 120.0, trine_orb)
                t_rs = _get_aspect(aspect_map, r, s, 120.0, trine_orb)
                s_qr = _get_aspect(aspect_map, q, r, 60.0, sext_orb)
                s_sp = _get_aspect(aspect_map, s, p, 60.0, sext_orb)
                if t_pq and t_rs and s_qr and s_sp:
                    results.append(_make_pattern(
                        name="Mystic Rectangle",
                        bodies=tuple(sorted(group)),
                        aspects=(t_pq, t_rs, s_qr, s_sp, o_pr, o_qs),
                        detector="find_mystic_rectangles",
                        orb_factor=orb_factor,
                        orbs=orbs,
                        pattern_orb=pattern_orb,
                        role_overrides={body: "cycle_member" for body in group},
                        aspect_role_overrides={
                            _aspect_endpoint_signature(t_pq): PatternAspectRoleKind.CYCLE_LINK,
                            _aspect_endpoint_signature(t_rs): PatternAspectRoleKind.CYCLE_LINK,
                            _aspect_endpoint_signature(s_qr): PatternAspectRoleKind.CYCLE_LINK,
                            _aspect_endpoint_signature(s_sp): PatternAspectRoleKind.CYCLE_LINK,
                            _aspect_endpoint_signature(o_pr): PatternAspectRoleKind.AXIS_LINK,
                            _aspect_endpoint_signature(o_qs): PatternAspectRoleKind.AXIS_LINK,
                        },
                    ))
                    matched = True
                    break
            if matched:
                break

    return _dedup_patterns(results)


def find_kites(
    aspects: list[AspectData],
    orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """
    Kite: Grand Trine (A, B, C) with a fourth planet D opposing one vertex
    (apex) and sextile the other two.

    Orbs: trine 7°, sextile 5°, opposition 8° — all * orb_factor.
    """
    trine_orb = _detector_orb("Kite", "Trine", orb_factor, orbs, pattern_orb)
    sext_orb  = _detector_orb("Kite", "Sextile", orb_factor, orbs, pattern_orb)
    opp_orb   = _detector_orb("Kite", "Opposition", orb_factor, orbs, pattern_orb)
    aspect_map = _build_aspect_map(aspects)
    bodies = _bodies_from(aspects)
    results: list[AspectPattern] = []

    for a, b, c, d in combinations(bodies, 4):
        for tail, x, y, apex in [
            (d, a, b, c), (d, a, c, b), (d, b, c, a),
            (c, a, b, d), (c, a, d, b), (c, b, d, a),
            (b, a, c, d), (b, a, d, c), (b, c, d, a),
            (a, b, c, d), (a, b, d, c), (a, c, d, b),
        ]:
            t_xy    = _get_aspect(aspect_map, x,    y,    120.0, trine_orb)
            t_xa    = _get_aspect(aspect_map, x,    apex, 120.0, trine_orb)
            t_ya    = _get_aspect(aspect_map, y,    apex, 120.0, trine_orb)
            opp     = _get_aspect(aspect_map, tail, apex, 180.0, opp_orb)
            sext_tx = _get_aspect(aspect_map, tail, x,    60.0,  sext_orb)
            sext_ty = _get_aspect(aspect_map, tail, y,    60.0,  sext_orb)
            if t_xy and t_xa and t_ya and opp and sext_tx and sext_ty:
                results.append(_make_pattern(
                    name="Kite",
                    bodies=tuple(sorted([a, b, c, d])),
                    aspects=(t_xy, t_xa, t_ya, opp, sext_tx, sext_ty),
                    apex=apex,
                    detector="find_kites",
                    orb_factor=orb_factor,
                    orbs=orbs,
                    pattern_orb=pattern_orb,
                    role_overrides={tail: "tail", x: "support", y: "support"},
                ))
                break

    return _dedup_patterns(results)


def find_stelliums(
    positions: dict[str, float],
    min_bodies: int = 3,
    orb: float = 8.0,
    orb_factor: float = 1.0,
) -> list[AspectPattern]:
    """
    Stellium: 3+ bodies within ``orb * orb_factor`` degrees of the group
    circular centroid.  Only maximal groups are returned (no sub-group of
    a reported Stellium is reported separately).

    Parameters
    ----------
    positions  : dict of body name -> tropical longitude
    min_bodies : minimum number of bodies required (default 3)
    orb        : base spread in degrees (default 8.0)
    orb_factor : multiplier applied to orb (default 1.0)
    """
    positions = _validate_positions(positions)
    if min_bodies < 3:
        raise ValueError("Pattern stellium min_bodies must be at least 3")
    if orb < 0:
        raise ValueError("Pattern stellium orb must be non-negative")
    if orb_factor <= 0:
        raise ValueError("Pattern orb_factor must be positive")
    effective_orb = orb * orb_factor
    body_list = sorted(positions.keys())
    results: list[AspectPattern] = []

    for size in range(min_bodies, len(body_list) + 1):
        for group in combinations(body_list, size):
            lons = [positions[b] for b in group]
            sin_sum = sum(math.sin(math.radians(lon)) for lon in lons)
            cos_sum = sum(math.cos(math.radians(lon)) for lon in lons)
            centroid = math.degrees(math.atan2(sin_sum, cos_sum)) % 360.0
            if all(angular_distance(lon, centroid) <= effective_orb for lon in lons):
                max_body_distance = max(angular_distance(lon, centroid) for lon in lons)
                results.append(_make_pattern(
                    name="Stellium",
                    bodies=tuple(sorted(group)),
                    aspects=(),
                    detector="find_stelliums",
                    orb_factor=orb_factor,
                    source_kind="position",
                    role_overrides={body: "cluster_member" for body in group},
                    centroid_longitude=centroid,
                    max_body_distance=max_body_distance,
                    orb_limit=effective_orb,
                ))

    unique = _dedup_patterns(results)
    body_sets = [frozenset(p.bodies) for p in unique]
    return [
        p for i, p in enumerate(unique)
        if not any(body_sets[i] < other for other in body_sets)
    ]


def find_minor_grand_trines(
    aspects: list[AspectData],
    orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """
    Minor Grand Trine: A trine B, both sextile C.

    Orbs: trine 7° * orb_factor, sextile 3° * orb_factor.
    """
    trine_orb = _detector_orb("Minor Grand Trine", "Trine", orb_factor, orbs, pattern_orb)
    sext_orb  = _detector_orb("Minor Grand Trine", "Sextile", orb_factor, orbs, pattern_orb)
    aspect_map = _build_aspect_map(aspects)
    bodies = _bodies_from(aspects)
    results: list[AspectPattern] = []

    for a, b, c in combinations(bodies, 3):
        for apex, p1, p2 in [(c, a, b), (a, b, c), (b, a, c)]:
            trine = _get_aspect(aspect_map, p1, p2,   120.0, trine_orb)
            sext1 = _get_aspect(aspect_map, p1, apex,  60.0, sext_orb)
            sext2 = _get_aspect(aspect_map, p2, apex,  60.0, sext_orb)
            if trine and sext1 and sext2:
                results.append(_make_pattern(
                    name="Minor Grand Trine",
                    bodies=tuple(sorted([p1, p2, apex])),
                    aspects=(trine, sext1, sext2),
                    detector="find_minor_grand_trines",
                    orb_factor=orb_factor,
                    orbs=orbs,
                    pattern_orb=pattern_orb,
                    role_overrides={p1: "base", p2: "base", apex: "support"},
                ))
                break

    return _dedup_patterns(results)


def find_grand_sextiles(
    aspects: list[AspectData],
    orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """
    Grand Sextile (Star of David): six planets forming a closed ring of six
    Sextiles. Admitted Trines and Oppositions implied by the ideal geometry are
    preserved as contributing evidence but are not extra admission gates.

    Orb: 3° * orb_factor.
    """
    sext_orb = _detector_orb("Grand Sextile", "Sextile", orb_factor, orbs, pattern_orb)
    aspect_map = _build_aspect_map(aspects)
    bodies = _bodies_from(aspects)
    results: list[AspectPattern] = []

    for group in combinations(bodies, 6):
        anchor = group[0]
        matched_cycles: list[
            tuple[tuple[str, ...], tuple[AspectData, ...]]
        ] = []
        for tail in permutations(group[1:]):
            cycle = (anchor, *tail)
            if cycle[1] > cycle[-1]:
                continue
            ring: list[AspectData] = []
            for index, body in enumerate(cycle):
                neighbor = cycle[(index + 1) % len(cycle)]
                aspect = _get_aspect(
                    aspect_map,
                    body,
                    neighbor,
                    60.0,
                    sext_orb,
                )
                if aspect is None:
                    break
                ring.append(aspect)
            else:
                matched_cycles.append((cycle, tuple(ring)))

        if not matched_cycles:
            continue

        cycle, ring = min(matched_cycles, key=lambda item: item[0])
        contributing: list[AspectData] = list(ring)
        seen_endpoints = {
            _aspect_endpoint_signature(aspect)
            for aspect in contributing
        }
        for step, target_angle, allowed_orb, count in (
            (2, 120.0, _detector_orb("Grand Sextile", "Trine", orb_factor, orbs, pattern_orb), 6),
            (3, 180.0, _detector_orb("Grand Sextile", "Opposition", orb_factor, orbs, pattern_orb), 3),
        ):
            for index in range(count):
                body = cycle[index]
                neighbor = cycle[(index + step) % len(cycle)]
                aspect = _get_aspect(
                    aspect_map,
                    body,
                    neighbor,
                    target_angle,
                    allowed_orb,
                )
                if (
                    aspect is not None
                    and _aspect_endpoint_signature(aspect) not in seen_endpoints
                ):
                    contributing.append(aspect)
                    seen_endpoints.add(_aspect_endpoint_signature(aspect))

        results.append(_make_pattern(
            name="Grand Sextile",
            bodies=tuple(sorted(group)),
            aspects=tuple(sorted(contributing, key=_aspect_signature)),
            detector="find_grand_sextiles",
            orb_factor=orb_factor,
            orbs=orbs,
            pattern_orb=pattern_orb,
            role_overrides={body: "cycle_member" for body in group},
        ))

    return _dedup_patterns(results)


def find_thors_hammers(
    aspects: list[AspectData],
    orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """
    Thor's Hammer (God's Fist): two planets in square (90°), both
    sesquiquadrate (135°) an apex planet.

    Orbs: square 5° * orb_factor, sesquiquadrate 2° * orb_factor.
    """
    sq_orb   = _detector_orb("Thor's Hammer", "Square", orb_factor, orbs, pattern_orb)
    sesq_orb = _detector_orb("Thor's Hammer", "Sesquiquadrate", orb_factor, orbs, pattern_orb)
    aspect_map = _build_aspect_map(aspects)
    bodies = _bodies_from(aspects)
    results: list[AspectPattern] = []

    for a, b, c in combinations(bodies, 3):
        for apex, p1, p2 in [(c, a, b), (a, b, c), (b, a, c)]:
            sq = _get_aspect(aspect_map, p1, p2,    90.0, sq_orb)
            s1 = _get_aspect(aspect_map, p1, apex, 135.0, sesq_orb)
            s2 = _get_aspect(aspect_map, p2, apex, 135.0, sesq_orb)
            if sq and s1 and s2:
                results.append(_make_pattern(
                    name="Thor's Hammer",
                    bodies=(*sorted([p1, p2]), apex),
                    aspects=(sq, s1, s2),
                    apex=apex,
                    detector="find_thors_hammers",
                    orb_factor=orb_factor,
                    orbs=orbs,
                    pattern_orb=pattern_orb,
                    role_overrides={p1: "base", p2: "base"},
                ))
                break

    return _dedup_patterns(results)


def find_boomerang_yods(
    aspects: list[AspectData],
    orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """
    Boomerang Yod: standard Yod (A sextile B, both quincunx C apex) plus a
    fourth planet D opposing the apex C.

    Orbs: sextile 3°, quincunx 3°, opposition 5° — all * orb_factor.
    """
    sext_orb = _detector_orb("Boomerang Yod", "Sextile", orb_factor, orbs, pattern_orb)
    qncx_orb = _detector_orb("Boomerang Yod", "Quincunx", orb_factor, orbs, pattern_orb)
    opp_orb  = _detector_orb("Boomerang Yod", "Opposition", orb_factor, orbs, pattern_orb)
    aspect_map = _build_aspect_map(aspects)
    bodies = _bodies_from(aspects)
    results: list[AspectPattern] = []

    for a, b, c, d in combinations(bodies, 4):
        for apex, p1, p2, boom in [
            (c, a, b, d), (d, a, b, c),
            (b, a, c, d), (d, a, c, b),
            (a, b, c, d), (d, b, c, a),
        ]:
            sext = _get_aspect(aspect_map, p1,   p2,    60.0, sext_orb)
            q1   = _get_aspect(aspect_map, p1,   apex, 150.0, qncx_orb)
            q2   = _get_aspect(aspect_map, p2,   apex, 150.0, qncx_orb)
            opp  = _get_aspect(aspect_map, boom, apex, 180.0, opp_orb)
            if sext and q1 and q2 and opp:
                results.append(_make_pattern(
                    name="Boomerang Yod",
                    bodies=tuple(sorted([p1, p2, apex, boom])),
                    aspects=(sext, q1, q2, opp),
                    apex=apex,
                    detector="find_boomerang_yods",
                    orb_factor=orb_factor,
                    orbs=orbs,
                    pattern_orb=pattern_orb,
                    role_overrides={p1: "base", p2: "base", boom: "boomerang"},
                ))
                break

    return _dedup_patterns(results)


def find_wedges(
    aspects: list[AspectData],
    orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """
    Wedge (Arrowhead): planet A opposing planet B; a third planet C trine
    one and sextile the other.

    Orbs: opposition 8°, trine/sextile 5° — all * orb_factor.
    """
    opp_orb  = _detector_orb("Wedge", "Opposition", orb_factor, orbs, pattern_orb)
    tr_orb   = _detector_orb("Wedge", "Trine", orb_factor, orbs, pattern_orb)
    sx_orb   = _detector_orb("Wedge", "Sextile", orb_factor, orbs, pattern_orb)
    aspect_map = _build_aspect_map(aspects)
    bodies = _bodies_from(aspects)
    results: list[AspectPattern] = []

    for a, b, c in combinations(bodies, 3):
        for p1, p2, apex in [(a, b, c), (a, c, b), (b, c, a)]:
            opp = _get_aspect(aspect_map, p1,   p2,   180.0, opp_orb)
            tr  = _get_aspect(aspect_map, apex, p1,   120.0, tr_orb)
            sx  = _get_aspect(aspect_map, apex, p2,    60.0, sx_orb)
            if opp and tr and sx:
                results.append(_make_pattern(
                    name="Wedge",
                    bodies=(*sorted([p1, p2]), apex),
                    aspects=(opp, tr, sx),
                    apex=apex,
                    detector="find_wedges",
                    orb_factor=orb_factor,
                    orbs=orbs,
                    pattern_orb=pattern_orb,
                    role_overrides={p1: "axis", p2: "axis"},
                ))
                break

    return _dedup_patterns(results)


# ---------------------------------------------------------------------------
# Pattern detectors — extended classical / Huber-recognized
# ---------------------------------------------------------------------------

def find_cradles(
    aspects: list[AspectData],
    orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """
    Cradle: two Minor Grand Trines sharing a common opposition as their base.
    Structure: A opp D, A trine B, B sext C, C trine D, A sext C, B sext D.
    Equivalently: four planets in sequence A-B-C-D where A opp D, the two
    outer planets each trine their adjacent inner planet, and the two inner
    planets sextile the opposite outer planet.

    Orbs: opposition 8°, trine 7°, sextile 5° — all * orb_factor.
    """
    opp_orb   = _detector_orb("Cradle", "Opposition", orb_factor, orbs, pattern_orb)
    trine_orb = _detector_orb("Cradle", "Trine", orb_factor, orbs, pattern_orb)
    sext_orb  = _detector_orb("Cradle", "Sextile", orb_factor, orbs, pattern_orb)
    aspect_map = _build_aspect_map(aspects)
    bodies = _bodies_from(aspects)
    results: list[AspectPattern] = []

    for group in combinations(bodies, 4):
        matched = False
        for p, s in combinations(group, 2):
            opp = _get_aspect(aspect_map, p, s, 180.0, opp_orb)
            if opp is None:
                continue
            remaining = tuple(body for body in group if body not in {p, s})
            for q, r in (remaining, tuple(reversed(remaining))):
                tr_pq = _get_aspect(aspect_map, p, q, 120.0, trine_orb)
                tr_rs = _get_aspect(aspect_map, r, s, 120.0, trine_orb)
                sx_qr = _get_aspect(aspect_map, q, r, 60.0, sext_orb)
                sx_pr = _get_aspect(aspect_map, p, r, 60.0, sext_orb)
                sx_qs = _get_aspect(aspect_map, q, s, 60.0, sext_orb)
                if tr_pq and tr_rs and sx_qr and sx_pr and sx_qs:
                    results.append(_make_pattern(
                        name="Cradle",
                        bodies=tuple(sorted(group)),
                        aspects=(opp, tr_pq, tr_rs, sx_qr, sx_pr, sx_qs),
                        detector="find_cradles",
                        orb_factor=orb_factor,
                        orbs=orbs,
                        pattern_orb=pattern_orb,
                        role_overrides={p: "axis", s: "axis", q: "support", r: "support"},
                    ))
                    matched = True
                    break
            if matched:
                break

    return _dedup_patterns(results)


def find_sextile_chains(
    aspects: list[AspectData],
    orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """
    Sextile Chain (legacy Trapeze): four planets form a three-sextile chain whose end
    planets are in opposition.
    Structure: A sext B, B sext C, C sext D, and A opp D.

    Orbs: opposition 8°, sextile 5° — all * orb_factor.
    """
    opp_orb  = _detector_orb("Sextile Chain", "Opposition", orb_factor, orbs, pattern_orb)
    sext_orb = _detector_orb("Sextile Chain", "Sextile", orb_factor, orbs, pattern_orb)
    aspect_map = _build_aspect_map(aspects)
    bodies = _bodies_from(aspects)
    results: list[AspectPattern] = []

    for group in combinations(bodies, 4):
        matched = False
        for p, s in combinations(group, 2):
            opp = _get_aspect(aspect_map, p, s, 180.0, opp_orb)
            if opp is None:
                continue
            remaining = tuple(body for body in group if body not in {p, s})
            for q, r in (remaining, tuple(reversed(remaining))):
                sx_pq = _get_aspect(aspect_map, p, q, 60.0, sext_orb)
                sx_qr = _get_aspect(aspect_map, q, r, 60.0, sext_orb)
                sx_rs = _get_aspect(aspect_map, r, s, 60.0, sext_orb)
                if sx_pq and sx_qr and sx_rs:
                    results.append(_make_pattern(
                        name="Sextile Chain",
                        bodies=tuple(sorted(group)),
                        aspects=(sx_pq, sx_qr, sx_rs, opp),
                        detector="find_sextile_chains",
                        orb_factor=orb_factor,
                        orbs=orbs,
                        pattern_orb=pattern_orb,
                        role_overrides={p: "axis", s: "axis", q: "support", r: "support"},
                    ))
                    matched = True
                    break
            if matched:
                break

    return _dedup_patterns(results)


def find_trapezes(
    aspects: list[AspectData], orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """Huber Trapeze: 60, 90, 90, 120, 150, 150 degrees; catalog orbs.

    The historical three-sextile-chain implementation remains available as
    find_sextile_chains, selected by Sextile Chain or Legacy Trapeze.
    """
    return _find_named_template(aspects, "Trapeze", orb_factor, "find_trapezes", orbs=orbs, pattern_orb=pattern_orb)


def find_eyes(
    aspects: list[AspectData], orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """Huber Eye / Ear / Information Triangle: 30, 30, 60 degrees; catalog orbs."""
    return _find_named_template(aspects, 'Eye', orb_factor, 'find_eyes', orbs=orbs, pattern_orb=pattern_orb)


def find_irritation_triangles(
    aspects: list[AspectData], orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """Huber Irritation Triangle: 30, 150, 180 degrees; catalog orbs."""
    return _find_named_template(aspects, 'Irritation Triangle', orb_factor, 'find_irritation_triangles', orbs=orbs, pattern_orb=pattern_orb)


def find_hard_wedges(
    aspects: list[AspectData],
    orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """
    Hard Wedge: planet A opposing planet B; a third planet C is semisquare
    (45°) one and sesquiquadrate (135°) the other.  The tense analog of the
    Wedge using 8th-harmonic aspects.

    Orbs: opposition 8°, semisquare 2°, sesquiquadrate 2° — all * orb_factor.
    """
    opp_orb  = _detector_orb("Hard Wedge", "Opposition", orb_factor, orbs, pattern_orb)
    semi_orb = _detector_orb("Hard Wedge", "Semisquare", orb_factor, orbs, pattern_orb)
    sesq_orb = _detector_orb("Hard Wedge", "Sesquiquadrate", orb_factor, orbs, pattern_orb)
    aspect_map = _build_aspect_map(aspects)
    bodies = _bodies_from(aspects)
    results: list[AspectPattern] = []

    for a, b, c in combinations(bodies, 3):
        for p1, p2, apex in [(a, b, c), (a, c, b), (b, c, a)]:
            opp  = _get_aspect(aspect_map, p1,   p2,    180.0, opp_orb)
            semi = _get_aspect(aspect_map, apex, p1,     45.0, semi_orb)
            sesq = _get_aspect(aspect_map, apex, p2,    135.0, sesq_orb)
            if opp and semi and sesq:
                results.append(_make_pattern(
                    name="Hard Wedge",
                    bodies=(*sorted([p1, p2]), apex),
                    aspects=(opp, semi, sesq),
                    apex=apex,
                    detector="find_hard_wedges",
                    orb_factor=orb_factor,
                    orbs=orbs,
                    pattern_orb=pattern_orb,
                    role_overrides={p1: "axis", p2: "axis"},
                ))
                break

    return _dedup_patterns(results)


def find_dominant_triangles(
    aspects: list[AspectData], orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """Huber Dominant Triangle: 90, 120, 150 degrees; catalog orbs."""
    return _find_named_template(aspects, 'Dominant Triangle', orb_factor, 'find_dominant_triangles', orbs=orbs, pattern_orb=pattern_orb)


# ---------------------------------------------------------------------------
# Pattern detectors — harmonic (5th and 7th harmonic)
# ---------------------------------------------------------------------------

def find_grand_quintiles(
    aspects: list[AspectData], orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """Regular pentagon: five quintiles and five biquintiles, each within 2 * orb_factor degrees."""
    return _find_named_template(aspects, 'Grand Quintile', orb_factor, 'find_grand_quintiles', orbs=orbs, pattern_orb=pattern_orb)


def find_quintile_triangles(
    aspects: list[AspectData],
    orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """
    Quintile Triangle: A quintile (72°) B, both biquintile (144°) C (apex).
    The 5th-harmonic analog of the Yod.

    Orbs: quintile 2°, biquintile 2° — all * orb_factor.
    """
    q_orb  = _detector_orb("Quintile Triangle", "Quintile", orb_factor, orbs, pattern_orb)
    bq_orb = _detector_orb("Quintile Triangle", "Biquintile", orb_factor, orbs, pattern_orb)
    aspect_map = _build_aspect_map(aspects)
    bodies = _bodies_from(aspects)
    results: list[AspectPattern] = []

    for a, b, c in combinations(bodies, 3):
        for apex, p1, p2 in [(c, a, b), (a, b, c), (b, a, c)]:
            q   = _get_aspect(aspect_map, p1, p2,    72.0, q_orb)
            bq1 = _get_aspect(aspect_map, p1, apex, 144.0, bq_orb)
            bq2 = _get_aspect(aspect_map, p2, apex, 144.0, bq_orb)
            if q and bq1 and bq2:
                results.append(_make_pattern(
                    name="Quintile Triangle",
                    bodies=(*sorted([p1, p2]), apex),
                    aspects=(q, bq1, bq2),
                    apex=apex,
                    detector="find_quintile_triangles",
                    orb_factor=orb_factor,
                    orbs=orbs,
                    pattern_orb=pattern_orb,
                    role_overrides={p1: "base", p2: "base"},
                ))
                break

    return _dedup_patterns(results)


def find_septile_triangles(
    aspects: list[AspectData],
    orb_factor: float = 1.0,
    orbs: PatternOrbs = None,
    pattern_orb: float | None = None,
) -> list[AspectPattern]:
    """
    Septile Triangle: three planets connected by one each of septile (51.43°),
    biseptile (102.86°), and triseptile (154.29°).  A closed 7th-harmonic
    triangle.

    Orb: 1.5° * orb_factor for all three aspects.
    """
    sept_orb = _detector_orb("Septile Triangle", "Septile", orb_factor, orbs, pattern_orb)
    bisept_orb = _detector_orb("Septile Triangle", "Biseptile", orb_factor, orbs, pattern_orb)
    trisept_orb = _detector_orb("Septile Triangle", "Triseptile", orb_factor, orbs, pattern_orb)
    aspect_map = _build_aspect_map(aspects)
    bodies = _bodies_from(aspects)
    results: list[AspectPattern] = []

    sept  = 360.0 / 7          # 51.428...
    bisept  = 2 * 360.0 / 7    # 102.857...
    trisept = 3 * 360.0 / 7    # 154.285...

    for group in combinations(bodies, 3):
        for p1, p2, p3 in permutations(group):
            s1 = _get_aspect(aspect_map, p1, p2, sept,   sept_orb)
            s2 = _get_aspect(aspect_map, p2, p3, bisept, bisept_orb)
            s3 = _get_aspect(aspect_map, p1, p3, trisept, trisept_orb)
            if s1 and s2 and s3:
                results.append(_make_pattern(
                    name="Septile Triangle",
                    bodies=tuple(sorted(group)),
                    aspects=(s1, s2, s3),
                    detector="find_septile_triangles",
                    orb_factor=orb_factor,
                    orbs=orbs,
                    pattern_orb=pattern_orb,
                    role_overrides={body: "cycle_member" for body in group},
                ))
                break

    return _dedup_patterns(results)


# ---------------------------------------------------------------------------
# Pattern registry and master function
# ---------------------------------------------------------------------------

_PATTERN_REGISTRY: dict[str, str] = {
    "T-Square":             "find_t_squares",
    "Grand Trine":          "find_grand_trines",
    "Grand Cross":          "find_grand_crosses",
    "Yod":                  "find_yods",
    "Mystic Rectangle":     "find_mystic_rectangles",
    "Kite":                 "find_kites",
    "Stellium":             "find_stelliums",
    "Minor Grand Trine":    "find_minor_grand_trines",
    "Grand Sextile":        "find_grand_sextiles",
    "Thor's Hammer":        "find_thors_hammers",
    "Boomerang Yod":        "find_boomerang_yods",
    "Wedge":                "find_wedges",
    "Cradle":               "find_cradles",
    "Trapeze":              "find_trapezes",
    "Eye":                  "find_eyes",
    "Irritation Triangle":  "find_irritation_triangles",
    "Hard Wedge":           "find_hard_wedges",
    "Dominant Triangle":    "find_dominant_triangles",
    "Grand Quintile":       "find_grand_quintiles",
    "Quintile Triangle":    "find_quintile_triangles",
    "Septile Triangle":     "find_septile_triangles",
    "Sextile Chain":        "find_sextile_chains",
    "Small Learning Triangle": "find_small_learning_triangles",
    "Medium Learning Triangle": "find_medium_learning_triangles",
    "Large Learning Triangle": "find_large_learning_triangles",
    "Search Triangle":      "find_search_triangles",
    "Irritation Rectangle": "find_irritation_rectangles",
}
_PATTERN_REGISTRY.update({name: "find_mathematical_patterns"
                          for name in MATHEMATICAL_PATTERN_TEMPLATES})

PATTERN_ALIASES: Mapping[str, str] = MappingProxyType({
    **_MATHEMATICAL_PATTERN_ALIASES,
    "Ear": "Eye", "Information Triangle": "Eye", "Cosmic Eye": "Eye",
    "Ambivalence Triangle": "Wedge", "Single Ambivalence Figure": "Wedge",
    "Arrowhead": "Wedge", "Projection Triangle": "Yod", "Finger of God": "Yod",
    "Star of David": "Grand Sextile", "God's Fist": "Thor's Hammer",
    "Thors Hammer": "Thor's Hammer",
    "Small Talent Triangle": "Minor Grand Trine", "Large Talent Triangle": "Grand Trine",
    "Efficiency Triangle": "T-Square", "Achievement Triangle": "T-Square",
    "Efficiency Square": "Grand Cross", "Achievement Square": "Grand Cross",
    "Righteousness Rectangle": "Mystic Rectangle", "Righteous Rectangle": "Mystic Rectangle",
    "Huber Trapeze": "Trapeze", "Legacy Trapeze": "Sextile Chain",
    "Trapeze (legacy)": "Sextile Chain",
    "Pandora’s Box": "Pandora's Box",
    "Jumper": "Runner", "Dancing Figure": "Runner",
})


def _pattern_name_key(name: str) -> str:
    """Normalize explicitly registered spellings without inventing synonyms."""
    if not isinstance(name, str) or not name or name != name.strip():
        raise ValueError("Pattern names must be non-empty trimmed strings")
    key = name.casefold().translate(str.maketrans("", "", " -_"))
    if not key:
        raise ValueError("Pattern names must contain a visible name")
    return key


_PATTERN_NAMES = {
    _pattern_name_key(name): name for name in (*_PATTERN_REGISTRY, *HUBER_FIGURE_NAMES)
}
_PATTERN_NAMES.update({_pattern_name_key(alias): name for alias, name in PATTERN_ALIASES.items()})
_HUBER_PATTERN_NAMES = {_pattern_name_key(name): name for name in HUBER_FIGURE_NAMES}
_HUBER_GEOMETRY_NAMES = {
    "T-Square": "Achievement Triangle", "Wedge": "Ambivalence Triangle",
    "Grand Trine": "Large Talent Triangle", "Minor Grand Trine": "Small Talent Triangle",
    "Search Triangle": "Search Figure", "Yod": "Projection Figure",
    "Grand Cross": "Achievement Square", "Mystic Rectangle": "Righteousness Rectangle",
    "Interval Prism A": "Decorative Figure", "Interval Prism B": "Streamer",
}


def resolve_pattern(name: str) -> str:
    """Resolve a registered pattern name or explicit alias to one canonical name."""
    try:
        return _PATTERN_NAMES[_pattern_name_key(name)]
    except KeyError:
        raise ValueError(f"Unsupported pattern name: {name!r}") from None


def _resolve_huber_pattern(name: str) -> str:
    canonical = _HUBER_PATTERN_NAMES.get(_pattern_name_key(name))
    if canonical is None:
        general_name = resolve_pattern(name)
        canonical = _HUBER_GEOMETRY_NAMES.get(general_name, general_name)
    if canonical not in HUBER_FIGURE_NAMES:
        raise ValueError(f"Unsupported Huber pattern name: {name!r}")
    return canonical


def find_huber_patterns(
    positions: dict[str, float],
    *,
    include: list[str] | None = None,
) -> list[AspectPattern]:
    """Find the 46 named figures in the Hubers' illustrated catalogue.

    Inputs are zodiacal longitudes in one common frame. Endpoints use the
    authors' fixed orb table. A line admitted by both planets is full, and a
    one-way line identifies its admitting planet. The result's `huber` field
    carries the diagram, endpoint limits and completeness evidence.
    """
    positions = _validate_positions(positions)
    names = HUBER_FIGURE_NAMES if include is None else tuple(_resolve_huber_pattern(name) for name in include)
    if len(set(names)) != len(names):
        raise ValueError("Select distinct Huber aspect figure names or aliases")
    definitions = {definition.angle: definition for definition in Aspect.ALL}
    found = []
    for name, truth in _find_figures(positions, names):
        aspects = []
        for edge in truth.links:
            if edge.state == "absent":
                continue
            definition = definitions[edge.angle_deg]
            ceiling = max(limit for limit in (edge.body1_limit_deg, edge.body2_limit_deg) if limit is not None)
            aspects.append(AspectData(
                edge.body1, edge.body2, definition.name, definition.symbol, float(edge.angle_deg),
                edge.separation_deg, edge.orb_deg, ceiling,
            ))
        found.append(_make_pattern(
            name=name,
            bodies=tuple(sorted(body for vertex in truth.vertex_members for body in vertex)),
            aspects=tuple(aspects),
            detector="find_huber_patterns",
            orb_factor=1.0,
            huber=truth,
        ))
    return sorted(found, key=lambda pattern: (pattern.name, pattern.bodies))


def _selected_geometric_templates(policy):
    """Combine explicit layouts with deduplicated harmonic preset geometry."""
    templates = list(policy.templates)
    known = {template.geometry_key for template in templates}
    for key in policy.harmonic_presets:
        for template in harmonic_pattern_templates(
            HARMONIC_PATTERN_PRESETS[key], ("triangle", "opposition_rectangle", "polygon"),
        ):
            if template.geometry_key not in known:
                known.add(template.geometry_key)
                templates.append(template)
    _check_templates(tuple(templates), _template_catalog(policy.optional_sets))
    return tuple(templates)


def _is_structurally_contained(
    pattern: AspectPattern,
    container: AspectPattern,
) -> bool:
    """Return whether one aspect pattern is a strict subgraph of another."""

    pattern_bodies = frozenset(pattern.bodies)
    container_bodies = frozenset(container.bodies)
    if (
        pattern.source_kind is not PatternSourceKind.ASPECT
        or container.source_kind is not PatternSourceKind.ASPECT
        or not pattern_bodies <= container_bodies
        or not pattern.all_contributions
    ):
        return False

    pattern_aspects = frozenset(
        _aspect_signature(contribution.aspect)
        for contribution in pattern.all_contributions
    )
    container_aspects = frozenset(
        _aspect_signature(contribution.aspect)
        for contribution in container.all_contributions
    )
    return (
        pattern_aspects <= container_aspects
        and (pattern_bodies < container_bodies or pattern_aspects < container_aspects)
    )


def _retain_dominant_patterns(patterns: list[AspectPattern]) -> list[AspectPattern]:
    """Retain the maximal elements of the admitted structural-containment order."""

    return [
        pattern
        for pattern in patterns
        if not any(
            _is_structurally_contained(pattern, container)
            for container in patterns
            if container is not pattern
        )
    ]


def find_all_patterns(
    positions: dict[str, float],
    aspects: list[AspectData] | None = None,
    orb_factor: float = 1.0,
    include: list[str] | None = None,
    policy: PatternComputationPolicy | None = None,
    dominant_only: bool = False,
    *,
    optional_sets: tuple[str, ...] = (),
    templates: tuple[GeometricPatternTemplate, ...] = (),
    harmonic_presets: tuple[str, ...] = (),
    orbs: PatternOrbs = None,
    pattern_orbs: Mapping[str, float] | None = None,
    huber_catalogue: bool = False,
) -> list[AspectPattern]:
    """
    Detect all aspect patterns in a chart.

    Parameters
    ----------
    positions   : dict of body name -> longitude
    aspects     : pre-computed aspects; if None, scan the 46 standard longitude
                  aspects plus explicitly selected optional sets
    orb_factor  : multiplier applied to all default orbs; ignored when orbs is
                  provided, as it is for regular aspects
    orbs        : exact limits by aspect name or catalog angle, in every pattern.
                  Aspects not named keep their plain defaults.
    pattern_orbs : exact limit by pattern name, for every aspect in that pattern.
                  Accepts registered, generated and custom template names, and
                  sets a Stellium's spread. The most specific setting wins:
                  pattern_orbs, then orbs, then orb_factor. The aspect search is
                  widened to match, but supplied ``aspects`` are used as given.
    include     : list of pattern names to detect (standard catalogue if None).
                  Accepts registered names and PATTERN_ALIASES. This selector
                  filters named detectors, independently of requested geometry.
                  Huber-only names are also available by explicit selection.
    huber_catalogue : select the Huber catalogue, including overlapping names,
                  with the authors' fixed endpoint orbs. General aspect scans,
                  harmonic presets and custom templates are separate policies.
    policy      : optional explicit backend policy. When supplied it takes
                  precedence over `orb_factor` and `include`.
    dominant_only : when true, retain only aspect patterns that are not strict
                    structural subgraphs of another admitted pattern. Position-
                    based Stelliums remain governed by their own maximal-group
                    doctrine. An explicit `policy` takes precedence.
    optional_sets : explicit H13/H32/H36/H40 selections, empty by default.
    templates   : caller-supplied exact layouts, empty by default.
    harmonic_presets : H-prefixed keys from HARMONIC_PATTERN_PRESETS; requests
                       triangles, available opposition rectangles, and polygons.
                       Reducible preset geometry is deduplicated across keys.

    Returns
    -------
    list[AspectPattern] sorted by pattern name then body names.
    """
    positions = _validate_positions(positions)
    if policy is None:
        policy = _validate_policy(PatternComputationPolicy(
            orb_factor=orb_factor,
            selection=PatternSelectionPolicy(
                include=tuple(include) if include is not None else None,
            ),
            dominant_only=dominant_only,
            optional_sets=optional_sets, templates=templates, harmonic_presets=harmonic_presets,
            orbs=orbs or (), pattern_orbs=pattern_orbs or (), huber_catalogue=huber_catalogue,
        ))
    else:
        policy = _validate_policy(policy)

    orb_factor = policy.orb_factor
    orbs = policy.orbs
    pattern_orbs = dict(policy.pattern_orbs)
    include = list(policy.selection.include) if policy.selection.include is not None else None
    dominant_only = policy.dominant_only

    if policy.huber_catalogue:
        found = find_huber_patterns(positions, include=include)
        if dominant_only:
            found = _retain_dominant_patterns(found)
        return sorted(_dedup_patterns(found), key=lambda p: (p.name, p.bodies))

    geometric_templates = _selected_geometric_templates(policy)
    if aspects is None:
        aspects = find_aspects(positions, tier=2, orb_factor=orb_factor,
                               optional_sets=policy.optional_sets,
                               orbs=_aspect_scan_orbs(orb_factor, orbs, pattern_orbs))
    else:
        aspects = _validate_aspects(aspects)

    wanted: set[str] = set(include) if include is not None else {
        name for name in _PATTERN_REGISTRY
        if name not in MATHEMATICAL_PATTERN_TEMPLATES
        or set(MATHEMATICAL_PATTERN_TEMPLATES[name].required_optional_sets) <= set(policy.optional_sets)
    }

    all_found: list[AspectPattern] = []
    huber_names = wanted.intersection(HUBER_FIGURE_NAMES).difference(_PATTERN_REGISTRY)
    if huber_names:
        all_found.extend(find_huber_patterns(positions, include=sorted(huber_names)))
    for name in sorted(wanted - huber_names):
        detector = _PATTERN_REGISTRY[name]
        if name == "Stellium":
            all_found.extend(find_stelliums(
                positions, min_bodies=policy.stellium.min_bodies,
                orb=pattern_orbs.get(name, policy.stellium.orb),
                orb_factor=1.0 if name in pattern_orbs else orb_factor,
            ))
        elif name in _NAMED_TEMPLATES:
            all_found.extend(_find_named_template(
                aspects, name, orb_factor, detector, positions, policy.optional_sets, orbs,
                pattern_orbs.get(name),
            ))
        else:
            all_found.extend(globals()[detector](
                aspects, orb_factor=orb_factor, orbs=orbs, pattern_orb=pattern_orbs.get(name),
            ))
    if geometric_templates:
        all_found.extend(find_geometric_patterns(
            positions, geometric_templates, aspects=aspects,
            optional_sets=policy.optional_sets, orb_factor=orb_factor, orbs=orbs, pattern_orbs=pattern_orbs,
        ))

    all_found = _dedup_patterns(all_found)
    if dominant_only:
        all_found = _retain_dominant_patterns(all_found)

    all_found.sort(key=lambda p: (p.name, p.bodies))
    return all_found


def pattern_contributions(patterns: list[AspectPattern]) -> list[PatternAspectContribution]:
    """Flatten formal contributing aspect relations from a pattern list."""

    contributions = [
        contribution
        for pattern in patterns
        for contribution in pattern.contributions
    ]
    contributions.sort(key=lambda contribution: (
        contribution.pattern_name,
        contribution.role.value,
        contribution.body1,
        contribution.body2,
        contribution.aspect_name,
    ))
    return contributions


def all_pattern_contributions(patterns: list[AspectPattern]) -> list[PatternAspectContribution]:
    """Flatten the full preserved contributing aspect relations from a pattern list."""

    contributions = [
        contribution
        for pattern in patterns
        for contribution in pattern.all_contributions
    ]
    contributions.sort(key=lambda contribution: (
        contribution.pattern_name,
        contribution.role.value,
        contribution.body1,
        contribution.body2,
        contribution.aspect_name,
    ))
    return contributions


def pattern_condition_profiles(patterns: list[AspectPattern]) -> list[PatternConditionProfile]:
    """Flatten integrated per-pattern condition profiles from a pattern list."""

    profiles = [
        pattern.condition_profile
        for pattern in patterns
        if pattern.condition_profile is not None
    ]
    profiles.sort(key=lambda profile: (profile.pattern_name, profile.detector, profile.body_count))
    return profiles


def pattern_chart_condition_profile(patterns: list[AspectPattern]) -> PatternChartConditionProfile:
    """Aggregate a chart-wide structural condition profile from detected patterns."""

    profiles = tuple(pattern_condition_profiles(patterns))
    reinforced = tuple(
        profile for profile in profiles
        if profile.state is PatternConditionState.REINFORCED
    )
    mixed = tuple(
        profile for profile in profiles
        if profile.state is PatternConditionState.MIXED
    )
    weakened = tuple(
        profile for profile in profiles
        if profile.state is PatternConditionState.WEAKENED
    )
    structured_total = sum(profile.structured_contribution_count for profile in profiles)
    generic_total = sum(profile.generic_contribution_count for profile in profiles)

    strongest_patterns: tuple[str, ...] = ()
    weakest_patterns: tuple[str, ...] = ()
    if profiles:
        strongest_rank = max(_pattern_profile_rank(profile) for profile in profiles)
        weakest_rank = min(_pattern_profile_rank(profile) for profile in profiles)
        strongest_patterns = tuple(sorted(
            profile.pattern_name
            for profile in profiles
            if _pattern_profile_rank(profile) == strongest_rank
        ))
        weakest_patterns = tuple(sorted(
            profile.pattern_name
            for profile in profiles
            if _pattern_profile_rank(profile) == weakest_rank
        ))

    return PatternChartConditionProfile(
        profiles=profiles,
        reinforced_count=len(reinforced),
        mixed_count=len(mixed),
        weakened_count=len(weakened),
        structured_contribution_total=structured_total,
        generic_contribution_total=generic_total,
        strongest_patterns=strongest_patterns,
        weakest_patterns=weakest_patterns,
    )


def pattern_condition_network_profile(patterns: list[AspectPattern]) -> PatternConditionNetworkProfile:
    """Project detected patterns into a deterministic body-pattern condition network."""

    ordered_patterns = sorted(patterns, key=lambda pattern: (pattern.name, pattern.bodies, pattern.apex or ""))
    edges: list[PatternConditionNetworkEdge] = []
    all_bodies: set[str] = set()

    for index, pattern in enumerate(ordered_patterns):
        pattern_node_id = f"{_pattern_node_id(pattern.name)}:{index}"
        role_map: dict[str, PatternBodyRoleKind] = {}
        if pattern.classification is not None:
            role_map = {role.body: role.role for role in pattern.classification.body_roles}
        for body in pattern.bodies:
            all_bodies.add(body)
            edges.append(
                PatternConditionNetworkEdge(
                    source_id=pattern_node_id,
                    target_id=_body_node_id(body),
                    pattern_name=pattern.name,
                    role=role_map.get(body, PatternBodyRoleKind.MEMBER),
                )
            )

    incoming_counts: dict[str, int] = {}
    outgoing_counts: dict[str, int] = {}
    for edge in edges:
        outgoing_counts[edge.source_id] = outgoing_counts.get(edge.source_id, 0) + 1
        incoming_counts[edge.target_id] = incoming_counts.get(edge.target_id, 0) + 1

    pattern_nodes = [
        PatternConditionNetworkNode(
            node_id=f"{_pattern_node_id(pattern.name)}:{index}",
            kind="pattern",
            label=pattern.name,
            incoming_count=incoming_counts.get(f"{_pattern_node_id(pattern.name)}:{index}", 0),
            outgoing_count=outgoing_counts.get(f"{_pattern_node_id(pattern.name)}:{index}", 0),
            total_degree=incoming_counts.get(f"{_pattern_node_id(pattern.name)}:{index}", 0) + outgoing_counts.get(f"{_pattern_node_id(pattern.name)}:{index}", 0),
        )
        for index, pattern in enumerate(ordered_patterns)
    ]
    body_nodes = [
        PatternConditionNetworkNode(
            node_id=_body_node_id(body),
            kind="body",
            label=body,
            incoming_count=incoming_counts.get(_body_node_id(body), 0),
            outgoing_count=outgoing_counts.get(_body_node_id(body), 0),
            total_degree=incoming_counts.get(_body_node_id(body), 0) + outgoing_counts.get(_body_node_id(body), 0),
        )
        for body in sorted(all_bodies)
    ]
    nodes = tuple(sorted(pattern_nodes + body_nodes, key=lambda node: (node.kind, node.label, node.node_id)))
    edges_tuple = tuple(sorted(
        edges,
        key=lambda edge: (edge.pattern_name, edge.source_id, edge.target_id, edge.role.value),
    ))
    isolated_bodies = tuple(sorted(
        node.label
        for node in body_nodes
        if node.total_degree == 0
    ))
    most_connected_nodes: tuple[str, ...] = ()
    if body_nodes:
        max_degree = max(node.total_degree for node in body_nodes)
        most_connected_nodes = tuple(sorted(
            node.label
            for node in body_nodes
            if node.total_degree == max_degree and max_degree > 0
        ))

    return PatternConditionNetworkProfile(
        nodes=nodes,
        edges=edges_tuple,
        isolated_bodies=isolated_bodies,
        most_connected_nodes=most_connected_nodes,
    )


@lru_cache(maxsize=1)
def _generated_pattern_names() -> dict[str, str]:
    """Map every generated layout's name and retained numbered forms to its name."""
    names: dict[str, str] = {}
    for harmonic in HARMONIC_PATTERN_PRESETS.values():
        for template in harmonic_pattern_templates(harmonic, ("triangle", "opposition_rectangle", "polygon")):
            names[template.name] = template.name
            names.update({alias: template.name for alias in template.aliases})
    return names


@lru_cache(maxsize=1)
def _default_orb_table() -> dict[str, dict[str, float]]:
    """Build the default limits once from the detector table and the aspect catalog."""
    by_turn = {_aspect_turn(definition.name): definition for definition in ASPECT_DEFINITIONS}
    table = {name: dict(limits) for name, limits in _DETECTOR_ORBS.items()}
    table["Stellium"] = {"spread": StelliumPolicy().orb}
    layouts = [*_NAMED_TEMPLATES.values()]
    for harmonic in HARMONIC_PATTERN_PRESETS.values():
        layouts.extend(harmonic_pattern_templates(harmonic, ("triangle", "opposition_rectangle", "polygon")))
    for layout in layouts:
        if layout.name not in table:
            table[layout.name] = {
                by_turn[turn].name: by_turn[turn].default_orb for _, _, turn in layout.edges
            }
    return table


def pattern_default_orbs() -> dict[str, dict[str, float]]:
    """Return the default detection limit of every aspect in every pattern.

    Covers patterns with scalar orbs and generated harmonic layouts, by the name
    each reports under. A Stellium has one ``spread`` value instead of aspect
    limits. Huber figures report individual endpoint limits in their link ledger.
    These are the limits before ``orb_factor``, ``orbs`` or ``pattern_orbs``.
    """
    return {name: dict(limits) for name, limits in _default_orb_table().items()}


def _pattern_orb_name(name: object, custom_names: set[str]) -> str:
    """Resolve a pattern_orbs key to the one name its layout reports under."""
    if isinstance(name, str):
        if name in custom_names:
            return name
        generated = _generated_pattern_names().get(name)
        if generated is not None:
            return generated
        return resolve_pattern(name)
    raise ValueError("pattern_orbs must be keyed by pattern name")


def _validate_policy(policy: PatternComputationPolicy | None) -> PatternComputationPolicy:
    """Return a valid pattern policy or raise clearly on unsupported values."""

    if policy is None:
        policy = PatternComputationPolicy()
    if not isinstance(policy, PatternComputationPolicy):
        raise ValueError("Unsupported pattern computation policy")
    if not isinstance(policy.selection, PatternSelectionPolicy):
        raise ValueError("Unsupported pattern selection policy")
    if not isinstance(policy.stellium, StelliumPolicy):
        raise ValueError("Unsupported stellium policy")
    if not isinstance(policy.dominant_only, bool):
        raise ValueError("Pattern dominant_only must be a boolean")
    if not isinstance(policy.huber_catalogue, bool):
        raise ValueError("Pattern huber_catalogue must be a boolean")
    if (
        isinstance(policy.orb_factor, bool)
        or not isinstance(policy.orb_factor, (int, float))
        or not math.isfinite(policy.orb_factor)
        or policy.orb_factor <= 0
    ):
        raise ValueError("Pattern orb_factor must be positive and finite")
    if policy.stellium.min_bodies < 3:
        raise ValueError("Pattern stellium min_bodies must be at least 3")
    if policy.stellium.orb < 0:
        raise ValueError("Pattern stellium orb must be non-negative")
    if policy.selection.include is not None and not isinstance(policy.selection.include, tuple):
        raise ValueError("Pattern selection include must be a tuple or None")
    if policy.selection.include is not None:
        if len(set(policy.selection.include)) != len(policy.selection.include):
            raise ValueError("Pattern selection include must not repeat names")
        try:
            resolver = _resolve_huber_pattern if policy.huber_catalogue else resolve_pattern
            names = tuple(resolver(name) for name in policy.selection.include)
        except ValueError as exc:
            raise ValueError("Unsupported pattern names in selection include") from exc
        if len(set(names)) != len(names):
            raise ValueError("Pattern selection include must not repeat names or aliases")
        policy = replace(policy, selection=PatternSelectionPolicy(names))
    optional = _normalized_optional_sets(policy.optional_sets)
    if policy.selection.include is not None:
        mathematical = tuple(MATHEMATICAL_PATTERN_TEMPLATES[name]
                             for name in policy.selection.include
                             if name in MATHEMATICAL_PATTERN_TEMPLATES)
        _check_templates(mathematical, _template_catalog(optional))
    if not isinstance(policy.harmonic_presets, tuple):
        raise ValueError("harmonic_presets must be a tuple")
    keys = []
    for key in policy.harmonic_presets:
        if not isinstance(key, str) or key != key.strip() or key.upper() not in HARMONIC_PATTERN_PRESETS:
            raise ValueError("Unsupported harmonic pattern preset")
        keys.append(key.upper())
    if len(set(keys)) != len(keys):
        raise ValueError("harmonic_presets must be unique")
    keys = tuple(key for key in HARMONIC_PATTERN_PRESETS if key in keys)
    _check_templates(policy.templates, _template_catalog(optional))
    for template in policy.templates:
        if (_pattern_name_key(template.name) in _PATTERN_NAMES
                and template != MATHEMATICAL_PATTERN_TEMPLATES.get(template.name)
                and not (template.aliases
                         and _REGISTERED_GEOMETRY.get(template.geometry_key, (None, None))[0] == template.name)):
            raise ValueError("Custom template names must not replace a registered pattern or alias")
    normalized_orbs = tuple(sorted(_normalized_pattern_orbs(policy.orbs).items()))
    custom_names = {template.name for template in policy.templates}
    normalized_pattern_orbs = tuple(sorted(
        (_pattern_orb_name(name, custom_names), _checked_orb(name, orb))
        for name, orb in dict(policy.pattern_orbs).items()
    ))
    if len({name for name, _ in normalized_pattern_orbs}) != len(normalized_pattern_orbs):
        raise ValueError("pattern_orbs must name each pattern once")
    if any(name in HUBER_FIGURE_NAMES and name not in _PATTERN_REGISTRY for name, _ in normalized_pattern_orbs):
        raise ValueError("Huber figures use the authors' endpoint orbs and cannot override pattern_orbs")
    if policy.huber_catalogue and (policy.orb_factor != 1 or normalized_orbs or normalized_pattern_orbs
                                   or optional or keys or policy.templates):
        raise ValueError("Huber catalogue uses fixed endpoint orbs and its own diagram catalogue")
    policy = replace(
        policy, optional_sets=optional, harmonic_presets=keys,
        orbs=normalized_orbs, pattern_orbs=normalized_pattern_orbs,
    )
    return policy

"""Serializers for relationship and inter-chart vessels."""

from __future__ import annotations

from dataclasses import asdict

from moira.constants import Aspect
from moira.aspect_registry import ASPECT_ALIASES
from moira.optional_aspects import OPTIONAL_ASPECT_SETS, OPTIONAL_ASPECT_FRACTIONS
from ..models.relationship import (
    OptionalAspectCatalogResponse, OptionalAspectSetResponse, OptionalAspectMemberResponse,
)

from moira.aspects import (
    AspectClassification,
    AspectData,
    AspectFamilyProfile,
    AspectGraph,
    AspectHarmonicProfile,
    AspectMotionWitness,
    AspectStrength,
    LongitudeAspectAnalysis,
)
from moira.declination_aspects import (
    DeclinationAspect,
    DeclinationAspectAnalysis,
    DeclinationAspectMotionWitness,
)
from moira.aspect_events import MoonAspectEvent, MoonConnectionFlow
from moira.chart_shape import ChartShapeWithTruth
from moira.houses import HousePlacement
from moira.midpoints import Midpoint, MidpointCluster, MidpointWeight, PlanetaryPicture
from moira.patterns import (
    AspectPattern,
    PatternAspectContribution,
    PatternBodyRoleClassification,
    PatternBodyRoleTruth,
    PatternChartConditionProfile,
    PatternClassification,
    PatternConditionNetworkEdge,
    PatternConditionNetworkNode,
    PatternConditionNetworkProfile,
    PatternConditionProfile,
    PatternDetectionTruth,
    PatternCoherenceResult,
    PatternRequiredAspectLedger,
)
from moira.synastry import (
    CompositeChart,
    CompositeClassification,
    CompositeComputationTruth,
    DavisonChart,
    DavisonClassification,
    DavisonComputationTruth,
    DavisonInfo,
    MutualHouseOverlay,
    SynastryAspectClassification,
    SynastryAspectContact,
    SynastryAspectPolicy,
    SynastryAspectTruth,
    SynastryChartConditionProfile,
    SynastryConditionNetworkEdge,
    SynastryConditionNetworkNode,
    SynastryConditionNetworkProfile,
    SynastryConditionProfile,
    SynastryHouseOverlay,
    SynastryOverlayClassification,
    SynastryOverlayTruth,
    SynastryRelation,
)

from ..models.relationship import (
    AspectClassificationResponse,
    AspectDataResponse,
    AspectDataWithStrengthResponse,
    AspectFamilyProfileResponse,
    AspectGraphNodeResponse,
    AspectGraphResponse,
    AspectHarmonicProfileResponse,
    AspectMotionAnalysisResponse,
    AspectMotionComputationTruthResponse,
    AspectMotionWitnessResponse,
    AspectsFromLongitudesResponse,
    AspectsFromLongitudesWithGraphResponse,
    AspectsFromLongitudesWithStrengthResponse,
    DeclinationAspectComputationTruthResponse,
    DeclinationAspectMotionAnalysisResponse,
    DeclinationAspectMotionComputationTruthResponse,
    DeclinationAspectMotionWitnessResponse,
    DeclinationAspectResponse,
    DeclinationAspectsFromDeclinationsResponse,
    AspectPatternResponse,
    HuberFigureTruthResponse,
    ChartShapeComputationTruthResponse,
    ChartShapeDetectorTruthResponse,
    ChartShapeGapTruthResponse,
    ChartShapeResponse,
    CompositeChartResponse,
    CompositeClassificationResponse,
    CompositeComputationTruthResponse,
    DavisonChartResponse,
    DavisonClassificationResponse,
    DavisonComputationTruthResponse,
    DavisonInfoResponse,
    HousePlacementResponse,
    MidpointClusterResponse,
    MidpointHitResponse,
    MidpointResponse,
    MidpointSearchComputationTruthResponse,
    MidpointRequest,
    MidpointWeightResponse,
    MoonAspectEventResponse,
    MoonConnectionFlowAnalysisResponse,
    MoonConnectionFlowComputationTruthResponse,
    MoonConnectionFlowPolicyResponse,
    MoonConnectionFlowResponse,
    MutualHouseOverlayResponse,
    LongitudeAspectComputationTruthResponse,
    LongitudeAspectStrengthResponse,
    PatternAspectContributionResponse,
    PatternBodyRoleClassificationResponse,
    PatternBodyRoleTruthResponse,
    PatternChartConditionProfileResponse,
    PatternClassificationResponse,
    PatternCoherenceResponse,
    PatternConditionNetworkEdgeResponse,
    PatternConditionNetworkNodeResponse,
    PatternConditionNetworkProfileResponse,
    PatternConditionProfileResponse,
    PatternDetectionTruthResponse,
    PatternRequiredAspectLedgerResponse,
    PatternRequest,
    SuppliedPatternRequest,
    PatternGeometryResponse,
    PatternSearchComputationTruthResponse,
    PlanetaryPictureResponse,
    SynastryAspectClassificationResponse,
    SynastryAspectTruthResponse,
    SynastryChartConditionProfileResponse,
    SynastryConditionNetworkEdgeResponse,
    SynastryConditionNetworkNodeResponse,
    SynastryConditionNetworkProfileResponse,
    SynastryConditionProfileResponse,
    SynastryContactResponse,
    SynastryHouseOverlayResponse,
    SynastryOverlayClassificationResponse,
    SynastryOverlayTruthResponse,
    SynastryRelationResponse,
    SynastryPairRequest,
    SynastrySearchComputationTruthResponse,
)
from .chart import serialize_chart, serialize_houses


def serialize_aspect_classification(classification: AspectClassification) -> AspectClassificationResponse:
    return AspectClassificationResponse(
        domain=classification.domain.value,
        tier=classification.tier.value,
        family=classification.family.value,
    )


def serialize_optional_aspect_catalog() -> OptionalAspectCatalogResponse:
    """Serialize engine-owned optional sets without deriving new geometry."""
    return OptionalAspectCatalogResponse(
        sets=[
            OptionalAspectSetResponse(
                key=key, harmonic=members[0].denominator,
                members=[
                    OptionalAspectMemberResponse(
                        name=member.definition.name,
                        numerator=member.numerator, denominator=member.denominator,
                        angle_deg=member.definition.angle,
                        default_orb_deg=member.definition.default_orb,
                        aliases=[alias for alias, name in ASPECT_ALIASES.items() if name == member.definition.name],
                    ) for member in members
                ],
            ) for key, members in OPTIONAL_ASPECT_SETS.items()
        ],
        standard_aspect_count=len(Aspect.ALL),
        optional_aspect_count=sum(len(members) for members in OPTIONAL_ASPECT_SETS.values()),
    )


def serialize_aspect(aspect: AspectData) -> AspectDataResponse:
    return AspectDataResponse(
        body1=aspect.body1,
        body2=aspect.body2,
        aspect=aspect.aspect,
        symbol=aspect.symbol,
        angle=aspect.angle,
        separation=aspect.separation,
        orb=aspect.orb,
        allowed_orb=aspect.allowed_orb,
        applying=aspect.applying,
        stationary=aspect.stationary,
        classification=(
            serialize_aspect_classification(aspect.classification)
            if aspect.classification is not None
            else None
        ),
        direction=aspect.direction,
        sign_degree1=aspect.sign_degree1,
        sign_degree2=aspect.sign_degree2,
        motion_state=aspect.motion_state.value,
    )


def serialize_aspects_from_longitudes(
    analysis: LongitudeAspectAnalysis,
) -> AspectsFromLongitudesResponse:
    return AspectsFromLongitudesResponse(
        events=[serialize_aspect(aspect) for aspect in analysis.aspects],
        computation_truth=LongitudeAspectComputationTruthResponse(
            motion_semantics=analysis.motion_semantics,
            normalized_longitudes=analysis.longitudes,
            tier=analysis.tier,
            optional_sets=list(analysis.optional_sets),
            aspect_policy_authority=(
                "moira.aspect_registry.ASPECT_DEFINITIONS" if analysis.optional_sets else "moira.constants.Aspect"
            ),
            orb_factor=analysis.orb_factor,
            include_nodes=analysis.include_nodes,
            excluded_node_names=list(analysis.excluded_node_names),
            point_count=analysis.point_count,
            aspect_count=analysis.aspect_count,
        ),
    )


def serialize_aspects_from_longitudes_with_strength(
    analysis: LongitudeAspectAnalysis,
    strengths: tuple[AspectStrength | None, ...],
) -> AspectsFromLongitudesWithStrengthResponse:
    """Attach strength to the same ordered aspect results and computation truth."""
    base = serialize_aspects_from_longitudes(analysis)
    return AspectsFromLongitudesWithStrengthResponse(
        events=[
            AspectDataWithStrengthResponse(
                **event.model_dump(),
                strength=LongitudeAspectStrengthResponse(
                    exactness=strength.exactness if strength is not None else None,
                    remaining_orb_margin_deg=strength.surplus if strength is not None else aspect.orb_surplus,
                ),
            )
            for event, aspect, strength in zip(base.events, analysis.aspects, strengths, strict=True)
        ],
        computation_truth=base.computation_truth,
    )


def _serialize_aspect_family_profile(profile: AspectFamilyProfile) -> AspectFamilyProfileResponse:
    return AspectFamilyProfileResponse(
        counts={family.value: count for family, count in profile.counts.items()},
        total=profile.total,
        proportions={family.value: fraction for family, fraction in profile.proportions.items()},
        dominant=[family.value for family in profile.dominant],
    )


def serialize_aspects_from_longitudes_with_graph_profile(
    base: AspectsFromLongitudesResponse | AspectsFromLongitudesWithStrengthResponse,
    analysis: LongitudeAspectAnalysis,
    graph: AspectGraph,
    profile: AspectHarmonicProfile,
) -> AspectsFromLongitudesWithGraphResponse:
    """Reference admitted events from the graph and project their family counts."""
    # The graph retains the admitted AspectData instances, including parallel edges.
    index_by_aspect = {id(aspect): index for index, aspect in enumerate(analysis.aspects)}
    return AspectsFromLongitudesWithGraphResponse(
        events=base.events,
        computation_truth=base.computation_truth,
        aspect_graph=AspectGraphResponse(
            nodes=[
                AspectGraphNodeResponse(
                    name=node.name,
                    degree=node.degree,
                    incident_event_indices=[index_by_aspect[id(edge)] for edge in node.edges],
                    aspect_counts=dict(node.aspect_counts),
                )
                for node in graph.nodes
            ],
            edge_event_indices=[index_by_aspect[id(edge)] for edge in graph.edges],
            components=[sorted(component) for component in graph.components],
            hubs=[node.name for node in graph.hubs],
            isolated=[node.name for node in graph.isolated],
        ),
        harmonic_profile=AspectHarmonicProfileResponse(
            chart=_serialize_aspect_family_profile(profile.chart),
            by_body={name: _serialize_aspect_family_profile(body) for name, body in profile.by_body.items()},
        ),
    )


def serialize_declination_aspect(
    aspect: DeclinationAspect,
) -> DeclinationAspectResponse:
    if aspect.classification is None:
        raise ValueError("declination aspect is missing its classification")
    return DeclinationAspectResponse(
        body1=aspect.body1,
        body2=aspect.body2,
        aspect=aspect.aspect,
        dec1=aspect.dec1,
        dec2=aspect.dec2,
        orb=aspect.orb,
        allowed_orb=aspect.allowed_orb,
        classification=serialize_aspect_classification(aspect.classification),
    )


def serialize_declination_aspects_from_declinations(
    analysis: DeclinationAspectAnalysis,
) -> DeclinationAspectsFromDeclinationsResponse:
    return DeclinationAspectsFromDeclinationsResponse(
        events=[serialize_declination_aspect(aspect) for aspect in analysis.aspects],
        computation_truth=DeclinationAspectComputationTruthResponse(
            normalized_declinations=analysis.declinations,
            orb=analysis.orb,
            reference_frame=analysis.reference_frame,
            timescale=analysis.timescale,
            provenance=analysis.provenance,
            point_count=analysis.point_count,
            aspect_count=analysis.aspect_count,
        ),
    )


def serialize_declination_aspect_motion_witness(
    witness: DeclinationAspectMotionWitness,
) -> DeclinationAspectMotionAnalysisResponse:
    return DeclinationAspectMotionAnalysisResponse(
        witness=DeclinationAspectMotionWitnessResponse(
            body1=witness.body1,
            body2=witness.body2,
            aspect=witness.aspect.value,
            declination1_deg=witness.declination1_deg,
            declination2_deg=witness.declination2_deg,
            speed1_deg_per_day=witness.speed1_deg_per_day,
            speed2_deg_per_day=witness.speed2_deg_per_day,
            signed_error_deg=witness.signed_error_deg,
            relative_speed_deg_per_day=witness.relative_speed_deg_per_day,
            orb_deg=witness.orb_deg,
            orb_rate_deg_per_day=witness.orb_rate_deg_per_day,
            allowed_orb_deg=witness.allowed_orb_deg,
            within_orb=witness.within_orb,
            state=witness.state.value,
            relative_motion_stalled=witness.relative_motion_stalled,
            exact_tolerance_deg=witness.exact_tolerance_deg,
            rate_tolerance_deg_per_day=witness.rate_tolerance_deg_per_day,
            hemisphere_policy=witness.hemisphere_policy.value,
            equator_policy=witness.equator_policy.value,
            classification=serialize_aspect_classification(witness.classification),
            reference_frame=witness.reference_frame,
            timescale=witness.timescale,
            provenance=witness.provenance,
            evaluation_scope=witness.evaluation_scope,
        ),
        computation_truth=DeclinationAspectMotionComputationTruthResponse(),
    )


def serialize_aspect_motion_witness(
    witness: AspectMotionWitness,
) -> AspectMotionAnalysisResponse:
    return AspectMotionAnalysisResponse(
        witness=AspectMotionWitnessResponse(
            body1=witness.body1,
            body2=witness.body2,
            longitude1_deg=witness.longitude1_deg,
            longitude2_deg=witness.longitude2_deg,
            speed1_deg_per_day=witness.speed1_deg_per_day,
            speed2_deg_per_day=witness.speed2_deg_per_day,
            aspect=witness.aspect,
            symbol=witness.symbol,
            angle_deg=witness.angle_deg,
            branch_selection=witness.branch_selection.value,
            target_directed_separation_deg=witness.target_directed_separation_deg,
            directed_separation_deg=witness.directed_separation_deg,
            directed_error_deg=witness.directed_error_deg,
            separation_deg=witness.separation_deg,
            orb_deg=witness.orb_deg,
            allowed_orb_deg=witness.allowed_orb_deg,
            within_orb=witness.within_orb,
            orb_policy=witness.orb_policy.value,
            orb_factor=witness.orb_factor,
            relative_speed_deg_per_day=witness.relative_speed_deg_per_day,
            orb_rate_deg_per_day=witness.orb_rate_deg_per_day,
            state=witness.state.value,
            exact_tolerance_deg=witness.exact_tolerance_deg,
            rate_tolerance_deg_per_day=witness.rate_tolerance_deg_per_day,
            body1_stationary_threshold_deg_per_day=(
                witness.body1_stationary_threshold_deg_per_day
            ),
            body2_stationary_threshold_deg_per_day=(
                witness.body2_stationary_threshold_deg_per_day
            ),
            body1_stationary=witness.body1_stationary,
            body2_stationary=witness.body2_stationary,
            relative_motion_stalled=witness.relative_motion_stalled,
            stationary_reasons=[reason.value for reason in witness.stationary_reasons],
            reference_frame=witness.reference_frame,
            timescale=witness.timescale,
            provenance=witness.provenance,
            evaluation_scope=witness.evaluation_scope,
        ),
        computation_truth=AspectMotionComputationTruthResponse(
            orb_policy_authority=(
                "moira.aspect_registry.ASPECT_DEFINITIONS" if witness.aspect in OPTIONAL_ASPECT_FRACTIONS else "moira.constants.Aspect"
            ),
        ),
    )


def _serialize_moon_aspect_event(
    event: MoonAspectEvent | None,
) -> MoonAspectEventResponse | None:
    if event is None:
        return None
    return MoonAspectEventResponse(
        role=event.role.value,
        body=event.body,
        aspect_name=event.aspect_name,
        directional_angle_deg=event.directional_angle_deg,
        signed_target_deg=event.signed_target_deg,
        jd_exact=event.jd_exact,
        hours_from_query=event.hours_from_query,
        moon_longitude_at_exact_deg=event.moon_longitude_at_exact_deg,
        body_longitude_at_exact_deg=event.body_longitude_at_exact_deg,
        signed_error_at_exact_deg=event.signed_error_at_exact_deg,
        signed_error_at_query_deg=event.signed_error_at_query_deg,
    )


def serialize_moon_connection_flow_vessel(
    flow: MoonConnectionFlow,
) -> MoonConnectionFlowResponse:
    return MoonConnectionFlowResponse(
        jd_query=flow.jd_query,
        moon_sign=flow.moon_sign,
        jd_sign_ingress=flow.jd_sign_ingress,
        jd_sign_egress=flow.jd_sign_egress,
        previous_search_start=flow.previous_search_start,
        previous_search_end=flow.previous_search_end,
        next_search_start=flow.next_search_start,
        next_search_end=flow.next_search_end,
        policy=MoonConnectionFlowPolicyResponse(
            previous_window=flow.policy.previous_window.value,
            previous_lookback_days=flow.policy.previous_lookback_days,
            modern=flow.policy.modern,
            motion_orb_factor=flow.policy.motion_orb_factor,
            motion_exact_tolerance_deg=flow.policy.motion_exact_tolerance_deg,
            motion_rate_tolerance_deg_per_day=(
                flow.policy.motion_rate_tolerance_deg_per_day
            ),
        ),
        considered_bodies=list(flow.considered_bodies),
        previous_separation=_serialize_moon_aspect_event(flow.previous_separation),
        previous_motion=(
            None
            if flow.previous_motion is None
            else serialize_aspect_motion_witness(flow.previous_motion).witness
        ),
        next_connection=_serialize_moon_aspect_event(flow.next_connection),
        previous_no_event_reason=flow.previous_no_event_reason,
        next_no_event_reason=flow.next_no_event_reason,
        reference_frame=flow.reference_frame,
        timescale=flow.timescale,
        motion_speed_product=flow.motion_speed_product,
        event_search=flow.event_search,
        interpretation=flow.interpretation,
    )


def serialize_moon_connection_flow(
    flow: MoonConnectionFlow,
) -> MoonConnectionFlowAnalysisResponse:
    return MoonConnectionFlowAnalysisResponse(
        flow=serialize_moon_connection_flow_vessel(flow),
        computation_truth=MoonConnectionFlowComputationTruthResponse(),
    )


def serialize_synastry_aspect_truth(truth: SynastryAspectTruth) -> SynastryAspectTruthResponse:
    return SynastryAspectTruthResponse(
        source_label=truth.source_label,
        target_label=truth.target_label,
        source_body=truth.source_body,
        target_body=truth.target_body,
        tier=truth.tier,
        optional_sets=list(truth.optional_sets),
        include_nodes=truth.include_nodes,
        orb_factor=truth.orb_factor,
        custom_orbs=truth.custom_orbs,
        source_speed=truth.source_speed,
        target_speed=truth.target_speed,
    )


def serialize_synastry_aspect_classification(
    classification: SynastryAspectClassification,
) -> SynastryAspectClassificationResponse:
    return SynastryAspectClassificationResponse(
        contact_mode=classification.contact_mode,
        pair_mode=classification.pair_mode,
        includes_nodes=classification.includes_nodes,
        uses_custom_orbs=classification.uses_custom_orbs,
    )


def serialize_synastry_relation(relation: SynastryRelation) -> SynastryRelationResponse:
    return SynastryRelationResponse(
        kind=relation.kind,
        basis=relation.basis,
        source_label=relation.source_label,
        target_label=relation.target_label,
        source_ref=relation.source_ref,
        target_ref=relation.target_ref,
        method=relation.method,
    )


def serialize_synastry_condition_profile(
    profile: SynastryConditionProfile,
) -> SynastryConditionProfileResponse:
    return SynastryConditionProfileResponse(
        result_kind=profile.result_kind,
        condition_state=profile.condition_state.name,
        pair_mode=profile.pair_mode,
        relation_kind=profile.relation_kind,
        relation_basis=profile.relation_basis,
        method=profile.method,
        includes_nodes=profile.includes_nodes,
        includes_house_frame=profile.includes_house_frame,
        has_house_fallback=profile.has_house_fallback,
    )


def serialize_synastry_contact(contact: SynastryAspectContact) -> SynastryContactResponse:
    return SynastryContactResponse(
        aspect=serialize_aspect(contact.aspect),
        truth=serialize_synastry_aspect_truth(contact.truth),
        classification=(
            serialize_synastry_aspect_classification(contact.classification)
            if contact.classification is not None
            else None
        ),
        relation=serialize_synastry_relation(contact.relation) if contact.relation is not None else None,
        condition_profile=(
            serialize_synastry_condition_profile(contact.condition_profile)
            if contact.condition_profile is not None
            else None
        ),
    )


def serialize_synastry_search_truth(
    request: SynastryPairRequest,
    *,
    engine_entrypoint: str,
    event_count: int,
) -> SynastrySearchComputationTruthResponse:
    """Expose the effective cross-chart aspect policy even for empty results."""

    defaults = SynastryAspectPolicy()
    return SynastrySearchComputationTruthResponse(
        engine_entrypoint=engine_entrypoint,
        source_label=request.first_label,
        target_label=request.second_label,
        tier=defaults.tier if request.tier is None else request.tier,
        optional_sets=list(request.optional_sets),
        orb_factor=(
            defaults.orb_factor
            if request.orb_factor is None
            else request.orb_factor
        ),
        include_nodes=(
            defaults.include_nodes
            if request.include_nodes is None
            else request.include_nodes
        ),
        event_count=event_count,
    )


def serialize_house_placement(placement: HousePlacement) -> HousePlacementResponse:
    return HousePlacementResponse(
        house=placement.house,
        longitude=placement.longitude,
        exact_on_cusp=placement.exact_on_cusp,
        cusp_longitude=placement.cusp_longitude,
    )


def serialize_synastry_overlay_truth(truth: SynastryOverlayTruth) -> SynastryOverlayTruthResponse:
    return SynastryOverlayTruthResponse(
        source_label=truth.source_label,
        target_label=truth.target_label,
        include_nodes=truth.include_nodes,
        point_count=truth.point_count,
        target_house_system=truth.target_house_system,
        target_effective_house_system=truth.target_effective_house_system,
        target_has_fallback=truth.target_has_fallback,
    )


def serialize_synastry_overlay_classification(
    classification: SynastryOverlayClassification,
) -> SynastryOverlayClassificationResponse:
    return SynastryOverlayClassificationResponse(
        overlay_mode=classification.overlay_mode,
        pair_mode=classification.pair_mode,
        includes_nodes=classification.includes_nodes,
        has_house_fallback=classification.has_house_fallback,
    )


def serialize_synastry_overlay(overlay: SynastryHouseOverlay) -> SynastryHouseOverlayResponse:
    return SynastryHouseOverlayResponse(
        source_label=overlay.source_label,
        target_label=overlay.target_label,
        placements={name: serialize_house_placement(p) for name, p in overlay.placements.items()},
        include_nodes=overlay.include_nodes,
        computation_truth=(
            serialize_synastry_overlay_truth(overlay.computation_truth)
            if overlay.computation_truth is not None
            else None
        ),
        classification=(
            serialize_synastry_overlay_classification(overlay.classification)
            if overlay.classification is not None
            else None
        ),
        relation=serialize_synastry_relation(overlay.relation) if overlay.relation is not None else None,
        condition_profile=(
            serialize_synastry_condition_profile(overlay.condition_profile)
            if overlay.condition_profile is not None
            else None
        ),
    )


def serialize_mutual_overlay(overlays: MutualHouseOverlay) -> MutualHouseOverlayResponse:
    return MutualHouseOverlayResponse(
        first_in_second=serialize_synastry_overlay(overlays.first_in_second),
        second_in_first=serialize_synastry_overlay(overlays.second_in_first),
    )


def serialize_composite_truth(truth: CompositeComputationTruth) -> CompositeComputationTruthResponse:
    return CompositeComputationTruthResponse(
        method=truth.method,
        jd_mean=truth.jd_mean,
        includes_house_frame=truth.includes_house_frame,
        reference_latitude=truth.reference_latitude,
        house_system=truth.house_system,
        composite_mc=truth.composite_mc,
        composite_armc=truth.composite_armc,
        source_house_system=truth.source_house_system,
        source_effective_house_system=truth.source_effective_house_system,
    )


def serialize_composite_classification(
    classification: CompositeClassification,
) -> CompositeClassificationResponse:
    return CompositeClassificationResponse(
        chart_mode=classification.chart_mode,
        method=classification.method,
        includes_house_frame=classification.includes_house_frame,
    )


def serialize_composite_chart(
    chart: CompositeChart,
    aspects: LongitudeAspectAnalysis,
) -> CompositeChartResponse:
    return CompositeChartResponse(
        planets=dict(chart.planets),
        nodes=dict(chart.nodes),
        aspects=serialize_aspects_from_longitudes(aspects),
        cusps=list(chart.cusps),
        asc=chart.asc,
        mc=chart.mc,
        jd_mean=chart.jd_mean,
        computation_truth=serialize_composite_truth(chart.computation_truth) if chart.computation_truth else None,
        classification=(
            serialize_composite_classification(chart.classification)
            if chart.classification is not None
            else None
        ),
        relation=serialize_synastry_relation(chart.relation) if chart.relation is not None else None,
        condition_profile=(
            serialize_synastry_condition_profile(chart.condition_profile)
            if chart.condition_profile is not None
            else None
        ),
    )


def serialize_davison_truth(truth: DavisonComputationTruth) -> DavisonComputationTruthResponse:
    return DavisonComputationTruthResponse(
        method=truth.method,
        raw_midpoint_jd=truth.raw_midpoint_jd,
        used_jd=truth.used_jd,
        latitude_mode=truth.latitude_mode,
        longitude_mode=truth.longitude_mode,
        latitude_midpoint=truth.latitude_midpoint,
        longitude_midpoint=truth.longitude_midpoint,
        house_system=truth.house_system,
        corrected_target_mc=truth.corrected_target_mc,
        correction_applied=truth.correction_applied,
    )


def serialize_davison_classification(
    classification: DavisonClassification,
) -> DavisonClassificationResponse:
    return DavisonClassificationResponse(
        chart_mode=classification.chart_mode,
        method=classification.method,
        latitude_mode=classification.latitude_mode,
        longitude_mode=classification.longitude_mode,
        correction_mode=classification.correction_mode,
    )


def serialize_davison_info(info: DavisonInfo) -> DavisonInfoResponse:
    return DavisonInfoResponse(
        jd_midpoint=info.jd_midpoint,
        datetime_utc=info.datetime_utc.isoformat(),
        latitude_midpoint=info.latitude_midpoint,
        longitude_midpoint=info.longitude_midpoint,
        computation_truth=serialize_davison_truth(info.computation_truth) if info.computation_truth else None,
        classification=(
            serialize_davison_classification(info.classification)
            if info.classification is not None
            else None
        ),
        relation=serialize_synastry_relation(info.relation) if info.relation is not None else None,
        condition_profile=(
            serialize_synastry_condition_profile(info.condition_profile)
            if info.condition_profile is not None
            else None
        ),
    )


def serialize_davison_chart(
    chart: DavisonChart,
    aspects: LongitudeAspectAnalysis,
) -> DavisonChartResponse:
    return DavisonChartResponse(
        chart=serialize_chart(chart.chart),
        aspects=serialize_aspects_from_longitudes(aspects),
        houses=serialize_houses(chart.houses) if chart.houses is not None else None,
        info=serialize_davison_info(chart.info),
    )


def serialize_synastry_chart_condition_profile(
    profile: SynastryChartConditionProfile,
) -> SynastryChartConditionProfileResponse:
    return SynastryChartConditionProfileResponse(
        profiles=[serialize_synastry_condition_profile(item) for item in profile.profiles],
        contact_count=profile.contact_count,
        overlay_count=profile.overlay_count,
        relationship_chart_count=profile.relationship_chart_count,
        strongest_profiles=[serialize_synastry_condition_profile(item) for item in profile.strongest_profiles],
        weakest_profiles=[serialize_synastry_condition_profile(item) for item in profile.weakest_profiles],
    )


def serialize_synastry_network_node(
    node: SynastryConditionNetworkNode,
) -> SynastryConditionNetworkNodeResponse:
    return SynastryConditionNetworkNodeResponse(
        node_id=node.node_id,
        kind=node.kind,
        incoming_count=node.incoming_count,
        outgoing_count=node.outgoing_count,
        total_degree=node.total_degree,
    )


def serialize_synastry_network_edge(
    edge: SynastryConditionNetworkEdge,
) -> SynastryConditionNetworkEdgeResponse:
    return SynastryConditionNetworkEdgeResponse(
        source_id=edge.source_id,
        target_id=edge.target_id,
        relation_kind=edge.relation_kind,
        relation_basis=edge.relation_basis,
        condition_state=edge.condition_state,
    )


def serialize_synastry_network(
    profile: SynastryConditionNetworkProfile,
) -> SynastryConditionNetworkProfileResponse:
    return SynastryConditionNetworkProfileResponse(
        nodes=[serialize_synastry_network_node(node) for node in profile.nodes],
        edges=[serialize_synastry_network_edge(edge) for edge in profile.edges],
        isolated_nodes=[serialize_synastry_network_node(node) for node in profile.isolated_nodes],
        most_connected_nodes=[serialize_synastry_network_node(node) for node in profile.most_connected_nodes],
    )


def serialize_chart_shape(resolved: ChartShapeWithTruth) -> ChartShapeResponse:
    shape = resolved.result
    truth = resolved.truth
    return ChartShapeResponse(
        shape=shape.shape.value,
        occupied_arc=shape.occupied_arc,
        largest_gap=shape.largest_gap,
        leading_planet=shape.leading_planet,
        handle_planet=shape.handle_planet,
        handle_bodies=sorted(shape.handle_bodies),
        clusters=[sorted(cluster) for cluster in shape.clusters],
        computation_truth=ChartShapeComputationTruthResponse(
            input_frame=truth.input_frame,
            input_source=truth.input_source,
            normalized_longitudes=dict(truth.normalized_longitudes),
            circular_order=list(truth.circular_order),
            gaps=[
                ChartShapeGapTruthResponse(
                    from_body=gap.from_body,
                    to_body=gap.to_body,
                    gap_deg=gap.gap_deg,
                    boundary_aspect_orb_deg=gap.boundary_aspect_orb_deg,
                    group_separating=gap.group_separating,
                )
                for gap in truth.gaps
            ],
            detector_attempts=[
                ChartShapeDetectorTruthResponse(
                    detector=attempt.detector,
                    matched=attempt.matched,
                )
                for attempt in truth.detector_attempts
            ],
            selected_detector=truth.selected_detector,
            selected_reason=truth.selected_reason,
            canonical_body_set=list(truth.canonical_body_set),
            body_count=truth.body_count,
            classification_policy=truth.classification_policy,
            borderline_policy=truth.borderline_policy,
            interpretation=truth.interpretation,
        ),
    )


def serialize_pattern_body_role_truth(role: PatternBodyRoleTruth) -> PatternBodyRoleTruthResponse:
    return PatternBodyRoleTruthResponse(body=role.body, role=role.role)


def serialize_pattern_detection_truth(
    truth: PatternDetectionTruth,
) -> PatternDetectionTruthResponse:
    return PatternDetectionTruthResponse(
        pattern_name=truth.pattern_name,
        detector=truth.detector,
        source_kind=truth.source_kind,
        orb_factor=truth.orb_factor,
        body_roles=[serialize_pattern_body_role_truth(role) for role in truth.body_roles],
        centroid_longitude=truth.centroid_longitude,
        max_body_distance=truth.max_body_distance,
        orb_limit=truth.orb_limit,
        applied_orbs=dict(truth.applied_orbs),
    )


def serialize_pattern_body_role_classification(
    role: PatternBodyRoleClassification,
) -> PatternBodyRoleClassificationResponse:
    return PatternBodyRoleClassificationResponse(body=role.body, role=role.role.value)


def serialize_pattern_classification(
    classification: PatternClassification,
) -> PatternClassificationResponse:
    return PatternClassificationResponse(
        pattern_name=classification.pattern_name,
        detector=classification.detector,
        source_kind=classification.source_kind.value,
        symmetry=classification.symmetry.value,
        body_count=classification.body_count,
        has_apex=classification.has_apex,
        body_roles=[
            serialize_pattern_body_role_classification(role)
            for role in classification.body_roles
        ],
    )


def serialize_pattern_contribution(
    contribution: PatternAspectContribution,
) -> PatternAspectContributionResponse:
    return PatternAspectContributionResponse(
        pattern_name=contribution.pattern_name,
        role=contribution.role.value,
        body1=contribution.body1,
        body2=contribution.body2,
        aspect_name=contribution.aspect_name,
        aspect_angle=contribution.aspect_angle,
        aspect=serialize_aspect(contribution.aspect),
    )


def serialize_pattern_condition_profile(
    profile: PatternConditionProfile,
) -> PatternConditionProfileResponse:
    return PatternConditionProfileResponse(
        pattern_name=profile.pattern_name,
        detector=profile.detector,
        source_kind=profile.source_kind.value,
        symmetry=profile.symmetry.value,
        body_count=profile.body_count,
        has_apex=profile.has_apex,
        contribution_count=profile.contribution_count,
        all_contribution_count=profile.all_contribution_count,
        structured_contribution_count=profile.structured_contribution_count,
        generic_contribution_count=profile.generic_contribution_count,
        state=profile.state.value,
    )


def serialize_pattern_required_aspect_ledger(
    ledger: PatternRequiredAspectLedger,
) -> PatternRequiredAspectLedgerResponse:
    return PatternRequiredAspectLedgerResponse(
        body1=ledger.body1,
        body2=ledger.body2,
        aspect=ledger.aspect,
        actual_orb_deg=ledger.actual_orb_deg,
        reference_orb_deg=ledger.reference_orb_deg,
        reference_orb_use=ledger.reference_orb_use,
        motion_state=ledger.motion_state,
        is_limiting=ledger.is_limiting,
        exceeds_reference=ledger.exceeds_reference,
    )


def serialize_pattern_coherence(
    result: PatternCoherenceResult,
) -> PatternCoherenceResponse:
    return PatternCoherenceResponse(
        policy_id=result.policy_id,
        pattern_name=result.pattern_name,
        band=result.band.value,
        motion_qualifier=result.motion_qualifier.value if result.motion_qualifier is not None else None,
        weakest_link_ratio=result.weakest_link_ratio,
        limiting_aspects=[serialize_pattern_required_aspect_ledger(item) for item in result.limiting_aspects],
        required_aspects=[serialize_pattern_required_aspect_ledger(item) for item in result.required_aspects],
        supplemental_aspects=[serialize_pattern_required_aspect_ledger(item) for item in result.supplemental_aspects],
        motion_counts=dict(result.motion_counts),
        plain_language_summary=result.plain_language_summary,
        assessment_reason=result.assessment_reason,
        is_assessed=result.is_assessed,
    )


def serialize_aspect_pattern(
    pattern: AspectPattern,
    coherence: PatternCoherenceResult | None = None,
) -> AspectPatternResponse:
    return AspectPatternResponse(
        name=pattern.name,
        bodies=list(pattern.bodies),
        aspects=[serialize_aspect(aspect) for aspect in pattern.aspects],
        apex=pattern.apex,
        huber=HuberFigureTruthResponse.model_validate(asdict(pattern.huber)) if pattern.huber is not None else None,
        geometry=(
            PatternGeometryResponse(
                template_name=pattern.geometry.template.name,
                phases=[(phase.numerator, phase.denominator)
                        for phase in pattern.geometry.template.phases],
                vertex_bodies=list(pattern.geometry.vertex_bodies),
                orientation=pattern.geometry.orientation,
                harmonic=pattern.geometry.template.harmonic,
                source=pattern.geometry.template.source,
                required_optional_sets=list(pattern.geometry.template.required_optional_sets),
                aliases=list(pattern.geometry.template.aliases),
            ) if pattern.geometry is not None else None
        ),
        detection_truth=(
            serialize_pattern_detection_truth(pattern.detection_truth)
            if pattern.detection_truth is not None
            else None
        ),
        classification=(
            serialize_pattern_classification(pattern.classification)
            if pattern.classification is not None
            else None
        ),
        all_contributions=[
            serialize_pattern_contribution(item) for item in pattern.all_contributions
        ],
        contributions=[
            serialize_pattern_contribution(item) for item in pattern.contributions
        ],
        condition_profile=(
            serialize_pattern_condition_profile(pattern.condition_profile)
            if pattern.condition_profile is not None
            else None
        ),
        coherence=(
            coherence
            if isinstance(coherence, PatternCoherenceResponse)
            else (
                serialize_pattern_coherence(coherence)
                if coherence is not None
                else None
            )
        ),
    )


def serialize_pattern_search_truth(
    request: PatternRequest | SuppliedPatternRequest,
    *,
    pattern_count: int,
) -> PatternSearchComputationTruthResponse:
    """Expose pattern selection and coherence inputs beside the result list."""

    policy = request.engine_policy()
    chart_backed = isinstance(request, PatternRequest)
    return PatternSearchComputationTruthResponse(
        aspect_catalog=("huber_longitude" if policy.huber_catalogue
                        else "standard_plus_optional_longitude" if policy.optional_sets
                        else "standard_longitude"),
        position_source="chart_longitudes" if chart_backed else "caller_supplied_longitudes",
        motion_source="chart_longitude_rates_for_coherence" if chart_backed else "not_requested",
        include_nodes=request.include_nodes if chart_backed else False,
        orb_factor=request.orb_factor,
        orbs=dict(request.orbs),
        pattern_orbs=dict(request.pattern_orbs),
        selection_mode=(
            "all_registered_patterns"
            if request.include is None
            else "explicit_pattern_names"
        ),
        requested_patterns=[] if request.include is None else list(request.include),
        resolved_patterns=[] if policy.selection.include is None else list(policy.selection.include),
        optional_sets=list(policy.optional_sets),
        harmonic_presets=list(policy.harmonic_presets),
        requested_templates=[template.name for template in policy.templates],
        dominant_only=request.dominant_only,
        pattern_count=pattern_count,
    )


def serialize_pattern_chart_condition_profile(
    profile: PatternChartConditionProfile,
) -> PatternChartConditionProfileResponse:
    return PatternChartConditionProfileResponse(
        profiles=[serialize_pattern_condition_profile(item) for item in profile.profiles],
        reinforced_count=profile.reinforced_count,
        mixed_count=profile.mixed_count,
        weakened_count=profile.weakened_count,
        structured_contribution_total=profile.structured_contribution_total,
        generic_contribution_total=profile.generic_contribution_total,
        strongest_patterns=list(profile.strongest_patterns),
        weakest_patterns=list(profile.weakest_patterns),
    )


def serialize_pattern_network_node(
    node: PatternConditionNetworkNode,
) -> PatternConditionNetworkNodeResponse:
    return PatternConditionNetworkNodeResponse(
        node_id=node.node_id,
        kind=node.kind,
        label=node.label,
        incoming_count=node.incoming_count,
        outgoing_count=node.outgoing_count,
        total_degree=node.total_degree,
    )


def serialize_pattern_network_edge(
    edge: PatternConditionNetworkEdge,
) -> PatternConditionNetworkEdgeResponse:
    return PatternConditionNetworkEdgeResponse(
        source_id=edge.source_id,
        target_id=edge.target_id,
        pattern_name=edge.pattern_name,
        role=edge.role.value,
    )


def serialize_pattern_network(
    profile: PatternConditionNetworkProfile,
) -> PatternConditionNetworkProfileResponse:
    return PatternConditionNetworkProfileResponse(
        nodes=[serialize_pattern_network_node(node) for node in profile.nodes],
        edges=[serialize_pattern_network_edge(edge) for edge in profile.edges],
        isolated_bodies=list(profile.isolated_bodies),
        most_connected_nodes=list(profile.most_connected_nodes),
    )


def serialize_midpoint(midpoint: Midpoint) -> MidpointResponse:
    return MidpointResponse(
        planet_a=midpoint.planet_a,
        planet_b=midpoint.planet_b,
        longitude=midpoint.longitude,
        sign=midpoint.sign,
        sign_symbol=midpoint.sign_symbol,
        sign_degree=midpoint.sign_degree,
    )


def serialize_midpoint_search_truth(
    request: MidpointRequest,
    *,
    engine_entrypoint: str,
    event_count: int,
) -> MidpointSearchComputationTruthResponse:
    """Expose the selected midpoint, dial, ordering, and score policy."""

    policy = {
        "calculate_midpoints": {
            "dial_semantics": "not_applicable",
            "focus_policy": "not_applicable",
            "score_semantics": "not_applicable",
            "ordering": "filtered_chart_pair_order",
        },
        "planetary_pictures": {
            "dial_semantics": "longitude_modulo_dial_size",
            "focus_policy": "focus_excluded_from_generating_pair",
            "score_semantics": "not_applicable",
            "ordering": "orb_ascending",
        },
        "midpoint_weighting": {
            "dial_semantics": "longitude_modulo_dial_size",
            "focus_policy": "focus_excluded_from_generating_pair",
            "score_semantics": "planetary_picture_count_per_focus",
            "ordering": "score_descending_then_planet_name",
        },
    }.get(engine_entrypoint)
    if policy is None:
        raise ValueError(f"unsupported midpoint truth entrypoint: {engine_entrypoint}")

    return MidpointSearchComputationTruthResponse(
        engine_entrypoint=engine_entrypoint,
        planet_set=request.planet_set,
        include_nodes=request.include_nodes,
        orb=getattr(request, "orb", None),
        dial=getattr(request, "dial", None),
        event_count=event_count,
        **policy,
    )


def serialize_midpoint_hit(item: tuple[Midpoint, float]) -> MidpointHitResponse:
    midpoint, orb = item
    return MidpointHitResponse(midpoint=serialize_midpoint(midpoint), orb=orb)


def serialize_planetary_picture(picture: PlanetaryPicture) -> PlanetaryPictureResponse:
    return PlanetaryPictureResponse(
        focus=picture.focus,
        pair_a=picture.pair_a,
        pair_b=picture.pair_b,
        midpoint_longitude=picture.midpoint_longitude,
        orb=picture.orb,
        dial=picture.dial,
    )


def serialize_midpoint_weight(weight: MidpointWeight) -> MidpointWeightResponse:
    return MidpointWeightResponse(
        planet=weight.planet,
        score=weight.score,
        pictures=[serialize_planetary_picture(item) for item in weight.pictures],
    )


def serialize_midpoint_cluster(cluster: MidpointCluster) -> MidpointClusterResponse:
    return MidpointClusterResponse(
        dial_position=cluster.dial_position,
        midpoints=[serialize_midpoint(item) for item in cluster.midpoints],
        spread=cluster.spread,
        dial=cluster.dial,
    )


__all__ = [
    "serialize_optional_aspect_catalog",
    "serialize_aspect",
    "serialize_aspect_motion_witness",
    "serialize_aspects_from_longitudes",
    "serialize_declination_aspect",
    "serialize_declination_aspects_from_declinations",
    "serialize_declination_aspect_motion_witness",
    "serialize_aspect_pattern",
    "serialize_chart_shape",
    "serialize_composite_chart",
    "serialize_davison_chart",
    "serialize_midpoint",
    "serialize_midpoint_cluster",
    "serialize_midpoint_hit",
    "serialize_midpoint_search_truth",
    "serialize_midpoint_weight",
    "serialize_moon_connection_flow",
    "serialize_moon_connection_flow_vessel",
    "serialize_mutual_overlay",
    "serialize_pattern_chart_condition_profile",
    "serialize_pattern_coherence",
    "serialize_pattern_network",
    "serialize_pattern_required_aspect_ledger",
    "serialize_pattern_search_truth",
    "serialize_synastry_chart_condition_profile",
    "serialize_synastry_contact",
    "serialize_synastry_search_truth",
    "serialize_synastry_network",
]

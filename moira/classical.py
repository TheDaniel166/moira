"""
moira.classical — Traditional and classical astrology surface.

Builds on ``moira.essentials`` and adds the techniques of traditional
Western and Arabic astrology: essential and accidental dignities,
Arabic parts (lots), fixed stars, lunar mansions, midpoints,
profections, planetary hours, time-lord systems (firdaria, zodiacal
releasing, Vimshottari dasha), and Vedic divisional charts.

Usage
-----
    from moira.classical import *

    # Everything from essentials is included, plus:
    dignities = calculate_dignities(chart.longitudes(), houses.asc)
    lots = calculate_lots(chart.longitudes(), houses.asc, is_day=True)

Next step
---------
For transits, progressions, synastry, eclipses, and returns, move to
``moira.predictive``.

For the complete surface, import from ``moira.facade``.
"""

from __future__ import annotations

# ── Everything from essentials ───────────────────────────────────────────
from .essentials import *  # noqa: F401,F403
from .essentials import __all__ as _essentials_all

# ── Houses (full) ────────────────────────────────────────────────────────
from .houses import (
    HouseSystemFamily, HouseSystemCuspBasis,
    UnknownSystemPolicy, PolarFallbackPolicy,
    HouseSystemClassification, classify_house_system, HousePolicy,
    HousePlacement, HouseBoundaryProfile,
    HouseAngularity, HouseAngularityProfile,
    HouseSystemComparison, HousePlacementComparison,
    HouseOccupancy, HouseDistributionProfile,
    describe_boundary, describe_angularity,
    compare_systems, compare_placements, distribute_points,
    Quadrant, QuadrantEmphasisProfile, quadrant_of, quadrant_emphasis,
    DiurnalQuadrant, DiurnalPosition, DiurnalEmphasisProfile,
    diurnal_position, diurnal_emphasis,
)

# ── Aspects (full) ───────────────────────────────────────────────────────
from .aspects import (
    ASPECT_ALIASES,
    ASPECT_DEFINITIONS, OPTIONAL_ASPECT_SETS, OPTIONAL_ASPECT_FRACTIONS,
    resolve_aspect,
    AspectDefinition, ASPECT_TIERS,
    CANONICAL_ASPECTS,
    AspectDirection, HellenisticAspectEvaluationStatus,
    HellenisticOvercomingRelation,
    AspectDomain, AspectFamily, AspectPattern as LegacyAspectPattern,
    AspectPatternKind, AspectTier, MotionState,
    AspectClassification, HellenisticDirectionTruth,
    HellenisticOvercomingTruth, HellenisticSuperiorityTruth,
    AspectFamilyProfile, AspectGraph,
    AspectGraphNode, AspectHarmonicProfile,
    AspectStrength, DeclinationAspect, DeclinationAspectAnalysis,
    DeclinationAspectKind, DeclinationAspectMotionWitness,
    DeclinationAspectPolicy, DeclinationEquatorPolicy,
    DeclinationHemispherePolicy, DeclinationMotionState,
    aspect_harmonic_profile, aspect_motion_state, aspect_strength,
    aspects_between, aspects_to_point, build_aspect_graph,
    declination_aspect_motion_witness,
    declination_aspects_from_declinations,
    find_declination_aspects, find_whole_sign_aspects, find_patterns,
    hellenistic_superiority_truth, overcoming,
)

# ── Dignities (full) ─────────────────────────────────────────────────────
from .dignities import (
    TruthEvaluationStatus, HorizonHemisphere, HorizonComputationMethod,
    SectComponentKind,
    ConditionPolarity,
    PlanetarySolarPhaseKind,
    EssentialDignityKind, AccidentalConditionKind,
    SectStateKind, SolarConditionKind, SolarProximityBand,
    ReceptionKind, ReceptionBasis, ReceptionMode,
    PlanetaryConditionState,
    EssentialDignityDoctrine, HalbHayzDoctrine, MercurySectModel,
    EssentialDignityPolicy, SolarConditionPolicy,
    MutualReceptionPolicy, SectHayzPolicy,
    AccidentalDignityPolicy, DignityComputationPolicy, DignityHorizonFrame,
    PlanetaryReception, PlanetaryConditionProfile, ChartConditionProfile,
    ConditionNetworkNode, ConditionNetworkEdge, ConditionNetworkProfile,
    EssentialDignityClassification, AccidentalConditionClassification,
    AccidentalDignityClassification, SectClassification,
    SolarConditionClassification, ReceptionClassification,
    EssentialDignityComponentTruth, PlanetarySolarPhaseTruth,
    SolarProximityTruth, BesiegingDependencyCompletenessTruth,
    BesiegingTruth, MercuryPhaseTruth, HorizonTruth, SectComponentTruth,
    EssentialDignityTruth, AccidentalDignityCondition,
    SolarConditionTruth, MutualReceptionTruth,
    SectTruth, AccidentalDignityTruth,
    PlanetaryDignity,
    calculate_dignities, calculate_receptions,
    calculate_condition_profiles, calculate_chart_condition_profile,
    calculate_condition_network_profile,
    DignitiesService,
    sect_light, is_day_chart, almuten_figuris, almuten_of_degree, find_phasis,
    halb_required_hemisphere, is_in_hayz, is_in_sect,
    solar_proximity_truth, planetary_solar_phase_truth, besieging_truth,
    mutual_receptions,
)

# ── Lots (Arabic Parts) ─────────────────────────────────────────────────
from .lots import (
    LotReferenceKind, LotReversalKind, LotArcPolicy, LotDependencyRole,
    LotEvaluationStatus,
    LotConditionState, LotConditionNetworkEdgeMode,
    LotsReferenceFailureMode, LotsDerivedReferencePolicy,
    LotsExternalReferencePolicy, LotsComputationPolicy,
    LotReferenceTruth, ArabicPartComputationTruth,
    LotReferenceClassification, ArabicPartClassification,
    LotDependency, LotDependencyCompletenessTruth,
    LotAstrologicalConditionTruth, LotNotEvaluable, LotsEvaluation, LotsHouseFrame,
    LotConditionProfile,
    LotChartConditionProfile,
    LotConditionNetworkNode, LotConditionNetworkEdge,
    LotConditionNetworkProfile,
    ArabicPart, PartDefinition,
    calculate_lots, evaluate_lots,
    calculate_lot_dependencies, calculate_all_lot_dependencies,
    calculate_lot_condition_profiles, calculate_lot_chart_condition_profile,
    calculate_lot_condition_network_profile,
    ArabicPartsService, list_parts,
    HELLENISTIC_SUPPORTING_LOTS, exaltation_lot_name,
    select_supporting_hellenistic_lots,
)
from .twelfth_parts import TwelfthPartPosition, twelfth_part_of
from .hellenistic_relations import (
    HellenisticAdherenceTruth, HellenisticAssembleCondition,
    HellenisticPlanetOvercomingTruth, HellenisticRayTruth,
    HellenisticTestimonyTruth, HellenisticTestimonyWitness,
    assemble_hellenistic_condition,
)
from .hellenistic_labels import (
    HELLENISTIC_OVERLAY_CAVEATS, HellenisticOverlayLabels,
)
from .circumambulations import (
    CircumambulationPeriod, CircumambulationResult,
    CircumambulationStatus, CircumambulationTimeKey, circumambulate,
)
from .valens_transmissions import (
    TransmissionEdge, TransmissionEndpointKind, TransmissionGraph,
    TransmissionKind, TransmissionStatus, valens_transmission_graph,
)
from .hellenistic_offices import (
    HellenisticOfficeCandidate, HellenisticOfficeHunt,
    HellenisticOfficeStatus, hunt_hellenistic_offices,
)

# ── Unified Hellenistic profile ─────────────────────────────────────────
from .hellenistic import (
    HELLENISTIC_CLASSICAL_PLANETS, HELLENISTIC_PROFILE_LOTS,
    HellenisticProfileStatus, HellenisticProfileComponent,
    HellenisticProfileExclusion, HellenisticProfilePolicy,
    HellenisticEssentialDignityComponentTruth,
    HellenisticPlanetaryJoyTruth, HellenisticPlanetProfile,
    HellenisticAspectProfile, HellenisticLotProfile,
    HellenisticDecennialSnapshot, HellenisticZodiacalReleasingSnapshot,
    HellenisticObserverContext, HellenisticProfileNotEvaluable,
    HellenisticProfileProvenance, HellenisticNamedTwelfthPart,
    HellenisticProfileOverlays, HellenisticRevivalPolicy,
    HellenisticSignPerMonthProfection,
    HellenisticChartProfile, hellenistic_chart_profile,
)

# ── Midpoints ────────────────────────────────────────────────────────────
from .midpoints import (
    Midpoint, PlanetaryPicture, MidpointWeight, MidpointCluster,
    MidpointsService, CLASSIC_7, MODERN_3, MODERN_10, EXTENDED,
    calculate_midpoints, midpoints_to_point,
    to_dial, to_dial_90, to_dial_45, to_dial_22_5,
    dial_90_midpoints, dial_45_midpoints, dial_22_5_midpoints,
    midpoint_tree,
    planetary_pictures, midpoint_weighting,
    activated_midpoints, midpoint_clusters,
)

# ── Antiscia ─────────────────────────────────────────────────────────────
from .antiscia import AntisciaAspect, find_antiscia, antiscia_to_point
from .midpoints import antiscion, contra_antiscion
from .uranian_pictures import (
    UranianAxisTerm, UranianDiscoveredAxis, UranianFactor, UranianLongitudeEvidence, UranianPicture,
    UranianPictureGroup, UranianPictureProfile, UranianSensitiveHit, UranianSensitivePoint,
    uranian_discover_axes, uranian_picture_profile, uranian_sensitive_point,
    UranianSumDifferenceHit, UranianSumDifferencePoint, UranianSumDifferenceProfile,
    uranian_sum_difference_profile,
)
from .uranian_houses import (
    UranianHouseAxis, UranianHouseAxisMatch, UranianHouseFrame, UranianHousePicture,
    UranianHousePlacement, UranianHouseProfile, UranianHouseReflection, uranian_house_profile,
)
from .uranian_chart_profiles import (
    UranianDifferentiatedLayer, UranianDifferentiatedChartProfile, UranianBirthChart,
    UranianComparisonRadix, UranianComparisonContact, UranianComparisonDirection,
    UranianComparisonProfile, uranian_differentiation_from_geometry,
    uranian_differentiated_chart_profile, uranian_comparison_from_geometry,
    uranian_comparison_profile,
)
from .uranian_declination_pictures import (
    UranianDeclinationOperand, UranianDeclinationValue, UranianDeclinationExpression,
    UranianDeclinationEquation, UranianDeclinationEquationResult,
    UranianDeclinationPictureProfile, uranian_declination_picture_profile,
)
from .uranian_earth_year import (
    UranianEarthYearActivation, UranianEarthYearReturn, UranianEarthYearLocalReturns,
    uranian_earth_year_activation_from_geometry, uranian_earth_year_activation,
    uranian_earth_year_local_returns,
)
from .uranian_equations import (
    UranianLongitudeExpression, UranianLongitudeEquation, UranianLongitudeEquationResult,
    UranianEquationPass, UranianEquationSearch, uranian_evaluate_longitude_equation,
    uranian_equation_search,
)
from .uranian_declination import (
    UranianDeclinationFactor, UranianDirectedDeclination, UranianDeclinationContact,
    UranianSolarArcDeclinationProfile, UranianDeclinationArc, UranianDeclinationArcSolutions,
    uranian_solar_arc_declination_parallels, uranian_declination_parallels_from_geometry,
    uranian_solve_declination_arcs,
)
from .uranian_lunar import (
    UranianDailyLunarChart, UranianLunationPhase, UranianLunationProfection,
    UranianLunarProjection, UranianLunarProjectionPoint, UranianSynodicLunation,
    uranian_daily_lunar_chart, uranian_lunation_profection, uranian_synodic_lunation,
)
from .uranian_progressive_year import (
    UranianProgressiveYearChart, UranianProgressiveYearMoment, uranian_progressive_year_horoscope,
)
from .uranian_rectification import (
    UranianRectificationOperand, UranianRectificationEquation, UranianRectificationContact,
    UranianRectificationRow, UranianRectificationCandidate, UranianRectificationResult,
    UranianRectificationSolarWitness, UranianRectificationSolarEstimate,
    uranian_birth_time_rectification, uranian_rectification_solar_estimate,
)
from .uranian_timing import (
    UranianActivationPass, UranianActivationSearch, UranianActivationWindow, UranianForecastProfile,
    UranianPersonalDailyHoroscope, uranian_activation_search, uranian_forecast_profile,
    uranian_personal_daily_horoscope,
    UranianEarthYearChart, uranian_earth_year_chart,
)

# ── Fixed stars ──────────────────────────────────────────────────────────
from .stars import (
    StarPositionTruth, StarPositionClassification,
    StarRelation, StarConditionState,
    StarConditionProfile, StarChartConditionProfile,
    StarConditionNetworkNode, StarConditionNetworkEdge,
    StarConditionNetworkProfile,
    FixedStarLookupPolicy, FixedStarComputationPolicy,
    DEFAULT_FIXED_STAR_POLICY,
    StarPosition,
    load_catalog, star_at, all_stars_at,
    list_stars, find_stars, star_magnitude,
    star_chart_condition_profile, star_condition_network_profile,
    # Unified star API
    StellarQuality,
    UnifiedStarMergePolicy, UnifiedStarComputationPolicy,
    FixedStarTruth, FixedStarClassification,
    UnifiedStarRelation, FixedStar,
    stars_near, stars_by_magnitude,
    list_named_stars, find_named_stars,
)

# ── Arabic Lunar Mansions ────────────────────────────────────────────────
from .manazil import (
    ElectionalMansion, MansionPosition, MansionTradition,
    AL_BIRUNI_MANSIONS, AGRIPPA_MANSIONS, MANSION_SPAN,
    mansion_of, mansion_of_sidereal,
    all_mansions_at, all_mansions_at_sidereal,
    moon_mansion, variant_nature, variant_signification,
)

# ── Nakshatras ───────────────────────────────────────────────────────────
from .sidereal import NakshatraPosition, nakshatra_of, all_nakshatras_at

# ── Profections ──────────────────────────────────────────────────────────
from .profections import (
    LeapDayAnniversaryPolicy, MonthlyProfectionIntervalPolicy,
    ProfectionAmbiguousTimePolicy,
    ProfectionChronologyMethod, ProfectionIntervalBoundarySemantics,
    ProfectionActivationStatus,
    ProfectionActivationBodyTruth, ProfectionActivationTruth,
    MonthlyProfectionInterval, ProfectionChronology, ProfectionResult,
    profection_activation_truth, profection_chronology,
    annual_profection, monthly_profection, profection_schedule,
)

# ── Planetary hours ──────────────────────────────────────────────────────
from .planetary_hours import PlanetaryHour as PlanetaryHourClassical
from .planetary_hours import PlanetaryHoursDay, planetary_hours

# ── Longevity (Hyleg / Alcocoden) ────────────────────────────────────────
from .longevity import HylegResult, find_hyleg, calculate_longevity

# ── Time lords — Firdaria ────────────────────────────────────────────────
from .timelords import (
    FIRDARIA_DIURNAL, FIRDARIA_NOCTURNAL, FIRDARIA_NOCTURNAL_BONATTI,
    CHALDEAN_ORDER, MINOR_YEARS,
    FirdarSequenceKind, TimelordEvaluationStatus,
    DecennialSequenceKind, DecennialTimeBasis,
    DecennialSequenceBodyTruth, DecennialSequenceAssemblyTruth,
    ZRAngularityClass, ZRFortuneAngularityTruth, ZRPeakGrade, ZRStartShiftTruth,
    FirdarYearPolicy, DecennialPolicy, ZRYearPolicy,
    TimelordComputationPolicy, DEFAULT_TIMELORD_POLICY,
    FirdarPeriod as FirdarPeriodTL, DecennialPeriod, ReleasingPeriod,
    FirdarMajorGroup, DecennialMajorGroup, DecennialPeriodGroup, ZRPeriodGroup,
    FirdarConditionProfile, DecennialConditionProfile, ZRConditionProfile,
    FirdarSequenceProfile, DecennialSequenceProfile, ZRSequenceProfile,
    FirdarActivePair, DecennialActivePair, DecennialActivePath, ZRLevelPair,
    firdaria, current_firdaria,
    decennials, decennial_sequence_truth, current_decennials,
    zodiacal_releasing, zr_fortune_angularity_truth, zr_peak_grade, current_releasing,
    zr_start_shift_truth,
    group_firdaria, group_decennials, group_releasing,
    firdar_condition_profile, decennial_condition_profile, zr_condition_profile,
    firdar_sequence_profile, decennial_sequence_profile, zr_sequence_profile,
    firdar_active_pair, decennial_active_pair, decennial_active_path, zr_level_pair,
    validate_firdaria_output, validate_decennials_output, validate_releasing_output,
)

# ── Vimshottari Dasha ────────────────────────────────────────────────────
from .dasha import (
    VIMSHOTTARI_YEARS, VIMSHOTTARI_SEQUENCE, VIMSHOTTARI_TOTAL,
    VIMSHOTTARI_YEAR_BASIS, VIMSHOTTARI_LEVEL_NAMES,
    DashaLordType,
    VimshottariYearPolicy, VimshottariAyanamsaPolicy,
    VimshottariComputationPolicy, DEFAULT_VIMSHOTTARI_POLICY,
    DashaPeriod, DashaActiveLine,
    DashaConditionProfile, DashaSequenceProfile,
    DashaLordPair,
    vimshottari, current_dasha, dasha_balance,
    dasha_active_line,
    dasha_condition_profile, dasha_sequence_profile, dasha_lord_pair,
    validate_vimshottari_output,
)

# ── Varga (Vedic divisional charts) ─────────────────────────────────────
from .varga import (
    VargaPoint, calculate_varga,
    navamsa, saptamsa, dashamansa, dwadashamsa, trimshamsa,
)

# ── Cycles engine ────────────────────────────────────────────────────────
from .cycles import (
    SynodicPhase, GreatMutationElement, PlanetaryAgeName,
    ReturnEvent, ReturnSeries,
    return_series, half_return_series, lifetime_returns,
    SynodicCyclePosition, synodic_cycle_position,
    GreatConjunction, GreatConjunctionSeries, MutationPeriod,
    great_conjunctions, mutation_period_at,
    PlanetaryAgePeriod, PlanetaryAgeProfile,
    planetary_age_at, planetary_age_profile,
)

# ── Huber age point ──────────────────────────────────────────────────────
from .huber import (
    HouseZone, PHI, PHI_COMPLEMENT, CYCLE_YEARS, YEARS_PER_HOUSE,
    HouseZoneProfile, AgePointPosition, DynamicIntensity,
    PlanetIntensityScore, ChartIntensityProfile,
    house_zones, age_point, age_point_contacts,
    dynamic_intensity, intensity_at, chart_intensity_profile,
    HuberChart, HuberChartPosition, huber_house_chart, huber_moon_node_chart,
)
from .huber_clicks import HuberClickContact, HuberClickHoroscope, HuberClickMode, huber_click_horoscope
from .huber_dynamics import (
    HuberCountingContribution, HuberCountingTotals, HuberDynamicCounting,
    HuberDynamicQuadrants, HuberQuadrant, HuberQuadrantPosition,
    huber_dynamic_counting, huber_dynamic_quadrants,
)
from .huber_family import HuberFamilyModel, HuberFamilyPlacement, HuberFamilyRelationship, huber_family_model
from .huber_integration import HuberIntegrationChart, huber_integration_chart
from .lifeclock import (
    LifeClockEvent, LifeClockResult, huber_lifeclock, huber_nodal_age_point, huber_temperament_age_point,
)


# ── Build __all__ ────────────────────────────────────────────────────────

_CLASSICAL_OWN: list[str] = [
    # Houses full
    "HouseSystemFamily", "HouseSystemCuspBasis",
    "UnknownSystemPolicy", "PolarFallbackPolicy",
    "HouseSystemClassification", "classify_house_system", "HousePolicy",
    "HousePlacement", "HouseBoundaryProfile",
    "HouseAngularity", "HouseAngularityProfile",
    "HouseSystemComparison", "HousePlacementComparison",
    "HouseOccupancy", "HouseDistributionProfile",
    "describe_boundary", "describe_angularity",
    "compare_systems", "compare_placements", "distribute_points",
    "Quadrant", "QuadrantEmphasisProfile", "quadrant_of", "quadrant_emphasis",
    "DiurnalQuadrant", "DiurnalPosition", "DiurnalEmphasisProfile",
    "diurnal_position", "diurnal_emphasis",
    # Aspects full
    "AspectDefinition", "ASPECT_TIERS", "CANONICAL_ASPECTS", "ASPECT_ALIASES", "ASPECT_DEFINITIONS", "OPTIONAL_ASPECT_SETS", "OPTIONAL_ASPECT_FRACTIONS", "resolve_aspect",
    "AspectDirection", "HellenisticAspectEvaluationStatus",
    "HellenisticOvercomingRelation",
    "AspectDomain", "AspectFamily", "LegacyAspectPattern", "AspectPatternKind", "AspectTier", "MotionState",
    "AspectClassification", "HellenisticDirectionTruth",
    "HellenisticOvercomingTruth", "HellenisticSuperiorityTruth",
    "AspectFamilyProfile", "AspectGraph",
    "AspectGraphNode", "AspectHarmonicProfile",
    "AspectStrength", "DeclinationAspect", "DeclinationAspectAnalysis",
    "DeclinationAspectKind", "DeclinationAspectMotionWitness",
    "DeclinationAspectPolicy", "DeclinationEquatorPolicy",
    "DeclinationHemispherePolicy", "DeclinationMotionState",
    "aspect_harmonic_profile", "aspect_motion_state", "aspect_strength",
    "aspects_between", "aspects_to_point", "build_aspect_graph",
    "declination_aspect_motion_witness",
    "declination_aspects_from_declinations",
    "find_declination_aspects", "find_whole_sign_aspects", "find_patterns",
    "hellenistic_superiority_truth", "overcoming",
    # Dignities
    "TruthEvaluationStatus", "HorizonHemisphere", "HorizonComputationMethod",
    "SectComponentKind", "ConditionPolarity", "PlanetarySolarPhaseKind",
    "EssentialDignityKind", "AccidentalConditionKind",
    "SectStateKind", "SolarConditionKind", "SolarProximityBand",
    "ReceptionKind", "ReceptionBasis", "ReceptionMode",
    "PlanetaryConditionState",
    "EssentialDignityDoctrine", "HalbHayzDoctrine", "MercurySectModel",
    "EssentialDignityPolicy", "SolarConditionPolicy",
    "MutualReceptionPolicy", "SectHayzPolicy",
    "AccidentalDignityPolicy", "DignityComputationPolicy", "DignityHorizonFrame",
    "PlanetaryReception", "PlanetaryConditionProfile", "ChartConditionProfile",
    "ConditionNetworkNode", "ConditionNetworkEdge", "ConditionNetworkProfile",
    "EssentialDignityClassification", "AccidentalConditionClassification",
    "AccidentalDignityClassification", "SectClassification",
    "SolarConditionClassification", "ReceptionClassification",
    "EssentialDignityComponentTruth", "PlanetarySolarPhaseTruth",
    "SolarProximityTruth", "BesiegingDependencyCompletenessTruth",
    "BesiegingTruth", "MercuryPhaseTruth", "HorizonTruth",
    "SectComponentTruth", "EssentialDignityTruth", "AccidentalDignityCondition",
    "SolarConditionTruth", "MutualReceptionTruth",
    "SectTruth", "AccidentalDignityTruth",
    "PlanetaryDignity",
    "calculate_dignities", "calculate_receptions",
    "calculate_condition_profiles", "calculate_chart_condition_profile",
    "calculate_condition_network_profile",
    "DignitiesService",
    "sect_light", "is_day_chart", "almuten_figuris", "almuten_of_degree", "find_phasis",
    "halb_required_hemisphere", "is_in_hayz", "is_in_sect",
    "solar_proximity_truth", "planetary_solar_phase_truth", "besieging_truth",
    "mutual_receptions",
    # Lots
    "LotReferenceKind", "LotReversalKind", "LotArcPolicy",
    "LotDependencyRole", "LotEvaluationStatus",
    "LotConditionState", "LotConditionNetworkEdgeMode",
    "LotsReferenceFailureMode", "LotsDerivedReferencePolicy",
    "LotsExternalReferencePolicy", "LotsComputationPolicy",
    "LotReferenceTruth", "ArabicPartComputationTruth",
    "LotReferenceClassification", "ArabicPartClassification",
    "LotDependency", "LotDependencyCompletenessTruth",
    "LotAstrologicalConditionTruth", "LotNotEvaluable", "LotsEvaluation", "LotsHouseFrame",
    "LotConditionProfile", "LotChartConditionProfile",
    "LotConditionNetworkNode", "LotConditionNetworkEdge",
    "LotConditionNetworkProfile",
    "ArabicPart", "PartDefinition",
    "calculate_lots", "evaluate_lots",
    "calculate_lot_dependencies", "calculate_all_lot_dependencies",
    "calculate_lot_condition_profiles", "calculate_lot_chart_condition_profile",
    "calculate_lot_condition_network_profile",
    "ArabicPartsService", "list_parts",
    "HELLENISTIC_SUPPORTING_LOTS", "exaltation_lot_name",
    "select_supporting_hellenistic_lots",
    "TwelfthPartPosition", "twelfth_part_of",
    "HellenisticAdherenceTruth", "HellenisticAssembleCondition",
    "HellenisticPlanetOvercomingTruth", "HellenisticRayTruth",
    "HellenisticTestimonyTruth", "HellenisticTestimonyWitness",
    "assemble_hellenistic_condition",
    "HELLENISTIC_OVERLAY_CAVEATS", "HellenisticOverlayLabels",
    "CircumambulationPeriod", "CircumambulationResult",
    "CircumambulationStatus", "CircumambulationTimeKey", "circumambulate",
    "TransmissionEdge", "TransmissionEndpointKind", "TransmissionGraph",
    "TransmissionKind", "TransmissionStatus", "valens_transmission_graph",
    "HellenisticOfficeCandidate", "HellenisticOfficeHunt",
    "HellenisticOfficeStatus", "hunt_hellenistic_offices",
    # Unified Hellenistic profile
    "HELLENISTIC_CLASSICAL_PLANETS", "HELLENISTIC_PROFILE_LOTS",
    "HellenisticProfileStatus", "HellenisticProfileComponent",
    "HellenisticProfileExclusion", "HellenisticProfilePolicy",
    "HellenisticEssentialDignityComponentTruth",
    "HellenisticPlanetaryJoyTruth", "HellenisticPlanetProfile",
    "HellenisticAspectProfile", "HellenisticLotProfile",
    "HellenisticDecennialSnapshot", "HellenisticZodiacalReleasingSnapshot",
    "HellenisticObserverContext", "HellenisticProfileNotEvaluable",
    "HellenisticProfileProvenance", "HellenisticNamedTwelfthPart",
    "HellenisticProfileOverlays", "HellenisticRevivalPolicy",
    "HellenisticSignPerMonthProfection",
    "HellenisticChartProfile", "hellenistic_chart_profile",
    # Midpoints
    "Midpoint", "PlanetaryPicture", "MidpointWeight", "MidpointCluster",
    "MidpointsService", "CLASSIC_7", "MODERN_3", "MODERN_10", "EXTENDED",
    "calculate_midpoints", "midpoints_to_point",
    "to_dial", "to_dial_90", "to_dial_45", "to_dial_22_5",
    "dial_90_midpoints", "dial_45_midpoints", "dial_22_5_midpoints",
    "midpoint_tree",
    "antiscion", "contra_antiscion",
    "planetary_pictures", "midpoint_weighting",
    "UranianAxisTerm", "UranianDiscoveredAxis", "UranianFactor", "UranianLongitudeEvidence", "UranianPicture",
    "UranianPictureGroup", "UranianPictureProfile", "UranianSensitiveHit", "UranianSensitivePoint",
    "uranian_discover_axes", "uranian_picture_profile", "uranian_sensitive_point",
    "UranianSumDifferenceHit", "UranianSumDifferencePoint", "UranianSumDifferenceProfile",
    "uranian_sum_difference_profile",
    "UranianHouseAxis", "UranianHouseAxisMatch", "UranianHouseFrame", "UranianHousePicture",
    "UranianHousePlacement", "UranianHouseProfile", "UranianHouseReflection", "uranian_house_profile",
    "UranianActivationPass", "UranianActivationSearch", "UranianActivationWindow", "UranianForecastProfile",
    "UranianPersonalDailyHoroscope", "uranian_activation_search", "uranian_forecast_profile",
    "uranian_personal_daily_horoscope",
    "UranianEarthYearChart", "uranian_earth_year_chart",
    "UranianDeclinationFactor", "UranianDirectedDeclination", "UranianDeclinationContact",
    "UranianSolarArcDeclinationProfile", "UranianDeclinationArc", "UranianDeclinationArcSolutions",
    "uranian_solar_arc_declination_parallels", "uranian_declination_parallels_from_geometry",
    "uranian_solve_declination_arcs",
    "UranianDifferentiatedLayer", "UranianDifferentiatedChartProfile", "UranianBirthChart",
    "UranianComparisonRadix", "UranianComparisonContact", "UranianComparisonDirection",
    "UranianComparisonProfile", "uranian_differentiation_from_geometry",
    "uranian_differentiated_chart_profile", "uranian_comparison_from_geometry",
    "uranian_comparison_profile",
    "UranianDeclinationOperand", "UranianDeclinationValue", "UranianDeclinationExpression",
    "UranianDeclinationEquation", "UranianDeclinationEquationResult",
    "UranianDeclinationPictureProfile", "uranian_declination_picture_profile",
    "UranianEarthYearActivation", "UranianEarthYearReturn", "UranianEarthYearLocalReturns",
    "uranian_earth_year_activation_from_geometry", "uranian_earth_year_activation",
    "uranian_earth_year_local_returns",
    "UranianLongitudeExpression", "UranianLongitudeEquation", "UranianLongitudeEquationResult",
    "UranianEquationPass", "UranianEquationSearch", "uranian_evaluate_longitude_equation",
    "uranian_equation_search",
    "UranianDailyLunarChart", "UranianLunationPhase", "UranianLunationProfection",
    "UranianLunarProjection", "UranianLunarProjectionPoint", "UranianSynodicLunation",
    "uranian_daily_lunar_chart", "uranian_lunation_profection", "uranian_synodic_lunation",
    "UranianProgressiveYearChart", "UranianProgressiveYearMoment", "uranian_progressive_year_horoscope",
    "UranianRectificationOperand", "UranianRectificationEquation", "UranianRectificationContact",
    "UranianRectificationRow", "UranianRectificationCandidate", "UranianRectificationResult",
    "UranianRectificationSolarWitness", "UranianRectificationSolarEstimate",
    "uranian_birth_time_rectification", "uranian_rectification_solar_estimate",
    "activated_midpoints", "midpoint_clusters",
    # Antiscia
    "AntisciaAspect", "find_antiscia", "antiscia_to_point",
    # Fixed stars
    "StarPositionTruth", "StarPositionClassification",
    "StarRelation", "StarConditionState",
    "StarConditionProfile", "StarChartConditionProfile",
    "StarConditionNetworkNode", "StarConditionNetworkEdge",
    "StarConditionNetworkProfile",
    "FixedStarLookupPolicy", "FixedStarComputationPolicy",
    "DEFAULT_FIXED_STAR_POLICY",
    "StarPosition",
    "load_catalog", "star_at", "all_stars_at",
    "list_stars", "find_stars", "star_magnitude",
    "star_chart_condition_profile", "star_condition_network_profile",
    "StellarQuality",
    "UnifiedStarMergePolicy", "UnifiedStarComputationPolicy",
    "FixedStarTruth", "FixedStarClassification",
    "UnifiedStarRelation", "FixedStar",
    "stars_near", "stars_by_magnitude",
    "list_named_stars", "find_named_stars",
    # Mansions
    "ElectionalMansion", "MansionPosition", "MansionTradition",
    "AL_BIRUNI_MANSIONS", "AGRIPPA_MANSIONS", "MANSION_SPAN",
    "mansion_of", "mansion_of_sidereal",
    "all_mansions_at", "all_mansions_at_sidereal",
    "moon_mansion", "variant_nature", "variant_signification",
    # Nakshatras
    "NakshatraPosition", "nakshatra_of", "all_nakshatras_at",
    # Profections
    "LeapDayAnniversaryPolicy", "MonthlyProfectionIntervalPolicy",
    "ProfectionAmbiguousTimePolicy",
    "ProfectionChronologyMethod", "ProfectionIntervalBoundarySemantics",
    "ProfectionActivationStatus",
    "ProfectionActivationBodyTruth", "ProfectionActivationTruth",
    "MonthlyProfectionInterval", "ProfectionChronology", "ProfectionResult",
    "profection_activation_truth", "profection_chronology",
    "annual_profection", "monthly_profection", "profection_schedule",
    # Planetary hours
    "PlanetaryHourClassical", "PlanetaryHoursDay", "planetary_hours",
    # Longevity
    "HylegResult", "find_hyleg", "calculate_longevity",
    # Timelords — Firdaria
    "FIRDARIA_DIURNAL", "FIRDARIA_NOCTURNAL", "FIRDARIA_NOCTURNAL_BONATTI",
    "CHALDEAN_ORDER", "MINOR_YEARS",
    "FirdarSequenceKind", "TimelordEvaluationStatus",
    "DecennialSequenceKind", "DecennialTimeBasis",
    "DecennialSequenceBodyTruth", "DecennialSequenceAssemblyTruth",
    "ZRAngularityClass", "ZRFortuneAngularityTruth", "ZRStartShiftTruth",
    "FirdarYearPolicy", "DecennialPolicy", "ZRYearPolicy",
    "TimelordComputationPolicy", "DEFAULT_TIMELORD_POLICY",
    "FirdarPeriodTL", "DecennialPeriod", "ReleasingPeriod",
    "FirdarMajorGroup", "DecennialMajorGroup", "DecennialPeriodGroup", "ZRPeriodGroup",
    "FirdarConditionProfile", "DecennialConditionProfile", "ZRConditionProfile",
    "FirdarSequenceProfile", "DecennialSequenceProfile", "ZRSequenceProfile",
    "FirdarActivePair", "DecennialActivePair", "DecennialActivePath", "ZRLevelPair",
    "firdaria", "current_firdaria",
    "decennials", "decennial_sequence_truth", "current_decennials",
    "zodiacal_releasing", "zr_fortune_angularity_truth", "zr_peak_grade",
    "ZRPeakGrade", "current_releasing", "zr_start_shift_truth",
    "group_firdaria", "group_decennials", "group_releasing",
    "firdar_condition_profile", "decennial_condition_profile", "zr_condition_profile",
    "firdar_sequence_profile", "decennial_sequence_profile", "zr_sequence_profile",
    "firdar_active_pair", "decennial_active_pair", "decennial_active_path", "zr_level_pair",
    "validate_firdaria_output", "validate_decennials_output", "validate_releasing_output",
    # Vimshottari Dasha
    "VIMSHOTTARI_YEARS", "VIMSHOTTARI_SEQUENCE", "VIMSHOTTARI_TOTAL",
    "VIMSHOTTARI_YEAR_BASIS", "VIMSHOTTARI_LEVEL_NAMES",
    "DashaLordType",
    "VimshottariYearPolicy", "VimshottariAyanamsaPolicy",
    "VimshottariComputationPolicy", "DEFAULT_VIMSHOTTARI_POLICY",
    "DashaPeriod", "DashaActiveLine",
    "DashaConditionProfile", "DashaSequenceProfile",
    "DashaLordPair",
    "vimshottari", "current_dasha", "dasha_balance",
    "dasha_active_line",
    "dasha_condition_profile", "dasha_sequence_profile", "dasha_lord_pair",
    "validate_vimshottari_output",
    # Varga
    "VargaPoint", "calculate_varga",
    "navamsa", "saptamsa", "dashamansa", "dwadashamsa", "trimshamsa",
    # Cycles
    "SynodicPhase", "GreatMutationElement", "PlanetaryAgeName",
    "ReturnEvent", "ReturnSeries",
    "return_series", "half_return_series", "lifetime_returns",
    "SynodicCyclePosition", "synodic_cycle_position",
    "GreatConjunction", "GreatConjunctionSeries", "MutationPeriod",
    "great_conjunctions", "mutation_period_at",
    "PlanetaryAgePeriod", "PlanetaryAgeProfile",
    "planetary_age_at", "planetary_age_profile",
    # Huber
    "HouseZone", "PHI", "PHI_COMPLEMENT", "CYCLE_YEARS", "YEARS_PER_HOUSE",
    "HouseZoneProfile", "AgePointPosition", "DynamicIntensity",
    "PlanetIntensityScore", "ChartIntensityProfile",
    "house_zones", "age_point", "age_point_contacts",
    "dynamic_intensity", "intensity_at", "chart_intensity_profile",
    "HuberChart", "HuberChartPosition", "huber_house_chart", "huber_moon_node_chart",
    "HuberClickContact", "HuberClickHoroscope", "HuberClickMode", "huber_click_horoscope",
    "HuberIntegrationChart", "huber_integration_chart",
    "HuberFamilyModel", "HuberFamilyPlacement", "HuberFamilyRelationship", "huber_family_model",
    "HuberCountingContribution", "HuberCountingTotals", "HuberDynamicCounting",
    "HuberDynamicQuadrants", "HuberQuadrant", "HuberQuadrantPosition",
    "huber_dynamic_counting", "huber_dynamic_quadrants",
    "LifeClockEvent", "LifeClockResult", "huber_lifeclock", "huber_nodal_age_point", "huber_temperament_age_point",
]

__all__ = list(_essentials_all) + _CLASSICAL_OWN

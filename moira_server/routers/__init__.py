"""Route modules for the Moira REST access surface."""

from .ashtakavarga import router as ashtakavarga_router
from .alternate_dashas import router as alternate_dashas_router
from .kalachakra import router as kalachakra_router
from .antiscia import router as antiscia_router
from .astrocartography import router as astrocartography_router
from .astrodynes import router as astrodynes_router
from .batch import router as batch_router
from .chart import router as chart_router
from .chart_wheel import router as chart_wheel_router
from .coordinates import router as coordinates_router
from .dasha import router as dasha_router
from .decans import decanates_router
from .deep_sky import router as deep_sky_router
from .dignities import router as dignities_router
from .derived_points import router as derived_points_router
from .hypothetical import router as hypothetical_router
from .draconic import router as draconic_router
from .egyptian_bounds import router as egyptian_bounds_router
from .electional import router as electional_router
from .frame_positions import router as frame_positions_router
from .forecasting import router as forecasting_router
from .generic_phenomena import router as generic_phenomena_router
from .geodetic import router as geodetic_router
from .galactic import router as galactic_router
from .galactic_houses import router as galactic_houses_router
from .gauquelin import router as gauquelin_router
from .gochara import router as gochara_router
from .harmograms import router as harmograms_router
from .harmonics import router as harmonics_router
from .hellenistic_aspects import router as hellenistic_aspects_router
from .hellenistic_atoms import router as hellenistic_atoms_router
from .hellenistic_profile import router as hellenistic_profile_router
from .hellenistic_systems import router as hellenistic_systems_router
from .horary import router as horary_router
from .mundane import router as mundane_router
from .health import router as health_router
from .time import router as time_router
from .huber import router as huber_router
from .jaimini import router as jaimini_router
from .local_space import router as local_space_router
from .locations import router as locations_router
from .lord_of_the_orb import router as lord_of_the_orb_router
from .lord_of_the_turn import router as lord_of_the_turn_router
from .lots import router as lots_router
from .manazil import router as manazil_router
from .meta import router as meta_router
from .muhurta import router as muhurta_router
from .sade_sati import router as sade_sati_router
from .yogas import router as yogas_router
from .vedic_extended import (
    special_lagnas_router,
    upagrahas_router,
    avasthas_router,
    jaimini_extended_router,
)
from .nodes import router as nodes_router
from .nine_parts import router as nine_parts_router
from .almuten import router as almuten_router
from .hyleg import router as hyleg_router
from .panchanga import router as panchanga_router
from .pancha_pakshi import router as pancha_pakshi_router
from .orbits import router as orbits_router
from .phase import router as phase_router
from .planetary_moons import router as planetary_moons_router
from .observer import router as observer_router
from .phenomena import router as phenomena_router
from .eclipse_diagnostics import router as eclipse_diagnostics_router
from .eclipse_evidence import router as eclipse_evidence_router
from .paran_packet import router as paran_packet_router
from .planetary_hours import router as planetary_hours_router
from .pipeline import router as pipeline_router
from .positions import router as positions_router
from .progressions import router as progressions_router
from .relationship import router as relationship_router
from .rectification import router as rectification_router
from .stelliums import router as stelliums_router
from .returns import router as returns_router
from .shadbala import router as shadbala_router
from .sidereal import router as sidereal_router
from .timelords import router as timelords_router
from .triplicity import router as triplicity_router
from .transits import router as transits_router
from .out_of_bounds import router as out_of_bounds_router
from .uranian import router as uranian_router
from .vedic_dignities import router as vedic_dignities_router
from .vedic_profile import router as vedic_profile_router
from .varga import router as varga_router
from .asteroids import router as asteroids_router
from .asteroids import identity_router as small_body_identity_router
from .comets import router as comets_router
from .stars import router as stars_router
from .sothic import router as sothic_router
from .primary_directions import router as primary_directions_router
from .varshaphal import router as varshaphal_router
from .visibility import router as visibility_router
from .western_profile import router as western_profile_router
from .western_electional import router as western_electional_router

__all__ = [
    "derived_points_router",
    "hypothetical_router",
    "kalachakra_router",
    "ashtakavarga_router",
    "alternate_dashas_router",
    "antiscia_router",
    "astrocartography_router",
    "astrodynes_router",
    "asteroids_router",
    "small_body_identity_router",
    "comets_router",
    "stars_router",
    "sothic_router",
    "batch_router",
    "chart_router",
    "chart_wheel_router",
    "coordinates_router",
    "dasha_router",
    "decanates_router",
    "deep_sky_router",
    "dignities_router",
    "draconic_router",
    "egyptian_bounds_router",
    "electional_router",
    "frame_positions_router",
    "forecasting_router",
    "generic_phenomena_router",
    "geodetic_router",
    "galactic_router",
    "galactic_houses_router",
    "gauquelin_router",
    "gochara_router",
    "harmograms_router",
    "harmonics_router",
    "hellenistic_aspects_router",
    "hellenistic_atoms_router",
    "hellenistic_profile_router",
    "hellenistic_systems_router",
    "horary_router",
    "mundane_router",
    "health_router",
    "time_router",
    "huber_router",
    "jaimini_router",
    "local_space_router",
    "locations_router",
    "lord_of_the_orb_router",
    "lord_of_the_turn_router",
    "lots_router",
    "manazil_router",
    "meta_router",
    "muhurta_router",
    "sade_sati_router",
    "yogas_router",
    "special_lagnas_router",
    "upagrahas_router",
    "avasthas_router",
    "jaimini_extended_router",
    "nodes_router",
    "nine_parts_router",
    "almuten_router",
    "hyleg_router",
    "orbits_router",
    "panchanga_router",
    "pancha_pakshi_router",
    "phase_router",
    "planetary_moons_router",
    "observer_router",
    "phenomena_router",
    "eclipse_diagnostics_router",
    "eclipse_evidence_router",
    "paran_packet_router",
    "planetary_hours_router",
    "pipeline_router",
    "positions_router",
    "primary_directions_router",
    "progressions_router",
    "relationship_router",
    "stelliums_router",
    "returns_router",
    "rectification_router",
    "shadbala_router",
    "sidereal_router",
    "timelords_router",
    "triplicity_router",
    "transits_router",
    "out_of_bounds_router",
    "uranian_router",
    "vedic_dignities_router",
    "vedic_profile_router",
    "varga_router",
    "varshaphal_router",
    "visibility_router",
    "western_profile_router",
    "western_electional_router",
]

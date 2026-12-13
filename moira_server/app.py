"""FastAPI application factory for the Moira REST access surface."""

from __future__ import annotations

from contextlib import asynccontextmanager
import logging
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request

from .cache import (
    ChartLRUCache,
    EXPENSIVE_RESPONSE_CACHE_MAX_SIZE,
    ResponseLRUCache,
)
from .config import ServerConfig
from .routers.locational_geometry import router as locational_geometry_router
from .routers.natal_discovery import router as natal_discovery_router
from .routers.prashna import router as prashna_router
from .routers.varshaphal import tithi_pravesha_router
from .routers.vedic_matching import kp_router, kuta_router
from .errors import register_exception_handlers
from .lifecycle import StartupReadiness, create_engine, prewarm_engine
from .openapi import OPENAPI_TAGS, install_openapi_discovery
from .routers import (
    ashtakavarga_router,
    alternate_dashas_router,
    antiscia_router,
    astrocartography_router,
    astrodynes_router,
    asteroids_router,
    small_body_identity_router,
    comets_router,
    batch_router,
    chart_router,
    chart_wheel_router,
    coordinates_router,
    dasha_router,
    decanates_router,
    deep_sky_router,
    dignities_router,
    draconic_router,
    egyptian_bounds_router,
    electional_router,
    frame_positions_router,
    forecasting_router,
    generic_phenomena_router,
    galactic_router,
    galactic_houses_router,
    gauquelin_router,
    gochara_router,
    harmograms_router,
    geodetic_router,
    harmonics_router,
    hellenistic_aspects_router,
    hellenistic_atoms_router,
    hellenistic_profile_router,
    hellenistic_systems_router,
    horary_router,
    mundane_router,
    health_router,
    time_router,
    huber_router,
    jaimini_router,
    local_space_router,
    locations_router,
    lord_of_the_orb_router,
    lord_of_the_turn_router,
    lots_router,
    manazil_router,
    meta_router,
    muhurta_router,
    sade_sati_router,
    yogas_router,
    special_lagnas_router,
    upagrahas_router,
    avasthas_router,
    jaimini_extended_router,
    kalachakra_router,
    nodes_router,
    derived_points_router,
    hypothetical_router,
    nine_parts_router,
    almuten_router,
    hyleg_router,
    orbits_router,
    panchanga_router,
    pancha_pakshi_router,
    phase_router,
    planetary_moons_router,
    phenomena_router,
    observer_router,
    eclipse_diagnostics_router,
    eclipse_evidence_router,
    paran_packet_router,
    planetary_hours_router,
    pipeline_router,
    positions_router,
    primary_directions_router,
    progressions_router,
    relationship_router,
    rectification_router,
    stelliums_router,
    returns_router,
    shadbala_router,
    sidereal_router,
    stars_router,
    sothic_router,
    timelords_router,
    triplicity_router,
    transits_router,
    out_of_bounds_router,
    uranian_router,
    varshaphal_router,
    varga_router,
    vedic_dignities_router,
    vedic_profile_router,
    visibility_router,
    western_electional_router,
    western_profile_router,
)


logger = logging.getLogger(__name__)


@asynccontextmanager
async def _lifespan(app: FastAPI):
    config = app.state.server_config
    startup_readiness = StartupReadiness(prewarm_enabled=config.prewarm_enabled)
    app.state.startup_readiness = startup_readiness
    app.state.engine = create_engine(config)
    app.state.chart_cache = ChartLRUCache(maxsize=512)
    app.state.expensive_response_cache = ResponseLRUCache(
        maxsize=EXPENSIVE_RESPONSE_CACHE_MAX_SIZE
    )

    if not config.prewarm_enabled or not app.state.engine.is_kernel_available():
        startup_readiness.complete_without_prewarm()
    else:
        started = perf_counter()
        try:
            duration_seconds = prewarm_engine(app.state.engine)
        except Exception as exc:
            duration_seconds = perf_counter() - started
            startup_readiness.fail_prewarm(exc, duration_seconds)
            logger.exception(
                "Moira server prewarm failed after %.3f seconds; readiness remains closed",
                duration_seconds,
            )
        else:
            startup_readiness.complete_prewarm(duration_seconds)
            logger.info(
                "Moira server prewarm completed in %.3f seconds",
                duration_seconds,
            )
    yield


def create_app(config: ServerConfig | None = None) -> FastAPI:
    """Create the phase-1 Moira server application."""

    resolved = config if config is not None else ServerConfig.from_env()
    docs_url = "/docs" if resolved.docs_enabled else None
    redoc_url = "/redoc" if resolved.docs_enabled else None
    openapi_url = "/openapi.json" if resolved.docs_enabled else None

    app = FastAPI(
        title="Moira Server",
        version="0.1.0",
        docs_url=docs_url,
        redoc_url=redoc_url,
        openapi_url=openapi_url,
        openapi_tags=OPENAPI_TAGS,
        lifespan=_lifespan,
    )
    app.state.server_config = resolved

    @app.middleware("http")
    async def add_request_id(request: Request, call_next):
        request.state.request_id = str(uuid4())
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(time_router)
    app.include_router(meta_router)
    app.include_router(chart_router)
    app.include_router(western_profile_router)  # Western profile bundle composition surface
    app.include_router(vedic_profile_router)  # Vedic profile bundle composition surface
    app.include_router(chart_wheel_router)  # Website-only chart-wheel drawing primitives
    app.include_router(positions_router)
    app.include_router(frame_positions_router)  # Frame-specific position products
    app.include_router(forecasting_router)  # Bounded relationship and locational composition
    app.include_router(transits_router)
    app.include_router(out_of_bounds_router)  # Out-of-bounds declination excursions
    app.include_router(returns_router)
    app.include_router(rectification_router)
    app.include_router(batch_router)
    app.include_router(visibility_router)
    app.include_router(phenomena_router)
    app.include_router(observer_router)
    app.include_router(eclipse_diagnostics_router)
    app.include_router(eclipse_evidence_router)
    app.include_router(paran_packet_router)  # Website-only paran/star composition packet
    app.include_router(generic_phenomena_router)  # P-GAP-04 generic phenomena and solar-condition surfaces
    app.include_router(dasha_router)
    app.include_router(progressions_router)
    app.include_router(relationship_router)
    app.include_router(natal_discovery_router)
    app.include_router(stelliums_router)
    app.include_router(hellenistic_aspects_router)  # Whole-sign direction and overcoming truth
    app.include_router(hellenistic_atoms_router)  # Twelfth-parts and assemble-condition
    app.include_router(hellenistic_systems_router)  # Circumambulations, transmissions, offices
    app.include_router(hellenistic_profile_router)  # Unified non-interpretive Hellenistic profile
    app.include_router(horary_router)  # Source-bounded Lilly evidence without judgement
    app.include_router(mundane_router)  # Neutral global-event and local-chart evidence
    app.include_router(timelords_router)
    app.include_router(varshaphal_router)
    app.include_router(primary_directions_router)
    app.include_router(panchanga_router)    # Phase-9 Panchanga doctrine surface
    app.include_router(pancha_pakshi_router)  # Named source-scoped Pancha Pakshi profiles
    app.include_router(shadbala_router)     # Phase-9 Shadbala doctrine surface
    app.include_router(jaimini_router)      # Phase-9 Jaimini doctrine surface
    app.include_router(dignities_router)    # Phase-9 Classical Dignities doctrine surface
    app.include_router(astrodynes_router)   # Church of Light natal/progressed Astrodynes surface
    app.include_router(lots_router)         # Phase-9 Classical Lots doctrine surface
    app.include_router(triplicity_router)   # Phase-9 Triplicity doctrine surface
    app.include_router(egyptian_bounds_router)  # Phase-9 Egyptian Bounds doctrine surface
    app.include_router(vedic_dignities_router)  # Phase-9 Vedic Dignities doctrine surface
    app.include_router(ashtakavarga_router)  # Phase-9 Ashtakavarga doctrine surface
    app.include_router(alternate_dashas_router)  # Phase-9 alternate dasha systems
    app.include_router(varga_router)  # Phase-9 Varga divisional chart surface
    app.include_router(decanates_router)  # Phase-9 decanate doctrine surface
    app.include_router(astrocartography_router)  # Phase-10 bounded spatial line/point surface
    app.include_router(locational_geometry_router)
    app.include_router(coordinates_router)
    app.include_router(local_space_router)  # Phase-10 observer-local horizon surface
    app.include_router(geodetic_router)  # Phase-10 geodetic zodiac mapping surface
    app.include_router(galactic_router)  # Phase-10 galactic coordinate-frame surface
    app.include_router(galactic_houses_router)  # Phase-10 Galactic Porphyry house surface
    app.include_router(gauquelin_router)  # Phase-10 Gauquelin sector surface
    app.include_router(locations_router)   # City/timezone lookup for chart calculator
    app.include_router(asteroids_router)   # Fast small-body surfaces (website integration)
    app.include_router(small_body_identity_router)
    app.include_router(comets_router)      # Symmetric fast comet surfaces
    app.include_router(stars_router)       # Fixed stars for the website / Manus AI
    app.include_router(sothic_router)      # Bounded Sirius/Egyptian-calendar outcomes
    app.include_router(deep_sky_router)    # Offline non-Solar-System coordinate anchors
    app.include_router(manazil_router)      # Phase-11 Arabic lunar mansion catalog/doctrine surface
    app.include_router(muhurta_router)      # P-GAP-02 Vedic Muhurta instant classification/score surface
    app.include_router(gochara_router)     # Supplied and reader-bound dated Gochara snapshots
    app.include_router(sade_sati_router)   # Vedic Phase-2: Sade Sati status + kernel-timed windows
    app.include_router(yogas_router)        # Vedic Phase-2 flagship: yoga engine (proof-object evaluation)
    app.include_router(special_lagnas_router)
    app.include_router(prashna_router)
    app.include_router(kuta_router)
    app.include_router(kp_router)
    app.include_router(tithi_pravesha_router)
    app.include_router(upagrahas_router)    # Vedic Phase-2: Gulika/Mandi kalavelas + Sun-derived upagrahas
    app.include_router(avasthas_router)     # Vedic Phase-2: planetary states (BPHS Ch. 45)
    app.include_router(jaimini_extended_router)  # Vedic Phase-2: arudhas, argala, karakamsa, Chara Dasha
    app.include_router(kalachakra_router)  # VED-014 named source profile and bounded period transport
    app.include_router(nodes_router)        # Phase-11 planetary and small-body orbital node surface
    app.include_router(derived_points_router)
    app.include_router(hypothetical_router)
    app.include_router(orbits_router)       # P-GAP-03 heliocentric osculating elements and distance extrema
    app.include_router(uranian_router)      # Phase-12 Uranian/Hamburg School hypothetical-body surface
    app.include_router(harmonics_router)    # Phase-12 direct harmonic projection surface
    app.include_router(phase_router)        # Phase-12 phase, elongation, and photometry surface
    app.include_router(planetary_moons_router)
    app.include_router(sidereal_router)     # P-GAP-05 sidereal and Nakshatra utility primitives
    app.include_router(harmograms_router)    # P-GAP-06 bounded harmogram vector/intensity/trace surface
    app.include_router(antiscia_router)      # Phase-12 ordinary antiscia reflection/contact surface
    app.include_router(draconic_router)      # Node-anchored draconic longitude-frame surface
    app.include_router(nine_parts_router)    # Phase-12 Nine Parts (Paulus ch. 23 Hermetic lots) surface
    app.include_router(almuten_router)       # Almuten of a degree / almuten figuris (caller-supplied)
    app.include_router(hyleg_router)         # Hyleg per Lilly 1647 luminary step (caller-supplied)
    app.include_router(planetary_hours_router)  # Phase-12 sunrise-based planetary-hours surface
    app.include_router(huber_router)  # Phase-12 direct Huber house-frame surface
    app.include_router(lord_of_the_orb_router)  # Phase-12 caller-seeded Lord of the Orb surface
    app.include_router(lord_of_the_turn_router)  # Phase-12 caller-supplied Lord of the Turn surface
    app.include_router(electional_router)  # Phase-13 bounded electional scan-witness surface
    app.include_router(western_electional_router)  # Bounded Western Moon profiles and rooted context
    app.include_router(pipeline_router)    # Reduction pipeline breakdown for planet positions
    install_openapi_discovery(app)
    return app

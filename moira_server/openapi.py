"""OpenAPI discovery metadata for the Moira REST access surface."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi


OPENAPI_FAMILY_ORDER: tuple[str, ...] = (
    "operational",
    "core",
    "profile-bundles",
    "predictive",
    "relationship",
    "classical-vedic",
    "spatial",
    "phenomena",
    "catalogs",
    "website",
    "other",
)

FAMILY_LABELS: dict[str, str] = {
    "operational": "Operational and Discovery",
    "core": "Core Chart and Position Truth",
    "profile-bundles": "Profile Bundles",
    "predictive": "Predictive Timing",
    "relationship": "Relationship and Pattern Analysis",
    "classical-vedic": "Classical and Vedic Doctrine",
    "spatial": "Spatial and Local Frames",
    "phenomena": "Phenomena and Visibility",
    "catalogs": "Bodies and Catalogs",
    "website": "Website and Batch Support",
    "other": "Other",
}

_TAG_DEFINITIONS: tuple[dict[str, str], ...] = (

    {
        "name": "meta",
        "x-displayName": "Meta",
        "description": "Operational readiness, version, kernel status, and REST route discovery.",
        "x-family": "operational",
    },
    {
        "name": "chart",
        "x-displayName": "Charts and Houses",
        "description": "Core chart construction, reductions, house cusps, and house fallback truth.",
        "x-family": "core",
    },
    {
        "name": "positions",
        "x-displayName": "Positions",
        "description": "Canonical body position and reduction surfaces.",
        "x-family": "core",
    },
    {
        "name": "time",
        "x-displayName": "Time Scales",
        "description": "Canonical civil and Julian time conversion and Delta-T source diagnostics.",
        "x-family": "core",
    },
    {
        "name": "positions-frame",
        "x-displayName": "Frame Positions",
        "description": "Frame-specific heliocentric, planetocentric, barycentric, and light-time products.",
        "x-family": "core",
    },
    {
        "name": "western-profile",
        "x-displayName": "Western Profile Bundles",
        "description": "Composed Western chart profile bundles for frontend and workspace callers.",
        "x-family": "profile-bundles",
    },
    {
        "name": "hellenistic-profile",
        "x-displayName": "Hellenistic Profile",
        "description": "Score-free composition of admitted Hellenistic atomic receipts with explicit exclusions.",
        "x-family": "profile-bundles",
    },
    {
        "name": "vedic-profile",
        "x-displayName": "Vedic Profile Bundles",
        "description": "Composed Vedic chart profile bundles for frontend and workspace callers.",
        "x-family": "profile-bundles",
    },
    {
        "name": "dasha",
        "x-displayName": "Vimshottari Dasha",
        "description": "Vimshottari sequence, balance, active period, and profile surfaces.",
        "x-family": "predictive",
    },
    {
        "name": "alternate-dashas",
        "x-displayName": "Alternate Dashas",
        "description": "Ashtottari and Yogini dasha sequence, profile, and chart-backed surfaces.",
        "x-family": "predictive",
    },
    {
        "name": "kalachakra-dasha",
        "x-displayName": "Kalachakra Dasha",
        "description": "Named Santhanam/BPHS profile, exact source years, explicit clocks and bounded active periods.",
        "x-family": "predictive",
    },
    {
        "name": "predictive",
        "x-displayName": "Transits and Returns",
        "description": "Transit, ingress, lunar phase, and planetary return surfaces.",
        "x-family": "predictive",
    },
    {
        "name": "progressions",
        "x-displayName": "Progressions",
        "description": "Progressed charts, reductions, house frames, arcs, and condition profiles.",
        "x-family": "predictive",
    },
    {
        "name": "primary-directions",
        "x-displayName": "Primary Directions",
        "description": "Primary direction keys, arcs, directed charts, and house-context products.",
        "x-family": "predictive",
    },
    {
        "name": "timelords",
        "x-displayName": "Time Lords",
        "description": "Profections, Firdaria, Decennials, and Zodiacal Releasing time-lord surfaces.",
        "x-family": "predictive",
    },
    {
        "name": "tithi-pravesha",
        "x-displayName": "Tithi Pravesha",
        "description": "Annual Sun–Moon returns with natal lunation evidence and explicit unresolved candidates.",
        "x-family": "predictive",
    },
    {
        "name": "varshaphal",
        "x-displayName": "Varshaphal",
        "description": "Annual chart, Mudda, Tasira, topic, window, and year-summary surfaces.",
        "x-family": "predictive",
    },
    {
        "name": "electional",
        "x-displayName": "Electional Scans",
        "description": "Bounded scan witnesses and server-defined electional predicate profiles.",
        "x-family": "predictive",
    },
    {
        "name": "mundane",
        "x-displayName": "Mundane Event Charts",
        "description": "Revalidated global-event receipts, explicit selections, and strict local chart projections without prediction or judgement.",
        "x-family": "predictive",
    },
    {
        "name": "relationship",
        "x-displayName": "Relationship",
        "description": "Synastry, composite, Davison, chart-shape, pattern, and midpoint surfaces.",
        "x-family": "relationship",
    },
    {
        "name": "natal-discovery",
        "x-displayName": "Natal Discovery",
        "description": "Selected traditional dispositors, Jones ten-planet shape evidence, and source-verified natal lunar context.",
        "x-family": "relationship",
    },
    {
        "name": "stelliums",
        "x-displayName": "Planet-first Stelliums",
        "description": "Independent sign, house and total-span concentration evidence from supplied snapshots; Strict four or Broad three planets, with non-counting associated factors.",
        "x-family": "relationship",
    },
    {
        "name": "antiscia",
        "x-displayName": "Antiscia",
        "description": "Ordinary antiscia reflections and contact searches.",
        "x-family": "relationship",
    },
    {
        "name": "hellenistic-aspects",
        "x-displayName": "Hellenistic Whole-Sign Aspects",
        "description": "Whole-sign Ptolemaic aspects, sinister/dexter direction, and overcoming relations.",
        "x-family": "relationship",
    },
    {
        "name": "hellenistic-atoms",
        "x-displayName": "Hellenistic Atoms",
        "description": "Natal twelfth-parts and score-free assemble-condition receipts outside the frozen profile contract.",
        "x-family": "classical-vedic",
    },
    {
        "name": "hellenistic-systems",
        "x-displayName": "Hellenistic Systems",
        "description": "Circumambulations through Egyptian bounds, from-to transmissions, and fail-closed office candidates.",
        "x-family": "classical-vedic",
    },
    {
        "name": "draconic",
        "x-displayName": "Draconic",
        "description": "Node-anchored draconic longitude rotations and chart materialization.",
        "x-family": "relationship",
    },
    {
        "name": "harmonics",
        "x-displayName": "Harmonics",
        "description": "Direct harmonic projections, age charts, conjunctions, aspects, sweeps, and fingerprints.",
        "x-family": "relationship",
    },
    {
        "name": "harmograms",
        "x-displayName": "Harmograms",
        "description": "Harmogram vectors, spectra, projections, and trace products.",
        "x-family": "relationship",
    },
    {
        "name": "huber",
        "x-displayName": "Huber",
        "description": "Huber charts, LifeClock and Age Points, relationship methods, and Seven Rays.",
        "x-family": "relationship",
    },
    {
        "name": "lord-of-the-orb",
        "x-displayName": "Lord of the Orb",
        "description": "Caller-seeded Lord of the Orb profile surfaces.",
        "x-family": "relationship",
    },
    {
        "name": "lord-of-the-turn",
        "x-displayName": "Lord of the Turn",
        "description": "Caller-supplied Lord of the Turn profile surface.",
        "x-family": "relationship",
    },
    {
        "name": "nine-parts",
        "x-displayName": "Nine Parts",
        "description": (
            "Seven Hermetic lots of Paulus Alexandrinus ch. 23; unsourced "
            "Sword and Node lots only on explicit opt-in."
        ),
        "x-family": "relationship",
    },
    {
        "name": "almuten",
        "x-displayName": "Almuten",
        "description": "Caller-supplied almuten of a degree and almuten figuris; Lilly 1647 by default, the pre-6.9.9 count by name.",
        "x-family": "relationship",
    },
    {
        "name": "hyleg",
        "x-displayName": "Hyleg",
        "description": "Caller-supplied hyleg (luminaries, dominion step, Ascendant or Part of Fortune) and alcocoden per Lilly 1647; named not_evaluable reasons where an input or tie leaves it open.",
        "x-family": "relationship",
    },
    {
        "name": "panchanga",
        "x-displayName": "Panchanga",
        "description": "Panchanga direct, chart-backed, sunrise-owned daily almanac, lunar-month context, Nakshatra, and profile surfaces.",
        "x-family": "classical-vedic",
    },
    {
        "name": "pancha-pakshi",
        "x-displayName": "Pancha Pakshi",
        "description": "Named source-scoped aksara, nominal schedule, and directed-relation products.",
        "x-family": "classical-vedic",
    },
    {
        "name": "shadbala",
        "x-displayName": "Shadbala",
        "description": "Shadbala result, profile, network, condition, and Bhava Bala (house strength) surfaces.",
        "x-family": "classical-vedic",
    },
    {
        "name": "jaimini",
        "x-displayName": "Jaimini",
        "description": "Jaimini karaka, arudha, rashi dasha, aspect, and profile surfaces.",
        "x-family": "classical-vedic",
    },
    {
        "name": "dignities",
        "x-displayName": "Dignities",
        "description": "Essential dignity, reception, condition, profile, and network surfaces.",
        "x-family": "classical-vedic",
    },
    {
        "name": "horary",
        "x-displayName": "Horary Evidence",
        "description": "Source-bounded Lilly 1647 question evidence with explicit inputs and no judgement, score, or advice.",
        "x-family": "classical-vedic",
    },
    {
        "name": "astrodynes",
        "x-displayName": "Astrodynes",
        "description": "Church of Light natal Astrodyne doctrine, explicit-geometry, and chart-backed surfaces.",
        "x-family": "classical-vedic",
    },
    {
        "name": "lots",
        "x-displayName": "Lots",
        "description": "Classical lot catalog, chart, dependency, condition, profile, and network surfaces.",
        "x-family": "classical-vedic",
    },
    {
        "name": "triplicity",
        "x-displayName": "Triplicity",
        "description": "Triplicity table, assignment, and score surfaces.",
        "x-family": "classical-vedic",
    },
    {
        "name": "egyptian-bounds",
        "x-displayName": "Egyptian Bounds",
        "description": "Egyptian bound table, classification, relation, condition, aggregate, and network surfaces.",
        "x-family": "classical-vedic",
    },
    {
        "name": "vedic-dignities",
        "x-displayName": "Vedic Dignities",
        "description": "Vedic dignity, relationship, condition, and chart-backed profile surfaces.",
        "x-family": "classical-vedic",
    },
    {
        "name": "ashtakavarga",
        "x-displayName": "Ashtakavarga",
        "description": "Ashtakavarga result, profile, sign strength, and transit-strength surfaces.",
        "x-family": "classical-vedic",
    },
    {
        "name": "varga",
        "x-displayName": "Varga",
        "description": "Generic, named, batch, and chart-backed divisional chart surfaces.",
        "x-family": "classical-vedic",
    },
    {
        "name": "decanates",
        "x-displayName": "Decanates",
        "description": "Decanate table, lookup, classification, condition, aggregate, and network surfaces.",
        "x-family": "classical-vedic",
    },
    {
        "name": "manazil",
        "x-displayName": "Manazil",
        "description": "Arabic lunar mansion catalog, position, bulk, and tradition lookup surfaces.",
        "x-family": "classical-vedic",
    },
    {
        "name": "gochara",
        "x-displayName": "Gochara Phala",
        "description": "Source-bound supplied and date-derived sidereal snapshots, epoch/frame and raw natal BAV evidence, Vedha profiles and doctrine admission catalogue.",
        "x-family": "classical-vedic",
    },
    {
        "name": "muhurta",
        "x-displayName": "Muhurta",
        "description": "Vedic Muhurta direct, chart-backed and natal-personalized scores, plus bounded sampled search with explicit JD-weekday Vara and threshold evidence.",
        "x-family": "classical-vedic",
    },
    {
        "name": "kuta",
        "x-displayName": "Kuta Matching",
        "description": "Source-specific sidereal Moon matching profiles and factor results.",
        "x-family": "classical-vedic",
    },
    {
        "name": "kp",
        "x-displayName": "Krishnamurti Paddhati",
        "description": "Krishnamurti stellar chains and Placidus chart composition.",
        "x-family": "classical-vedic",
    },
    {
        "name": "prashna",
        "x-displayName": "Prashna",
        "description": "Raman's Prasna Marga sphutas with supplied longitudes or reader-bound question chart evidence.",
        "x-family": "classical-vedic",
    },
    {
        "name": "upagrahas",
        "x-displayName": "Upagrahas",
        "description": "Gulika/Mandi and the kalavelas (BPHS 3.66-70, lineage variants as policy) plus the Sun-derived upagrahas (BPHS 3.61-64 with the verse-stated self-check).",
        "x-family": "classical-vedic",
    },
    {
        "name": "avasthas",
        "x-displayName": "Avasthas",
        "description": "Planetary states (BPHS Ch. 45): Baladi, Jagradadi, source-parameterized Deeptadi, and the six Lajjitadi flags with evidence.",
        "x-family": "classical-vedic",
    },
    {
        "name": "yogas",
        "x-displayName": "Yogas",
        "description": "Classical yoga engine: Pancha Mahapurusha, Chandra, Surya, 32 Nabhasa, Raja, and Dhana families — every yoga a proof object with conditions, bhanga, citations, and precedence.",
        "x-family": "classical-vedic",
    },
    {
        "name": "sade-sati",
        "x-displayName": "Sade Sati",
        "description": "Sade Sati status and kernel-timed phase windows (Saturn vs. natal Moon), with Ashtama and Kantaka Shani flags.",
        "x-family": "classical-vedic",
    },
    {
        "name": "sidereal",
        "x-displayName": "Sidereal Utilities",
        "description": "Ayanamsa, sidereal conversion, and Nakshatra utility surfaces.",
        "x-family": "classical-vedic",
    },
    {
        "name": "astrocartography",
        "x-displayName": "Astrocartography",
        "description": "Astrocartography lines, chart-backed lines, subplanetary, and rendering surfaces.",
        "x-family": "spatial",
    },
    {
        "name": "local-space",
        "x-displayName": "Local Space",
        "description": "Observer-local horizon and chart-backed local-space position surfaces.",
        "x-family": "spatial",
    },
    {
        "name": "coordinates",
        "x-displayName": "Coordinates",
        "description": "Supplied ecliptic, equatorial, and inverse horizontal transforms.",
        "x-family": "spatial",
    },
    {
        "name": "geodetic",
        "x-displayName": "Geodetic",
        "description": "Geodetic zodiac, planet equivalents, chart positions, and profile surfaces.",
        "x-family": "spatial",
    },
    {
        "name": "galactic",
        "x-displayName": "Galactic",
        "description": "Galactic coordinate conversion, position, chart, and profile surfaces.",
        "x-family": "spatial",
    },
    {
        "name": "galactic-houses",
        "x-displayName": "Galactic Houses",
        "description": "Galactic house cusps, placement, and chart placement surfaces.",
        "x-family": "spatial",
    },
    {
        "name": "gauquelin",
        "x-displayName": "Gauquelin",
        "description": "Gauquelin sector, multi-sector, and chart-backed sector surfaces.",
        "x-family": "spatial",
    },
    {
        "name": "visibility",
        "x-displayName": "Visibility",
        "description": "Legacy observer visibility plus opt-in physical assessment and event surfaces with complete provenance receipts.",
        "x-family": "phenomena",
    },
    {
        "name": "observer",
        "x-displayName": "Local observations",
        "description": "WGS 84 stations, local horizon clearance and optional observing companions.",
        "x-family": "phenomena",
    },
    {
        "name": "phenomena",
        "x-displayName": "Phenomena",
        "description": "Stations, void Moon, rise-set, eclipses, occultations, heliacal, and paran surfaces.",
        "x-family": "phenomena",
    },
    {
        "name": "generic-phenomena",
        "x-displayName": "Generic Phenomena",
        "description": "Planet phenomena, nominal period ratios, solar conditions, and bounded events.",
        "x-family": "phenomena",
    },
    {
        "name": "phase",
        "x-displayName": "Phase and Photometry",
        "description": "Illumination, lunar orientation and libration, synodic phase, elongation, phase angle, diameter, and magnitude surfaces.",
        "x-family": "phenomena",
    },
    {
        "name": "planetary-moons",
        "x-displayName": "Planetary Moons",
        "description": "Jupiter and Saturn moon states, Earth-view events, phases, eclipses, and kernel coverage.",
        "x-family": "phenomena",
    },
    {
        "name": "sothic",
        "x-displayName": "Sothic and Egyptian Calendar",
        "description": "Bounded Sirius heliacal outcomes and drift fits, Egyptian civil dates, and schematic cycle projections.",
        "x-family": "phenomena",
    },
    {
        "name": "planetary-hours",
        "x-displayName": "Planetary Hours",
        "description": "Sunrise-based planetary hour schedule and current-hour surfaces.",
        "x-family": "phenomena",
    },
    {
        "name": "small-body-identity",
        "x-displayName": "Small-Body Identity",
        "description": "Cross-catalog asteroid and comet name resolution and ambiguity evidence.",
        "x-family": "catalogs",
    },
    {
        "name": "asteroids (fast small-body)",
        "x-displayName": "Asteroids",
        "description": "Asteroid positions, published orbit classes, subsets, and family surfaces.",
        "x-family": "catalogs",
    },
    {
        "name": "comets (fast small-body)",
        "x-displayName": "Comets",
        "description": "Fast comet position, bulk, and catalog surfaces.",
        "x-family": "catalogs",
    },
    {
        "name": "stars (fixed stars)",
        "x-displayName": "Fixed Stars",
        "description": "Fixed, variable, and multiple-star catalog, state, range, and pair surfaces.",
        "x-family": "catalogs",
    },
    {
        "name": "deep-sky",
        "x-displayName": "Deep Sky",
        "description": "Source-bound galaxy, nebula, cluster, compact-object, remnant, and host-star coordinate anchors.",
        "x-family": "catalogs",
    },
    {
        "name": "nodes",
        "x-displayName": "Nodes",
        "description": "Planetary and small-body orbital node surfaces.",
        "x-family": "catalogs",
    },
    {
        "name": "orbits",
        "x-displayName": "Orbits",
        "description": "Heliocentric osculating elements, distance-extrema, and orbit-classification surfaces.",
        "x-family": "catalogs",
    },
    {
        "name": "uranian",
        "x-displayName": "Uranian",
        "description": "Hamburg School hypothetical bodies, charts, house wheels, planetary pictures, and timing.",
        "x-family": "catalogs",
    },
    {
        "name": "derived-points",
        "x-displayName": "Derived Points",
        "description": "Named Baker Vulcan, mean/osculating lunar perigee, and geometric second-focus models.",
        "x-family": "catalogs",
    },
    {
        "name": "hypothetical",
        "x-displayName": "Hypothetical Constructions",
        "description": "Source-qualified Arta, Selena, Proserpina, prescribed orbits and historical predictions with explicit realization choices.",
        "x-family": "catalogs",
    },
    {
        "name": "batch",
        "x-displayName": "Batch",
        "description": "Batch chart, transit, return, event, progression, and raw SPK surfaces.",
        "x-family": "website",
    },
    {
        "name": "website-chart-wheel",
        "x-displayName": "Website Chart Wheel",
        "description": "Website chart-wheel presets, validation, and drawing packet surfaces.",
        "x-family": "website",
    },
    {
        "name": "website-parans",
        "x-displayName": "Website Parans",
        "description": "Bounded paran, fixed-star canon, angular-contact, and heliacal packet surfaces.",
        "x-family": "website",
    },
    {
        "name": "website-locations",
        "x-displayName": "Website Locations",
        "description": "Website location lookup and timezone validation surfaces.",
        "x-family": "website",
    },
    {
        "name": "website-pipeline",
        "x-displayName": "Website Pipeline",
        "description": "Website-oriented reduction pipeline surfaces for position and chart packets.",
        "x-family": "website",
    },
)

TAG_FAMILIES: dict[str, str] = {
    definition["name"]: definition["x-family"] for definition in _TAG_DEFINITIONS
}

OPENAPI_TAGS: list[dict[str, str]] = [
    {
        **definition,
        "x-familyLabel": FAMILY_LABELS[definition["x-family"]],
    }
    for definition in _TAG_DEFINITIONS
]

OPENAPI_TAG_GROUPS: list[dict[str, Any]] = [
    {
        "name": FAMILY_LABELS[family],
        "tags": [
            definition["name"]
            for definition in _TAG_DEFINITIONS
            if definition["x-family"] == family
        ],
    }
    for family in OPENAPI_FAMILY_ORDER
    if any(definition["x-family"] == family for definition in _TAG_DEFINITIONS)
]


def family_for_tags(tags: Iterable[str] | None) -> tuple[str, str]:
    """Return the discoverability family for the first known route tag."""

    for tag in tags or ():
        family = TAG_FAMILIES.get(tag)
        if family is not None:
            return family, FAMILY_LABELS[family]
    return "other", FAMILY_LABELS["other"]


def install_openapi_discovery(app: FastAPI) -> None:
    """Install ordered tag metadata and ReDoc tag groups on the OpenAPI schema."""

    def custom_openapi() -> dict[str, Any]:
        if app.openapi_schema:
            return app.openapi_schema

        schema = get_openapi(
            title=app.title,
            version=app.version,
            openapi_version=app.openapi_version,
            summary=app.summary,
            description=app.description,
            routes=app.routes,
            webhooks=app.webhooks.routes,
            tags=OPENAPI_TAGS,
            servers=app.servers,
            separate_input_output_schemas=app.separate_input_output_schemas,
        )
        schema["x-tagGroups"] = OPENAPI_TAG_GROUPS
        app.openapi_schema = schema
        return app.openapi_schema

    app.openapi = custom_openapi  # type: ignore[method-assign]

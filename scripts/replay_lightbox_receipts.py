"""Replay bounded Light Box evidence contracts and write machine receipts."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import re
import subprocess
import sys
from contextlib import ExitStack
from datetime import datetime, timezone
from functools import cache, partial
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Mapping, Sequence
from xml.etree import ElementTree


REPO_ROOT = Path(__file__).resolve().parents[1]
CONTRACTS_PATH = REPO_ROOT / "tests" / "evidence" / "lightbox" / "contracts.json"
INVENTORY_PATH = (
    REPO_ROOT
    / "wiki"
    / "03_validation"
    / "LIGHT_BOX_CALCULATION_INVENTORY.generated.json"
)
DEFAULT_RECEIPT_PATH = (
    REPO_ROOT / "tests" / "evidence" / "lightbox" / "receipts" / "local.generated.json"
)
SCHEMA_VERSION = "moira.lightbox-evidence-receipts/v2"
PYTEST_SUMMARY_RE = re.compile(r"(?:^|\s)(\d+) passed(?:,|\s|$)")
PYTEST_PROGRESS_RE = re.compile(r"^([.sxXFE]+)\s+\[\s*\d+%\]\s*$", re.M)
ASPECT_STRENGTH_CASES = (
    "longitude-exact", "longitude-interior", "longitude-boundary",
    "longitude-near-boundary", "parallel", "contra-parallel", "whole-sign",
)
CHART_SHAPE_CASES = (
    "bundle-limit", "bowl-limit", "bucket-one-nine", "seesaw-wrap",
    "splay", "locomotive", "splash", "coincident",
)
CHART_AUTHORITY_BODIES = ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto")
CHART_COMPOSITION_CASES = (
    "default-with-nodes", "topocentric-selection", "unknown-time-default", "unknown-time-selection",
    "empty-selection", "historical-selection", "catalog-selection", "topocentric-asteroid",
)
_CHART_ASSEMBLY_LIMITS = {
    **{f"j2000-geocentric/{body}": {"direction_arcsec": 1.0, "distance_km": 0.25, "speed_deg_per_day": 0.002}
       for body in CHART_AUTHORITY_BODIES},
    "eclipse-topocentric-moon/Moon": {"direction_arcsec": 2.0, "distance_km": 2.0},
    **{name: {"field_mismatches": 1.0} for name in CHART_COMPOSITION_CASES},
}
CHART_BATCH_MEASUREMENT_SCHEMA = "moira.lightbox-chart-batch-residual/v1"
CHART_BATCH_SURFACES = {
    "aspect_strength": ("python:moira.facade:aspect_strength", "LB-CORE-TAIL-HOUSES-ASPECT-AND-PIPELINE-TRUTH"),
    "chart_shape": ("rest:POST:/v1/chart-shape/classify", "LB-CHART-SHAPE-TRUTH"),
    "chart": ("rest:POST:/v1/chart", "LB-CORE-POSITIONS-HOUSES-CHART-TRUTH"),
    "chart_reduction": ("rest:POST:/v1/chart/reduction", "LB-EXEMPLAR-CORE-REDUCTIONS"),
}
_CHART_BATCH_LIMITS = {
    "aspect_strength": {
        case: {"operand_degrees": 1e-12, "surplus_degrees": 1e-12, "exactness_ratio": 1e-15}
        for case in ASPECT_STRENGTH_CASES
    },
    "chart_shape": {
        case: {"angular_degrees": 1e-12, "decision_mismatches": 1.0} for case in CHART_SHAPE_CASES
    },
    "chart": _CHART_ASSEMBLY_LIMITS,
    "chart_reduction": _CHART_ASSEMBLY_LIMITS,
}
HOUSE_NODE_MEASUREMENT_SCHEMA = "moira.lightbox-house-node-residual/v1"
DATED_HOUSE_MEASUREMENT_SCHEMA = "moira.lightbox-dated-house-residual/v2"
HOUSE_NODE_SURFACES = {
    "calculate_houses": ("python:moira.facade:calculate_houses", "LB-CORE-TAIL-HOUSES-ASPECT-AND-PIPELINE-TRUTH"),
    "houses": ("rest:POST:/v1/houses", "LB-CORE-POSITIONS-HOUSES-CHART-TRUTH"),
    "houses_reduction": ("rest:POST:/v1/houses/reduction", "LB-EXEMPLAR-CORE-REDUCTIONS"),
    "true_lilith": ("python:moira.facade:true_lilith", "LB-FOUNDATION-KERNEL-RELATIVE-TRUTH"),
}
_SWISS_HOUSE_SYSTEMS = "BCEHKMOPRTUVWXY"
_LILITH_CASES = ("historical-1500", "historical-1850", "j2000", "eclipse-2024", "recent-2026", "rate-wrap")
LILITH_INPOP_CASES = ("inpop19a-j2000", "inpop19a-eclipse-2024")
DATED_HOUSE_SWISS_CASES = (*_SWISS_HOUSE_SYSTEMS, "normal-strict", "unknown-default")
DATED_HOUSE_SOLAR_CASES = ("N-implicit", "S-implicit")
_DATED_HOUSE_FALLBACKS = ("ZZTEST", "K", "Y")
_DATED_HOUSE_POLAR_SYSTEMS = "PBCRTK"
_DATED_HOUSE_INTEGRATED_FIRST = ("P1", "A1", "C1", "R1", "T1")
_DATED_HOUSE_GEOMETRY_CASES = (
    "N-explicit", "S-explicit", "S-boundary", "EM", "CT", "Z", "P5", "SP",
    *(f"{system}-{case}" for system in ("PSD", "PSR")
      for case in ("ordinary", "narrow-pre", "narrow-post", "equal")),
    "AT-low", "AT-north", "AT-south", "AT-geographic-pole",
    "SA-north", "SA-equator", "SA-south", "MS-north", "MS-south", "MS-equinox",
    *(f"polar-{system}{number}" for system in "PKRTCA" for number in (1, 2, 3)),
    *(f"polar-{policy}-{example}" for policy in ("default", "strict") for example in _DATED_HOUSE_INTEGRATED_FIRST),
    *(f"policy-{system}-{target}" for system in _DATED_HOUSE_FALLBACKS for target in "OEW"),
)
_DATED_HOUSE_REFUSAL_CASES = (
    "AT-crossed", "SA-reversed", "SA-pole", "MS-polar-day", "MS-polar-night", "P5-compressed",
    *(f"polar-refused-{system}" for system in _DATED_HOUSE_POLAR_SYSTEMS),
    "unknown-refused", *(f"policy-{system}-raise" for system in _DATED_HOUSE_FALLBACKS),
    "policy-Y-experimental", "policy-Y-degenerate",
)
_DATED_HOUSE_LIMITS = {
    **{case: {"cusp_degrees": 0.001} for case in (*DATED_HOUSE_SWISS_CASES, *DATED_HOUSE_SOLAR_CASES)},
    **{case: {"cusp_degrees": 2e-6} for case in _DATED_HOUSE_GEOMETRY_CASES},
    "MS-published": {"cusp_degrees": 1.6 / 60},
    **{case: {"policy_mismatches": 1.0} for case in _DATED_HOUSE_REFUSAL_CASES},
}
_DATED_HOUSE_HTTP_LIMITS = {
    **_DATED_HOUSE_LIMITS,
    **{case: {"policy_mismatches": 1.0} for case in ("time-unknown", "naive-datetime", "blank-system")},
}
_HOUSE_NODE_LIMITS = {
    "calculate_houses": {
        f"{mode}/{case}": limits
        for mode in ("normal", "python") for case, limits in _DATED_HOUSE_LIMITS.items()
    },
    "houses": _DATED_HOUSE_HTTP_LIMITS,
    "houses_reduction": _DATED_HOUSE_HTTP_LIMITS,
    "true_lilith": {
        case: {"longitude_arcsec": 0.01, "speed_deg_per_day": 0.000002}
        for case in (*_LILITH_CASES, *LILITH_INPOP_CASES)
    },
}
CHART_WHEEL_SCHEMA = "moira.lightbox-chart-wheel/v1"
CHART_WHEEL_SURFACE_ID = "rest:POST:/v1/website/chart-wheel/packet"
CHART_WHEEL_CLAIM_ID = "LB-CHART-WHEEL-PACKET-TRUTH"
_WHEEL_GEOMETRY = {
    "angle_deg": 1e-9,
    "coordinate": 1e-12,
    "aspect_orb_deg": 1e-9,
    "label_constraint_deg": 1e-9,
    "policy_mismatches": 1.0,
}
CHART_WHEEL_CASE_LIMITS = {
    "classic": {**_WHEEL_GEOMETRY, "authority_direction_arcsec": 1.0, "authority_range_km": 0.25},
    "topocentric": {**_WHEEL_GEOMETRY, "authority_direction_arcsec": 2.0, "authority_range_km": 2.0},
    **{
        case: _WHEEL_GEOMETRY
        for case in ("dark", "dense", "minimal", "print", "catalog-objects", "empty", "radius-warnings",
                     "weighted-wrap", "weighted-wrap-reversed", "coincident-labels", "disabled-separation",
                     "transitive-wrap", "zero-resultant", "polar-fallback", "cusp-seam")
    },
    **{
        f"houses/{code}": _WHEEL_GEOMETRY
        for code in ("AT", "B", "C", "CT", "E", "EM", "H", "K", "M", "MS", "N", "O", "P", "P5", "PSD",
                     "PSR", "R", "S", "SA", "SP", "T", "U", "V", "W", "X", "Y", "Z")
    },
    "swiss-placidus": {**_WHEEL_GEOMETRY, "authority_cusp_deg": 0.001},
    **{f"optional/H{denominator}": _WHEEL_GEOMETRY for denominator in (13, 32, 36, 40)},
    "validation": {"policy_mismatches": 1.0},
}


SIDEREAL_SELECTION_SCHEMA = "moira.lightbox-sidereal-selection/v1"
SIDEREAL_SELECTION_SURFACES = {
    "ayanamsa_scalar": ("python:moira.facade:ayanamsa", "LB-SIDEREAL-PYTHON-TRUTH"),
    "ayanamsa_rest": ("rest:POST:/v1/sidereal/ayanamsa", "LB-SIDEREAL-REST-TRUTH"),
    "nakshatra_position": ("rest:POST:/v1/nakshatra/position", "LB-SIDEREAL-REST-TRUTH"),
}
_SIDEREAL_MODELS = {
    **{
        f"named-{name}": 0.001
        for name in ("lahiri", "fagan-bradley", "krishnamurti", "raman", "yukteshwar", "djwhal-khul", "de-luce")
    },
    **{
        f"star-{name}-{product}": limit
        for name in ("true-chitrapaksha", "aldebaran-15-tau", "true-revati", "true-pushya", "true-mula")
        for product, limit in (("astrometric", 0.01), ("apparent", 0.02))
    },
    **{
        f"polar-{source}-{name}-{product}": limit
        for source in ("surya_siddhanta", "grahalaghava")
        for name in ("ashvini", "pushya", "chitra", "mula", "revati")
        for product, limit in (("astrometric", 0.01), ("apparent", 0.02))
    },
    **{
        f"graha-{convention}-{stepping}": 0.001
        for convention in ("current", "elapsed") for stepping in ("annual", "continuous")
    },
    **{
        f"galactic-{preset}": 0.001
        for preset in ("centre_sagittarius", "centre_gil_brand", "centre_cochrane", "centre_wilhelm",
                       "centre_mid_mula", "equator_allwise_2024", "equator_liu_2011", "equator_liu_2011_mid_mula")
    },
    **{name: 0.001 for name in ("libration-600", "libration-30", "trepidation", "user-standard", "user-negative",
                               "user-wrap")},
}
POSITION_MEASUREMENT_SCHEMA = "moira.lightbox-position-residual/v1"
SKY_POSITION_MEASUREMENT_SCHEMA = "moira.lightbox-sky-position-residual/v2"
POSITION_SURFACES = {
    "planet_relative_to": ("python:moira.facade:planet_relative_to", "LB-FOUNDATION-KERNEL-RELATIVE-TRUTH"),
    "position_planet": ("rest:POST:/v1/positions/planet", "LB-CORE-POSITIONS-HOUSES-CHART-TRUTH"),
    "position_planet_reduction": ("rest:POST:/v1/positions/planet/reduction", "LB-EXEMPLAR-CORE-REDUCTIONS"),
    "position_sky": ("rest:POST:/v1/positions/sky", "LB-CORE-POSITIONS-HOUSES-CHART-TRUTH"),
}
_POSITION_MATCH = {"policy_mismatches": 1.0}
_GEOMETRIC_POSITION = {"direction_arcsec": 0.001, "distance_km": 0.02}
_RELATIVE_POSITION = {**_GEOMETRIC_POSITION, "speed_deg_per_day": 2e-6}
POSITION_INPOP_CASES = {
    "planet_relative_to": ("inpop-moon-earth", "inpop-mars-jupiter", "inpop-mercury-venus"),
    "position_planet": ("inpop-geometric-moon",),
    "position_planet_reduction": ("inpop-geometric-moon",),
}
_PLANET_POSITION_LIMITS = {
    **{
        f"j2000-geocentric/{body}": {"direction_arcsec": 1.0, "distance_km": 0.25, "speed_deg_per_day": 0.002}
        for body in CHART_AUTHORITY_BODIES
    },
    "eclipse-topocentric-moon/Moon": {"direction_arcsec": 2.0, "distance_km": 2.0},
    **{
        case: _GEOMETRIC_POSITION
        for case in ("geometric-nutation-0", "geometric-nutation-1", "historical-moon",
                     *POSITION_INPOP_CASES["position_planet"])
    },
    **{f"{mode}-flags-{i:04b}": _POSITION_MATCH for mode in ("geo", "topo") for i in range(16)},
    **{
        case: _POSITION_MATCH
        for case in ("asteroid-geocentric", "asteroid-topocentric", "comet-geocentric", "comet-topocentric-refused",
                     "comet-partial-refused", "unadmitted-planet", "partial-observer", "planet-naive-datetime")
    },
}
_SKY_RAY_LIMITS = {
    "optical_altitude_arcsec": 0.01, "optical_boundary_arcsec": 0.01, "policy_mismatches": 1.0,
}
_SKY_HORIZONS_CASES = {
    "sky-horizons-london-1": 45.0, "sky-horizons-london-2": 45.0, "sky-horizons-london-3": 45.0,
    "sky-horizons-london-4": 12.0, "sky-horizons-new-york-1": 12.0,
}
_POSITION_LIMITS = {
    "planet_relative_to": {
        **{
            case: _RELATIVE_POSITION
            for case in ("earth-sun", "moon-earth-historical", "mars-jupiter", "sun-neptune",
                         "pluto-saturn-historical", "mercury-earth", "mercury-sun-wrap", "venus-uranus",
                         *POSITION_INPOP_CASES["planet_relative_to"])
        },
        **{case: _POSITION_MATCH for case in ("same-body", "unadmitted-target", "unadmitted-center")},
    },
    "position_planet": _PLANET_POSITION_LIMITS,
    "position_planet_reduction": _PLANET_POSITION_LIMITS,
    "position_sky": {
        **{
            case: {"equatorial_arcsec": 2.0, "horizontal_arcsec": 3.0, "distance_km": 2.0}
            for case in ("sky-sun-london", "sky-moon-new-york", "sky-saturn-paranal", "sky-mars-sydney")
        },
        **{f"sky-flags-{i:04b}": _POSITION_MATCH for i in range(16)},
        **{case: _POSITION_MATCH for case in ("sky-asteroid", "sky-comet")},
        **{
            f"sky-optical-{case}": _SKY_RAY_LIMITS
            for case in ("zenith", "ordinary", "low-altitude", "geometric-horizon", "visible-negative",
                         "grazing-inside", "grazing-outside", "former-singularity", "nadir", "warm-dry",
                         "warm-humid", "high-cold", "pressure-limit", "height-limit", "warm-limit")
        },
        **{
            f"sky-optical-{case}": _POSITION_MATCH
            for case in ("disabled", "outside-pressure", "outside-temperature-low", "outside-temperature-high",
                         "outside-height-low", "outside-height-high", "outside-water-pressure")
        },
        **{f"sky-hmnao-z{angle}": {"published_table_arcsec": 0.02} for angle in (30, 45, 60, 70, 74, 80)},
        **{
            case: {"horizons_airless_altitude_arcsec": 3.0, "horizons_refraction_arcsec": limit}
            for case, limit in _SKY_HORIZONS_CASES.items()
        },
    },
}
SIDEREAL_CLAIM_ID = "LB-FOUNDATION-TIME-TRUTH"
STATION_CLAIM_ID = "LB-STATION-MOTION-TRUTH"
STATION_SCHEMA = "moira.lightbox-station-http/v2"
STATION_REFERENCE_PATH = CONTRACTS_PATH.with_name("station_reference.json")
STATION_ASTEROID_REFERENCE_PATH = CONTRACTS_PATH.with_name("station_asteroid_reference.json")
STATION_SURFACES = {
    "station_search": "rest:POST:/v1/stations/search",
    "station_next": "rest:POST:/v1/stations/next",
    "station_state": "rest:POST:/v1/stations/is-retrograde",
}
HORIZON_EVENT_SCHEMA = "moira.lightbox-horizon-events-http/v1"
HORIZON_EVENT_REFERENCE_PATH = CONTRACTS_PATH.with_name("horizon_event_reference.json")
HORIZON_EVENT_SURFACES = {
    "phenomena": ("rest:POST:/v1/rise-set/phenomena", "LB-RISE-SET-PHENOMENA-TRUTH"),
    "twilight": ("rest:POST:/v1/rise-set/twilight", "LB-ECLIPSE-HELIACAL-TWILIGHT-REST-TRUTH"),
}
PHENOMENA_CLAIM_ID = "LB-PHENOMENA-CONJUNCTION-RESONANCE-TRUTH"
PHENOMENA_SCHEMA = "moira.lightbox-conjunction-resonance/v1"
PHENOMENA_REFERENCE_PATH = CONTRACTS_PATH.with_name("phenomena_reference.json")
PHENOMENA_MODES = {
    "conjunctions_in_range": ("geocentric",),
    "conjunctions_in_range_with_truth": ("geocentric", "verified"),
    "heliocentric_conjunctions_in_range": ("heliocentric",),
    "heliocentric_conjunctions_in_range_with_truth": ("heliocentric",),
    "resonance": ("nominal",),
    "resonance_with_truth": ("nominal",),
}
TIME_SCALE_MEASUREMENT_SCHEMA = "moira.lightbox-time-scale-residual/v2"
TIME_SCALE_REFERENCE_PATH = CONTRACTS_PATH.with_name("time_scale_reference.json")
TIME_SCALE_EOP_CASES = {
    "first-iers-day": (41684, 0),
    "j2000-midnight": (51544, 0),
    "j2000-noon": (51544, 43200),
    "leap-day-noon": (57753, 43200),
    "last-labelled-second-of-leap-day": (57753, 86399),
    "leap-effective-midnight": (57754, 0),
    "recent-negative-dut1": (60408, 0),
    "recent-dut1-interpolation": (60408, 43200),
}
TIME_SCALE_HISTORICAL_YEARS = {
    "ancient-polynomial": -2500,
    "ancient-bridge": -2050,
    "hpiers-first-knot": -2000,
    "hpiers-duplicate-ancient-knot": -1600,
    "hpiers-eclipse-era": -720,
    "hpiers-interpolation": -710,
    "hpiers-duplicate-telescopic-knot": 1850,
    "pre-1972-civil-proxy": 1965,
}
TIME_SCALE_UTC_HANDOFF_CASES = {
    "synthetic-last-day-start": (2441316.5, 0.0),
    "synthetic-last-day-quarter": (2441316.75, 0.15625),
    "synthetic-last-day-half": (2441317.0, 0.5),
    "synthetic-first-atomic-day": (2441317.5, 1.0),
}
TIME_SCALE_GAP_CASES = (
    "synthetic-valid-zero", "synthetic-internal-gap", "synthetic-leading-taper",
    "synthetic-trailing-taper", "synthetic-no-extended-taper", "synthetic-empty-eop",
)
TIME_SCALE_MODEL_CASES = (
    "hpiers-to-monthly-bridge", "usno-2015-mean", "usno-2026-partial-mean",
    "future-scenario-2100", "later-extrapolation-2200",
)
_TIME_SCALE_COMMON_CASES = (*TIME_SCALE_EOP_CASES, *TIME_SCALE_HISTORICAL_YEARS)
TIME_SCALE_CASES = {
    "utc_to_tt": (*_TIME_SCALE_COMMON_CASES, *TIME_SCALE_UTC_HANDOFF_CASES, "future-scenario-2100"),
    "utc_to_ut1": (*_TIME_SCALE_COMMON_CASES, *TIME_SCALE_UTC_HANDOFF_CASES, *TIME_SCALE_GAP_CASES, "future-scenario-2100"),
    "delta_t_from_jd": (*_TIME_SCALE_COMMON_CASES, *TIME_SCALE_GAP_CASES, *TIME_SCALE_MODEL_CASES),
}
TIME_SCALE_TOLERANCE_SECONDS = {"utc_to_tt": 0.0001, "utc_to_ut1": 0.0001, "delta_t_from_jd": 0.000005}
CALENDAR_FORWARD_SURFACE_ID = "python:moira.facade:jd_from_datetime"
CALENDAR_INVERSE_SURFACE_ID = "python:moira.facade:datetime_from_jd"
CALENDAR_FORWARD_SAMPLE_PROPERTY = "lightbox_jd_from_datetime"
CALENDAR_INVERSE_SAMPLE_PROPERTY = "lightbox_datetime_from_jd"
CALENDAR_MEASUREMENT_SCHEMA = "moira.lightbox-civil-calendar-residual/v1"
CALENDAR_BACKENDS = ("python", "native")
CALENDAR_FORWARD_TOLERANCE_SECONDS = 0.00005
CALENDAR_INVERSE_TOLERANCE_SECONDS = 0.000001
CALENDAR_FORWARD_CASES = {
    "minimum-year": "0001-01-01T00:00:00+00:00",
    "ancient-leap-day": "0004-02-29T23:59:59.123456+00:00",
    "pre-reform": "1582-10-04T00:00:00+00:00",
    "proleptic-reform-week": "1582-10-10T07:12:34+00:00",
    "post-reform": "1582-10-15T00:00:00+00:00",
    "century-nonleap": "1900-02-28T23:59:59.999900+00:00",
    "utc-era-start": "1972-01-01T00:00:00+00:00",
    "j2000-noon": "2000-01-01T12:00:00+00:00",
    "century-leap": "2000-02-29T12:34:56.123456+00:00",
    "offset-west-next-day": "2024-04-08T23:17:30.123456-04:00",
    "offset-east-previous-day": "2024-03-01T00:05:00+14:00",
    "offset-quarter-hour": "2024-03-01T09:15:30.654321+05:45",
    "maximum-year": "9999-12-31T23:59:59.999900+00:00",
    "maximum-instant": "9999-12-31T23:59:59.999999+00:00",
}
CALENDAR_INVERSE_CASES = {
    "minimum-year": 1721425.5,
    "ancient-leap-day": 1722579.75,
    "pre-reform": 2299149.5,
    "proleptic-reform-week": 2299155.8,
    "post-reform": 2299160.5,
    "before-nonleap-century-midnight": math.nextafter(2415079.5, -math.inf),
    "nonleap-century-midnight": 2415079.5,
    "after-nonleap-century-midnight": math.nextafter(2415079.5, math.inf),
    "utc-era-start": 2441317.5,
    "j2000-noon": 2451545.0,
    "century-leap": 2451603.75,
    "modern-fraction": 2460409.928821,
    "maximum-year-midnight": 5373483.5,
    "last-representable-jd": math.nextafter(5373484.5, -math.inf),
}
SIDEREAL_SURFACE_ID = "python:moira.facade:local_sidereal_time_with_truth"
SIDEREAL_SAMPLE_PROPERTY = "lightbox_local_sidereal_time"
SIDEREAL_MEASUREMENT_SCHEMA = "moira.lightbox-sidereal-residual/v2"
SIDEREAL_VALUE_SURFACE_ID = "python:moira.facade:local_sidereal_time"
SIDEREAL_VALUE_SAMPLE_PROPERTY = "lightbox_local_sidereal_time_value"
SIDEREAL_VALUE_MEASUREMENT_SCHEMA = "moira.lightbox-sidereal-value-residual/v1"
SIDEREAL_JD_UT1 = (2268923.5, 2378496.5, 2451545.0, 2460310.5, 2488069.5)
SIDEREAL_LONGITUDES_DEG_EAST = dict(zip(SIDEREAL_JD_UT1, (-75.0, 0.0, 151.2, 180.0, -180.0), strict=True))
SIDEREAL_EXPLICIT_TT_OFFSET_DAYS = 2.0
SIDEREAL_TOLERANCE_ARCSEC = 0.001
SIDEREAL_CASES = (
    ("mean", "derived", "none"),
    ("mean", "explicit", "none"),
    *(("apparent", tt_source, corrections)
      for tt_source in ("derived", "explicit")
      for corrections in ("derived", "nutation_only", "obliquity_only", "both_supplied")),
)
SIDEREAL_VALUE_NUTATION_DEG = {"default": 0.0, "positive": 0.01, "negative": -0.01}
SIDEREAL_VALUE_CASES = tuple(
    (tt_source, nutation, backend)
    for tt_source in ("derived", "explicit")
    for nutation in SIDEREAL_VALUE_NUTATION_DEG
    for backend in ("native", "python")
)
HORIZONTAL_CLAIM_ID = "LB-FOUNDATION-FRAME-SINGULARITY-TRUTH"
HORIZONTAL_SURFACE_ID = "python:moira.facade:equatorial_to_horizontal_with_truth"
HORIZONTAL_SAMPLE_PROPERTY = "lightbox_horizontal_coordinates"
HORIZONTAL_MEASUREMENT_SCHEMA = "moira.lightbox-horizontal-residual/v1"
HORIZONTAL_VALUE_SURFACE_ID = "python:moira.facade:equatorial_to_horizontal"
HORIZONTAL_VALUE_SAMPLE_PROPERTY = "lightbox_horizontal_angles"
HORIZONTAL_TOLERANCE_ARCSEC = 0.001
# RA, declination, LST, observer latitude, and analytic altitude for singular cases.
HORIZONTAL_CASES = {
    "ordinary-north": (10.0, 20.0, 50.0, 30.0, None),
    "wrap-south": (355.0, -40.0, 5.0, -20.0, None),
    "near-celestial-pole": (120.0, 89.0, 210.0, 45.0, None),
    "north-horizon": (0.0, 90.0, 0.0, 0.0, None),
    "east-horizon": (90.0, 0.0, 0.0, 0.0, None),
    "near-zenith": (0.0, 40.00001, 0.00001, 40.0, None),
    "near-nadir": (0.0, -40.00001, 179.99999, 40.0, None),
    "near-observer-pole": (0.0, 25.0, 0.00001, 89.999999, None),
    "west-of-north": (0.0, 80.0, 0.00000001, 0.0, None),
    "east-of-zenith": (0.000001, 40.000001, 0.0, 40.0, None),
    "zenith": (10.0, 40.0, 10.0, 40.0, 90.0),
    "nadir": (190.0, -40.0, 10.0, 40.0, -90.0),
    "north-observer-pole": (10.0, 28.0, 10.0, 90.0, 28.0),
    "south-observer-pole": (10.0, 28.0, 10.0, -90.0, -28.0),
}
OBLIQUITY_VALUE_SURFACE_ID = "python:moira.facade:true_obliquity"
OBLIQUITY_TRUTH_SURFACE_ID = "python:moira.facade:true_obliquity_with_truth"
OBLIQUITY_SAMPLE_PROPERTY = "lightbox_true_obliquity"
OBLIQUITY_MEASUREMENT_SCHEMA = "moira.lightbox-true-obliquity/v1"
OBLIQUITY_CASES = {
    f"{backend}-{epoch}": {"jd_tt": jd, "nutation_backend": backend}
    for backend in ("native", "python")
    for epoch, jd in zip(("j1500", "j1800", "j2000", "j2024", "j2100"), SIDEREAL_JD_UT1, strict=True)
}
ECLIPTIC_VALUE_SURFACE_ID = "python:moira.facade:ecliptic_to_equatorial"
ECLIPTIC_TRUTH_SURFACE_ID = "python:moira.facade:ecliptic_to_equatorial_with_truth"
ECLIPTIC_SAMPLE_PROPERTY = "lightbox_ecliptic_to_equatorial"
ECLIPTIC_MEASUREMENT_SCHEMA = "moira.lightbox-ecliptic-to-equatorial/v1"
FRAME_TOLERANCE_ARCSEC = 0.001
ECLIPTIC_REGRESSION_TOLERANCE_ARCSEC = 1e-8
ECLIPTIC_REGRESSION_CASES = frozenset({"origin", "ordinary", "wrap-near-pole"})
OBLIQUITY_RESIDUAL_FIELDS = ("mean_arcsec", "nutation_arcsec", "true_arcsec", "scalar_arcsec")
ECLIPTIC_RESIDUAL_FIELDS = (
    "direction_arcsec", "ra_arcsec", "declination_arcsec",
    "tuple_direction_arcsec", "tuple_ra_arcsec", "tuple_declination_arcsec",
)
_FIXTURE_OBLIQUITY_DEG = 23.4392911
# Longitude, latitude, obliquity and whether equatorial RA is geometrically defined.
ECLIPTIC_CASES = {
    "origin": (0.0, 0.0, _FIXTURE_OBLIQUITY_DEG, True),
    "ordinary": (123.4, -12.5, _FIXTURE_OBLIQUITY_DEG, True),
    "wrap-west": (359.999999, 0.0, _FIXTURE_OBLIQUITY_DEG, True),
    "wrap-negative": (-720.000001, 0.0, _FIXTURE_OBLIQUITY_DEG, True),
    "wrap-east": (720.000001, 0.0, _FIXTURE_OBLIQUITY_DEG, True),
    "wrap-roundoff": (-1e-15, 0.0, 0.0, True),
    "negative-obliquity": (12.0, -62.0, -_FIXTURE_OBLIQUITY_DEG, True),
    "wrapped-obliquity": (12.0, -62.0, 360.0 + _FIXTURE_OBLIQUITY_DEG, True),
    "wrap-near-pole": (359.999, 89.0, 23.436, True),
    "near-ecliptic-pole": (359.999, 89.999999, 23.436, True),
    "ecliptic-north": (18.0, 90.0, _FIXTURE_OBLIQUITY_DEG, True),
    "ecliptic-north-other-longitude": (233.0, 90.0, _FIXTURE_OBLIQUITY_DEG, True),
    "ecliptic-south": (45.0, -90.0, _FIXTURE_OBLIQUITY_DEG, True),
    "equatorial-north": (90.0, 90.0 - _FIXTURE_OBLIQUITY_DEG, _FIXTURE_OBLIQUITY_DEG, False),
    "equatorial-south": (270.0, _FIXTURE_OBLIQUITY_DEG - 90.0, _FIXTURE_OBLIQUITY_DEG, False),
    "zero-tilt-pole": (134.0, 90.0, 0.0, False),
    "near-equatorial-north": (90.00001, 90.00001 - _FIXTURE_OBLIQUITY_DEG, _FIXTURE_OBLIQUITY_DEG, True),
    "near-equatorial-south": (269.99999, _FIXTURE_OBLIQUITY_DEG - 90.00001, _FIXTURE_OBLIQUITY_DEG, True),
}


class ReceiptReplayError(RuntimeError):
    """Raised when evidence contracts or replay arguments are invalid."""


def _load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ReceiptReplayError(f"JSON root must be an object: {path}")
    return value


def _sha(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
    ).hexdigest()


def _git(args: Sequence[str]) -> str:
    process = subprocess.run(
        ["git", *args],
        cwd=REPO_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    if process.returncode:
        raise ReceiptReplayError(f"git {' '.join(args)} failed")
    return process.stdout.strip()


def _source_snapshot() -> tuple[str, bool]:
    """Return the current revision and whether the tracked source tree is clean."""

    return (
        _git(["rev-parse", "HEAD"]),
        not bool(_git(["status", "--porcelain", "--untracked-files=all"])),
    )


def load_contracts(
    contracts_path: Path = CONTRACTS_PATH,
    inventory_path: Path = INVENTORY_PATH,
) -> tuple[dict[str, Any], dict[str, Any]]:
    contracts = _load(contracts_path)
    inventory = _load(inventory_path)
    if inventory.get("schema_version") != "moira.lightbox-calculation-inventory/v2":
        raise ReceiptReplayError("unsupported inventory schema; regenerate before replay")
    if inventory.get("structural_fingerprint_version") != "moira.lightbox-structural-fingerprint/v1":
        raise ReceiptReplayError("unsupported structural fingerprint version")
    if contracts.get("schema_version") != "moira.lightbox-evidence-contracts/v1":
        raise ReceiptReplayError("unsupported evidence-contract schema")
    known = {
        str(row["surface_id"])
        for collection in ("python_exports", "rest_operations")
        for row in inventory[collection]
        if row["in_lightbox_calculation_scope"]
    }
    claim_ids: set[str] = set()
    for contract in contracts.get("contracts", []):
        claim_id = str(contract.get("claim_id", ""))
        if not re.fullmatch(r"LB-[A-Z0-9-]+", claim_id) or claim_id in claim_ids:
            raise ReceiptReplayError(f"invalid or duplicate claim ID: {claim_id!r}")
        claim_ids.add(claim_id)
        surface_ids = contract.get("surface_ids")
        if (
            not isinstance(surface_ids, list)
            or not surface_ids
            or not set(surface_ids) <= known
        ):
            raise ReceiptReplayError(f"contract has invalid surface IDs: {claim_id}")
        targets = contract.get("pytest_targets")
        if not isinstance(targets, list) or not targets:
            raise ReceiptReplayError(f"contract has no pytest targets: {claim_id}")
        for target in targets:
            target_path = REPO_ROOT / str(target).split("::", 1)[0]
            if not target_path.is_file():
                raise ReceiptReplayError(f"contract target does not exist: {target}")
    return contracts, inventory


def _passed_count(output: str) -> int:
    matches = PYTEST_SUMMARY_RE.findall(output)
    if matches:
        return int(matches[-1])
    # Without a summary line, sum the passes across every progress line of the
    # run: pytest wraps long runs, so the [100%] line holds only the last row.
    matches = list(PYTEST_PROGRESS_RE.finditer(output))
    if not matches or "[100%]" not in matches[-1].group(0):
        return 0
    rows = [match.group(1) for match in matches]
    if any(not set(row) <= {".", "s", "x", "X"} for row in rows):
        return 0
    return sum(row.count(".") for row in rows)


def chart_batch_residual_measurement(samples: Any, *, surface: str) -> dict[str, Any]:
    """Validate the dedicated evidence for one aspect or chart surface."""
    return _named_case_residual_measurement(
        samples, surface=surface, surface_id=CHART_BATCH_SURFACES[surface][0],
        schema_version=CHART_BATCH_MEASUREMENT_SCHEMA, cases=_CHART_BATCH_LIMITS[surface],
    )


def house_node_residual_measurement(samples: Any, *, surface: str) -> dict[str, Any]:
    """Validate direct house cusps or lunar apogee samples from the reviewed case set."""
    cases = _HOUSE_NODE_LIMITS[surface]
    if surface == "true_lilith" and isinstance(samples, list) and len(samples) == len(_LILITH_CASES):
        cases = {case: cases[case] for case in _LILITH_CASES}
    schema = HOUSE_NODE_MEASUREMENT_SCHEMA if surface == "true_lilith" else DATED_HOUSE_MEASUREMENT_SCHEMA
    return _named_case_residual_measurement(
        samples, surface=surface, surface_id=HOUSE_NODE_SURFACES[surface][0],
        schema_version=schema, cases=cases,
    )


def position_residual_measurement(samples: Any, *, surface: str) -> dict[str, Any]:
    """Validate one exact set of authority comparisons and public-mode decisions."""
    cases = _POSITION_LIMITS[surface]
    optional = POSITION_INPOP_CASES.get(surface, ())
    if optional and isinstance(samples, list) and len(samples) == len(cases) - len(optional):
        cases = {case: limits for case, limits in cases.items() if case not in optional}
    schema = SKY_POSITION_MEASUREMENT_SCHEMA if surface == "position_sky" else POSITION_MEASUREMENT_SCHEMA
    return _named_case_residual_measurement(
        samples, surface=surface, surface_id=POSITION_SURFACES[surface][0], schema_version=schema, cases=cases,
    )


def chart_wheel_measurement(samples: Any) -> dict[str, Any]:
    """Require the reviewed packet geometry, source, and validation cases."""
    return _named_case_residual_measurement(
        samples, surface="chart_wheel_packet", surface_id=CHART_WHEEL_SURFACE_ID,
        schema_version=CHART_WHEEL_SCHEMA, cases=CHART_WHEEL_CASE_LIMITS,
    )


def sidereal_selection_case_limits(surface: str) -> dict[str, dict[str, float]]:
    """Enumerate the reviewed coverage and strict model-specific residual bounds."""
    is_nakshatra = surface == "nakshatra_position"
    modes = ("true",) if is_nakshatra else ("mean", "true")
    cases = {}
    for epoch in ("j2000", "modern"):
        for mode in modes:
            for name, model_limit in _SIDEREAL_MODELS.items():
                limit = 0.001 if name.startswith("star-") and mode == "mean" else model_limit
                fields = {"angle_arcsec": limit, "clock_seconds": 0.0001, "policy_mismatches": 1.0}
                if is_nakshatra:
                    fields["sidereal_arcsec"] = limit
                cases[f"{epoch}/{name}/{mode}"] = fields
    for name in ("anchor_star_not_found", "star_registry_unavailable"):
        cases[name] = {"angle_arcsec": 0.001, "policy_mismatches": 1.0}
    cases["admission-policy"] = {"policy_mismatches": 1.0}
    if not is_nakshatra:
        cases["swetest-cross-model"] = {"swiss_polynomial_arcsec": 36.0, "swiss_star_arcsec": 126.0}
    if surface == "ayanamsa_rest":
        cases["half-open-output"] = {"policy_mismatches": 1.0}
    if is_nakshatra:
        cases["sector-pada-boundaries"] = {"policy_mismatches": 1.0}
    return cases


def sidereal_selection_measurement(samples: Any, *, surface: str) -> dict[str, Any]:
    """Require direct measurements through the complete named Sidereal matrix."""
    return _named_case_residual_measurement(
        samples, surface=surface, surface_id=SIDEREAL_SELECTION_SURFACES[surface][0],
        schema_version=SIDEREAL_SELECTION_SCHEMA, cases=sidereal_selection_case_limits(surface),
    )


def _named_case_residual_measurement(
    samples: Any, *, surface: str, surface_id: str, schema_version: str, cases: dict[str, dict[str, float]],
) -> dict[str, Any]:
    if not isinstance(samples, list) or len(samples) != len(cases):
        raise ReceiptReplayError(f"{surface} requires every reviewed case")
    measured = {}
    maxima: dict[str, float] = {}
    for sample in samples:
        if not isinstance(sample, dict) or sample.keys() != {"case", "residuals"}:
            raise ReceiptReplayError(f"{surface} has invalid sample fields")
        case = sample["case"]
        if not isinstance(case, str) or case not in cases or case in measured:
            raise ReceiptReplayError(f"{surface} has a duplicate or unexpected case")
        residuals = sample["residuals"]
        limits = cases[case]
        if not isinstance(residuals, dict) or residuals.keys() != limits.keys():
            raise ReceiptReplayError(f"{surface} case {case} does not measure the reviewed fields")
        for metric, value in residuals.items():
            if metric.endswith("_mismatches") and (type(value) is not int or value != 0):
                raise ReceiptReplayError(f"{surface} case {case} requires zero {metric}")
            if type(value) not in (int, float) or not abs(value) < limits[metric]:
                raise ReceiptReplayError(f"{surface} case {case} {metric} exceeds its strict tolerance")
            maxima[metric] = max(maxima.get(metric, 0.0), abs(value))
        measured[case] = sample
    return {
        "schema_version": schema_version,
        "surface_id": surface_id,
        "max_abs_residuals": maxima,
        "samples": [measured[case] for case in cases],
    }


@cache
def station_reference() -> dict[str, Any]:
    """Read the frozen DE441 apparent directions for the station corpus."""
    return _load(STATION_REFERENCE_PATH)


@cache
def station_asteroid_reference() -> dict[str, Any]:
    """Read independently reduced directions and rates from the installed catalog."""
    return _load(STATION_ASTEROID_REFERENCE_PATH)


def station_case_limits(surface: str) -> dict[str, dict[str, float]]:
    decisions = {"decision_mismatches": 1}
    if surface == "station_state":
        limits = {"signed_speed_deg_per_day": 2e-7, **decisions}
    else:
        limits = {"epoch_seconds": 2.0, "longitude_arcsec": 0.002, "label_seconds": 0.0001, **decisions}
    cases = {f"{body}/authority": limits for body in station_reference()}
    cases.update({
        f"{body}/installed-catalog": limits if surface == "station_state" or design["station_cases"] else decisions
        for body, design in station_asteroid_reference()["bodies"].items()
    })
    cases.update({name: decisions for name in ("Sun/policy", "Moon/policy", "controls")})
    return cases


def station_residual_measurement(samples: Any, *, surface: str) -> dict[str, Any]:
    """Bind complete station measurements to both references and the observed kernels."""
    if not isinstance(samples, list):
        raise ReceiptReplayError(f"{surface} requires every reviewed case")
    asteroid_reference = station_asteroid_reference()
    expected_sources = {
        f"{body}/installed-catalog": design["source"]
        for body, design in asteroid_reference["bodies"].items()
    }
    numeric_samples = []
    catalog_samples = {}
    for sample in samples:
        case = sample.get("case") if isinstance(sample, dict) else None
        if not isinstance(case, str) or case not in expected_sources:
            numeric_samples.append(sample)
            continue
        if (
            sample.keys() != {"case", "residuals", "kernel_source", "kernel_evaluations"}
            or sample["kernel_source"] != expected_sources[case]
            or type(sample["kernel_evaluations"]) is not int
            or sample["kernel_evaluations"] <= 0
        ):
            raise ReceiptReplayError(f"{surface} case {case} lacks the reviewed serving kernel evidence")
        numeric_samples.append({"case": case, "residuals": sample["residuals"]})
        catalog_samples[case] = sample

    measurement = _named_case_residual_measurement(
        numeric_samples, surface=surface, surface_id=STATION_SURFACES[surface],
        schema_version=STATION_SCHEMA, cases=station_case_limits(surface),
    )
    measurement["samples"] = [catalog_samples.get(sample["case"], sample) for sample in measurement["samples"]]
    measurement["reference_sha256"] = _sha(station_reference())
    measurement["asteroid_reference_sha256"] = _sha(asteroid_reference)
    return measurement


@cache
def horizon_event_reference() -> dict[str, Any]:
    """Read the frozen Horizons brackets, USNO labels, and stellar operands."""
    return _load(HORIZON_EVENT_REFERENCE_PATH)


def horizon_event_case_limits(surface: str) -> dict[str, dict[str, float]]:
    reference = horizon_event_reference()
    decisions = {"decision_mismatches": 1}
    timing = {"epoch_seconds": 0.25, "utc_label_seconds": 0.002}
    cases = {}
    for name, case in reference[surface].items():
        limits = dict(decisions)
        if any("bracket" in event for event in case["events"].values()):
            limits.update(timing)
        if case.get("usno_utc"):
            limits["published_utc_seconds"] = 120.0
        cases[name] = limits
    if surface == "phenomena":
        for product in ("astrometric", "apparent"):
            cases[f"sirius-{product}"] = {
                **decisions, **timing, "epoch_seconds": 0.5, "published_utc_seconds": 120.0,
            }
    cases["input-refusals"] = decisions
    return cases


def horizon_event_measurement(samples: Any, *, surface: str) -> dict[str, Any]:
    """Require the complete route corpus and bind it to its reference inputs."""
    return {
        **_named_case_residual_measurement(
            samples, surface=surface, surface_id=HORIZON_EVENT_SURFACES[surface][0],
            schema_version=HORIZON_EVENT_SCHEMA, cases=horizon_event_case_limits(surface),
        ),
        "reference_sha256": _sha(horizon_event_reference()),
    }


@cache
def phenomena_reference() -> dict[str, Any]:
    """Load the frozen conjunction authority and nominal period operands."""
    return _load(PHENOMENA_REFERENCE_PATH)


def phenomena_case_limits(surface: str) -> dict[str, dict[str, float]]:
    reference = phenomena_reference()
    modes = PHENOMENA_MODES[surface]
    if modes == ("nominal",):
        limits = {"ratio": 1e-12, "synodic_days": 1e-8, "approximation_error": 1e-12, "decision_mismatches": 1}
        periods = reference["periods_days"]
        return {f"{first}/{second}": limits for first in periods for second in periods if first != second}

    limits = {"epoch_seconds": 0.1, "longitude_arcsec": 0.002, "event_mismatches": 1, "decision_mismatches": 1}
    return {
        f"{mode}/{case}": limits
        for mode in modes
        for case, design in reference["conjunctions"].items()
        if design["mode"] == ("geocentric" if mode == "verified" else mode)
    }


def phenomena_residual_measurement(samples: Any, *, surface: str) -> dict[str, Any]:
    """Require the complete reviewed case matrix for each public function."""
    return {
        **_named_case_residual_measurement(
            samples, surface=surface, surface_id=f"python:moira.facade:{surface}",
            schema_version=PHENOMENA_SCHEMA, cases=phenomena_case_limits(surface),
        ),
        "reference_sha256": _sha(phenomena_reference()),
    }


@cache
def time_scale_reference_cases(surface: str) -> dict[str, dict[str, float]]:
    """Load the reviewed inputs and independent reference offsets for one clock."""
    reference = _load(TIME_SCALE_REFERENCE_PATH).get(surface)
    if not isinstance(reference, dict) or reference.keys() != set(TIME_SCALE_CASES[surface]):
        raise ReceiptReplayError(f"{surface} reference does not define every reviewed time-scale case")
    return reference


def time_scale_residual_measurement(samples: Any, *, surface: str) -> dict[str, Any]:
    """Require a complete measurement of the reviewed clock inputs and references."""
    cases = TIME_SCALE_CASES[surface]
    reference = time_scale_reference_cases(surface)
    tolerance = TIME_SCALE_TOLERANCE_SECONDS[surface]
    if not isinstance(samples, list) or len(samples) != len(cases):
        raise ReceiptReplayError(f"{surface} requires every reviewed time-scale case")
    keys = {"case", "jd_input", "residual_seconds", "reference_offset_seconds", "pyerfa_version"}
    measured = {}
    for sample in samples:
        if not isinstance(sample, dict) or sample.keys() != keys:
            raise ReceiptReplayError("invalid time-scale residual sample fields")
        case = sample["case"]
        if not isinstance(case, str) or case not in cases or case in measured:
            raise ReceiptReplayError("duplicate or unexpected time-scale residual case")
        for field in ("jd_input", "reference_offset_seconds", "residual_seconds"):
            value = sample[field]
            if type(value) not in (int, float) or not -math.inf < value < math.inf:
                raise ReceiptReplayError(f"invalid time-scale residual {field}")
        for field in ("jd_input", "reference_offset_seconds"):
            if sample[field] != reference[case][field]:
                raise ReceiptReplayError(f"{surface} {case}: {field} differs from the reviewed time-scale case")
        if abs(sample["residual_seconds"]) >= tolerance:
            raise ReceiptReplayError("time-scale residual exceeds its strict tolerance")
        if not isinstance(sample["pyerfa_version"], str) or not sample["pyerfa_version"].strip():
            raise ReceiptReplayError("time-scale residual requires the PyERFA version")
        measured[case] = sample
    ordered = [measured[case] for case in cases]
    if len({sample["pyerfa_version"] for sample in ordered}) != 1:
        raise ReceiptReplayError("time-scale residual samples used different PyERFA versions")
    return {
        "schema_version": TIME_SCALE_MEASUREMENT_SCHEMA,
        "surface_id": f"python:moira.facade:{surface}",
        "tolerance_seconds": tolerance,
        "max_abs_residual_seconds": max(abs(sample["residual_seconds"]) for sample in ordered),
        "samples": ordered,
    }


def _calendar_measurement(
    samples: Any, *, surface_id: str, cases: Mapping[str, Any], input_field: str, tolerance: float,
) -> dict[str, Any]:
    expected = {(case, backend) for case in cases for backend in CALENDAR_BACKENDS}
    if not isinstance(samples, list) or len(samples) != len(expected):
        raise ReceiptReplayError("calendar residual requires every reviewed case and backend")
    fields = {"case", "backend", "residual_seconds", "pyerfa_version"}
    measured = {}
    for sample in samples:
        if not isinstance(sample, dict) or sample.keys() not in (fields, fields | {input_field}):
            raise ReceiptReplayError("invalid calendar residual sample fields")
        case, backend = sample["case"], sample["backend"]
        if not isinstance(case, str) or not isinstance(backend, str):
            raise ReceiptReplayError("invalid calendar case or backend label")
        key = (case, backend)
        if key not in expected or key in measured:
            raise ReceiptReplayError("calendar residual has a duplicate or unexpected case")
        if input_field in sample and sample[input_field] != cases[case]:
            raise ReceiptReplayError("calendar residual input differs from its reviewed case")
        value = sample["residual_seconds"]
        if type(value) not in (int, float) or not abs(value) < tolerance:
            raise ReceiptReplayError("calendar residual exceeds its strict tolerance")
        if not isinstance(sample["pyerfa_version"], str) or not sample["pyerfa_version"].strip():
            raise ReceiptReplayError("calendar residual requires the PyERFA version")
        measured[key] = {**sample, input_field: cases[case]}
    ordered = [measured[case, backend] for case in cases for backend in CALENDAR_BACKENDS]
    if len({sample["pyerfa_version"] for sample in ordered}) != 1:
        raise ReceiptReplayError("calendar residual samples used different PyERFA versions")
    return {
        "schema_version": CALENDAR_MEASUREMENT_SCHEMA,
        "surface_id": surface_id,
        "tolerance_seconds": tolerance,
        "max_abs_residual_seconds": max(abs(sample["residual_seconds"]) for sample in ordered),
        "samples": ordered,
    }


def calendar_forward_residual_measurement(samples: Any) -> dict[str, Any]:
    """Summarize direct civil datetime to Julian date measurements."""
    return _calendar_measurement(
        samples, surface_id=CALENDAR_FORWARD_SURFACE_ID, cases=CALENDAR_FORWARD_CASES,
        input_field="input_datetime", tolerance=CALENDAR_FORWARD_TOLERANCE_SECONDS,
    )


def calendar_inverse_residual_measurement(samples: Any) -> dict[str, Any]:
    """Summarize direct Julian date to civil datetime measurements."""
    return _calendar_measurement(
        samples, surface_id=CALENDAR_INVERSE_SURFACE_ID, cases=CALENDAR_INVERSE_CASES,
        input_field="input_jd", tolerance=CALENDAR_INVERSE_TOLERANCE_SECONDS,
    )


def sidereal_residual_measurement(samples: Any) -> dict[str, Any]:
    """Validate the full reviewed sidereal case matrix and summarize its residual."""
    return _sidereal_measurement(
        samples, ("mode", "tt_source", "corrections"), SIDEREAL_CASES,
        SIDEREAL_MEASUREMENT_SCHEMA, SIDEREAL_SURFACE_ID,
    )


def sidereal_value_residual_measurement(samples: Any) -> dict[str, Any]:
    """Validate the measured scalar sidereal cases under both dispatch backends."""
    return _sidereal_measurement(
        samples, ("tt_source", "nutation", "backend"), SIDEREAL_VALUE_CASES,
        SIDEREAL_VALUE_MEASUREMENT_SCHEMA, SIDEREAL_VALUE_SURFACE_ID,
    )


def _sidereal_measurement(samples, case_fields, cases, schema_version, surface_id) -> dict[str, Any]:
    numeric_fields = ("jd_ut1", "jd_tt", "longitude_deg_east", "residual_arcsec")
    keys = {*case_fields, *numeric_fields, "pyerfa_version"}
    expected = {(*case, jd) for case in cases for jd in SIDEREAL_JD_UT1}
    if not isinstance(samples, list) or len(samples) != len(expected):
        raise ReceiptReplayError("sidereal residual requires every reviewed case and epoch")
    observed = set()
    for sample in samples:
        if not isinstance(sample, dict) or sample.keys() != keys:
            raise ReceiptReplayError("invalid sidereal residual sample fields")
        if any(not isinstance(sample[field], str) for field in case_fields):
            raise ReceiptReplayError("invalid sidereal residual case labels")
        for field in numeric_fields:
            value = sample[field]
            if type(value) not in (int, float) or not -math.inf < value < math.inf:
                raise ReceiptReplayError(f"invalid sidereal residual sample {field}")
        seen = (*(sample[field] for field in case_fields), sample["jd_ut1"])
        if seen not in expected or seen in observed:
            raise ReceiptReplayError("sidereal residual has a duplicate or unexpected case")
        observed.add(seen)
        if sample["longitude_deg_east"] != SIDEREAL_LONGITUDES_DEG_EAST[sample["jd_ut1"]]:
            raise ReceiptReplayError("sidereal residual longitude differs from its reviewed case")
        if sample["tt_source"] == "explicit" and sample["jd_tt"] != sample["jd_ut1"] + SIDEREAL_EXPLICIT_TT_OFFSET_DAYS:
            raise ReceiptReplayError("sidereal residual TT differs from its explicit fixture")
        if abs(sample["residual_arcsec"]) >= SIDEREAL_TOLERANCE_ARCSEC:
            raise ReceiptReplayError("sidereal residual exceeds its strict tolerance")
        if not isinstance(sample["pyerfa_version"], str) or not sample["pyerfa_version"].strip():
            raise ReceiptReplayError("sidereal residual requires the PyERFA version")
    ordered = sorted(samples, key=lambda sample: (*(sample[field] for field in case_fields), sample["jd_ut1"]))
    if len({sample["pyerfa_version"] for sample in ordered}) != 1:
        raise ReceiptReplayError("sidereal residual samples used different PyERFA versions")
    return {
        "schema_version": schema_version,
        "surface_id": surface_id,
        "tolerance_arcsec": SIDEREAL_TOLERANCE_ARCSEC,
        "max_abs_residual_arcsec": max(abs(sample["residual_arcsec"]) for sample in ordered),
        "samples": ordered,
    }


def horizontal_value_residual_measurement(samples: Any) -> dict[str, Any]:
    """Validate the independently measured azimuth and altitude tuple."""
    return horizontal_residual_measurement(samples, surface_id=HORIZONTAL_VALUE_SURFACE_ID)


def horizontal_residual_measurement(
    samples: Any, *, surface_id: str = HORIZONTAL_SURFACE_ID,
) -> dict[str, Any]:
    """Check coverage, distinct azimuth states, and bounded horizontal residuals."""
    if not isinstance(samples, list) or len(samples) != len(HORIZONTAL_CASES):
        raise ReceiptReplayError("horizontal residual requires every reviewed case")
    keys = {"case", "altitude_residual_arcsec", "azimuth_residual_arcsec", "pyerfa_version"}
    measurements = {}
    for sample in samples:
        if not isinstance(sample, dict) or not keys <= sample.keys():
            raise ReceiptReplayError("invalid horizontal residual sample fields")
        case = sample["case"]
        if not isinstance(case, str) or case not in HORIZONTAL_CASES or case in measurements:
            raise ReceiptReplayError("horizontal residual has a duplicate or unexpected case")
        ra, dec, lst, latitude, singular_altitude = HORIZONTAL_CASES[case]
        azimuth = sample["azimuth_residual_arcsec"]
        if (azimuth is None) != (singular_altitude is not None):
            raise ReceiptReplayError("horizontal azimuth residual disagrees with the singularity policy")
        residuals = [sample["altitude_residual_arcsec"]]
        if azimuth is not None:
            residuals.append(azimuth)
        if any(type(value) not in (int, float) or not abs(value) < HORIZONTAL_TOLERANCE_ARCSEC for value in residuals):
            raise ReceiptReplayError("horizontal residual exceeds its strict tolerance")
        if not isinstance(sample["pyerfa_version"], str) or not sample["pyerfa_version"].strip():
            raise ReceiptReplayError("horizontal residual requires the PyERFA version")
        measurements[case] = {
            **{key: sample[key] for key in keys},
            "ra_deg": ra, "dec_deg": dec, "lst_deg": lst, "latitude_deg": latitude,
            "azimuth_defined": singular_altitude is None, "analytic_altitude_deg": singular_altitude,
        }
    ordered = [measurements[case] for case in HORIZONTAL_CASES]
    if len({sample["pyerfa_version"] for sample in ordered}) != 1:
        raise ReceiptReplayError("horizontal residual samples used different PyERFA versions")
    return {
        "schema_version": HORIZONTAL_MEASUREMENT_SCHEMA,
        "surface_id": surface_id,
        "tolerance_arcsec": HORIZONTAL_TOLERANCE_ARCSEC,
        "max_abs_altitude_arcsec": max(abs(sample["altitude_residual_arcsec"]) for sample in ordered),
        "max_abs_azimuth_arcsec": max(abs(sample["azimuth_residual_arcsec"]) for sample in ordered if sample["azimuth_defined"]),
        "samples": ordered,
    }


def _read_measurement_samples(report: Path, property_name: str) -> list[dict[str, Any]]:
    try:
        root = ElementTree.parse(report).getroot()
        samples = [
            json.loads(prop.get("value", ""))
            for case in root.iter("testcase")
            if not any(case.find(tag) is not None for tag in ("failure", "error", "skipped"))
            for prop in case.findall("properties/property")
            if prop.get("name") == property_name
        ]
    except (OSError, ElementTree.ParseError, ValueError) as exc:
        raise ReceiptReplayError(f"cannot read {property_name} measurements from pytest report") from exc
    return samples


def _paired_frame_measurement(
    samples: Any, *, schema: str, surfaces: tuple[str, str], cases: Mapping[str, dict[str, Any]],
    fields: tuple[str, ...], nullable: frozenset[str] = frozenset(),
) -> dict[str, Any]:
    if not isinstance(samples, list) or len(samples) != len(cases):
        raise ReceiptReplayError(f"{schema} requires every reviewed case")
    required = {"case", "pyerfa_version", *fields}
    measured = {}
    for sample in samples:
        if not isinstance(sample, dict) or not required <= sample.keys():
            raise ReceiptReplayError(f"{schema} has an incomplete measurement")
        case = sample["case"]
        if not isinstance(case, str) or case not in cases or case in measured:
            raise ReceiptReplayError(f"{schema} has a duplicate or unexpected case")
        fixture = cases[case]
        tolerance = fixture.get("tolerance_arcsec", FRAME_TOLERANCE_ARCSEC)
        for field in fields:
            value = sample[field]
            if field in nullable and not fixture["right_ascension_defined"]:
                if value is not None:
                    raise ReceiptReplayError(f"{schema} recorded a numeric residual for undefined right ascension")
            elif type(value) not in (int, float) or not abs(value) < tolerance:
                raise ReceiptReplayError(f"{schema} {case} {field} violates its residual limit")
        if not isinstance(sample["pyerfa_version"], str) or not sample["pyerfa_version"].strip():
            raise ReceiptReplayError(f"{schema} requires the PyERFA version")
        measured[case] = {**{key: sample[key] for key in required}, **fixture}
    ordered = [measured[case] for case in cases]
    if len({sample["pyerfa_version"] for sample in ordered}) != 1:
        raise ReceiptReplayError(f"{schema} samples used different PyERFA versions")
    return {
        "schema_version": schema,
        "surface_ids": list(surfaces),
        "max_abs_residuals_arcsec": {
            field: max(abs(sample[field]) for sample in ordered if sample[field] is not None)
            for field in fields
        },
        "tolerance_arcsec": FRAME_TOLERANCE_ARCSEC,
        "samples": ordered,
    }


def obliquity_residual_measurement(samples: Any) -> dict[str, Any]:
    """Validate component and scalar true-obliquity samples."""
    return _paired_frame_measurement(
        samples, schema=OBLIQUITY_MEASUREMENT_SCHEMA, cases=OBLIQUITY_CASES,
        surfaces=(OBLIQUITY_VALUE_SURFACE_ID, OBLIQUITY_TRUTH_SURFACE_ID), fields=OBLIQUITY_RESIDUAL_FIELDS,
    )


def ecliptic_residual_measurement(samples: Any) -> dict[str, Any]:
    """Validate direction and angle samples from both ecliptic conversion surfaces."""
    cases = {
        case: {
            "longitude_deg": lon, "latitude_deg": lat, "obliquity_deg": eps, "right_ascension_defined": defined,
            "tolerance_arcsec": ECLIPTIC_REGRESSION_TOLERANCE_ARCSEC if case in ECLIPTIC_REGRESSION_CASES else FRAME_TOLERANCE_ARCSEC,
        }
        for case, (lon, lat, eps, defined) in ECLIPTIC_CASES.items()
    }
    return _paired_frame_measurement(
        samples, schema=ECLIPTIC_MEASUREMENT_SCHEMA, cases=cases,
        surfaces=(ECLIPTIC_VALUE_SURFACE_ID, ECLIPTIC_TRUTH_SURFACE_ID), fields=ECLIPTIC_RESIDUAL_FIELDS,
        nullable=frozenset({"ra_arcsec", "tuple_ra_arcsec"}),
    )


def validate_receipt_binding(receipt_set: Mapping[str, Any], fingerprint: str) -> None:
    """Reject mixed bindings and retain an auditable legacy migration boundary."""
    if receipt_set.get("schema_version") != SCHEMA_VERSION:
        raise ReceiptReplayError("unsupported receipts schema; legacy receipts require explicit migration")
    if receipt_set.get("inventory_fingerprint_sha256") != fingerprint:
        raise ReceiptReplayError("receipt structural inventory drift; replay after reviewing API changes")
    row_fingerprint = fingerprint
    migration = receipt_set.get("binding_migration")
    if migration is not None:
        if not isinstance(migration, dict) or migration.get("schema_version") != "moira.lightbox-receipt-binding-migration/v1":
            raise ReceiptReplayError("unsupported receipt binding migration")
        header = migration.get("legacy_header", {})
        if not isinstance(header, dict) or header.get("schema_version") != "moira.lightbox-evidence-receipts/v1":
            raise ReceiptReplayError("invalid legacy receipt header")
        if migration.get("legacy_inventory_fingerprint_sha256") != header.get("inventory_fingerprint_sha256"):
            raise ReceiptReplayError("legacy inventory migration identities disagree")
        original = {**header, "receipts": receipt_set.get("receipts", [])}
        if _sha(original) != migration.get("legacy_receipt_set_sha256"):
            raise ReceiptReplayError("legacy receipt execution records changed after migration")
        for key, value in header.items():
            if key not in {"schema_version", "inventory_fingerprint_sha256"} and receipt_set.get(key) != value:
                raise ReceiptReplayError(f"legacy receipt header changed after migration: {key}")
        if receipt_set.get("artifact_status") != "local_unreleased_worktree":
            raise ReceiptReplayError("migrated legacy receipts cannot establish exact-source evidence")
        row_fingerprint = header.get("inventory_fingerprint_sha256")
    for row in receipt_set.get("receipts", []):
        if row.get("inventory_fingerprint_sha256") != row_fingerprint:
            raise ReceiptReplayError("individual receipt inventory binding differs from its set")
        if row.get("receipt_id") != _sha({key: value for key, value in row.items() if key != "receipt_id"}):
            raise ReceiptReplayError("individual receipt digest mismatch")


def migrate_legacy_binding(receipt_set: Mapping[str, Any], legacy_inventory: Mapping[str, Any]) -> dict[str, Any]:
    """Bind historical local results to reviewed API metadata without replaying them."""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    from scripts.generate_lightbox_calculation_inventory import _canonical_sha256, structural_payload

    contracts, inventory = load_contracts()
    if receipt_set.get("schema_version") != "moira.lightbox-evidence-receipts/v1":
        raise ReceiptReplayError("migration requires legacy v1 receipts")
    if legacy_inventory.get("schema_version") != "moira.lightbox-calculation-inventory/v1":
        raise ReceiptReplayError("migration requires the retained v1 inventory")
    old_fingerprint = legacy_inventory.get("surface_fingerprint_sha256")
    if old_fingerprint != _canonical_sha256({key: value for key, value in legacy_inventory.items() if key != "surface_fingerprint_sha256"}):
        raise ReceiptReplayError("legacy inventory digest mismatch")
    if receipt_set.get("inventory_fingerprint_sha256") != old_fingerprint:
        raise ReceiptReplayError("legacy inventory does not match retained receipts")
    if receipt_set.get("contracts_sha256") != _sha(contracts):
        raise ReceiptReplayError("legacy receipts were produced from different contracts")
    if structural_payload(legacy_inventory, legacy=True) != structural_payload(inventory, legacy=True):
        raise ReceiptReplayError("legacy and current public API ownership/classification differ; review and replay")
    if receipt_set.get("artifact_status") != "local_unreleased_worktree" or any(
        row.get("artifact_status") != "local_unreleased_worktree" for row in receipt_set.get("receipts", [])
    ):
        raise ReceiptReplayError("exact-source legacy receipts require a fresh replay under v2")
    updated = dict(receipt_set)
    updated["schema_version"] = SCHEMA_VERSION
    updated["inventory_fingerprint_sha256"] = inventory["structural_fingerprint_sha256"]
    updated["binding_migration"] = {
        "schema_version": "moira.lightbox-receipt-binding-migration/v1",
        "legacy_inventory_fingerprint_sha256": old_fingerprint,
        "legacy_receipt_set_sha256": _sha(receipt_set),
        "legacy_header": {key: value for key, value in receipt_set.items() if key != "receipts"},
        "boundary": "Reviewed current structural binding only. Legacy execution did not record Python declarations or REST schema shapes. Original receipts remain unchanged; this is not a replay or exact-source evidence.",
    }
    validate_receipt_binding(updated, str(inventory["structural_fingerprint_sha256"]))
    return updated


def reclassify_existing(receipt_set: Mapping[str, Any]) -> dict[str, Any]:
    _, inventory = load_contracts()
    validate_receipt_binding(receipt_set, str(inventory["structural_fingerprint_sha256"]))
    if "binding_migration" in receipt_set:
        return dict(receipt_set)  # The retained legacy records are immutable.
    updated = dict(receipt_set)
    receipts: list[dict[str, Any]] = []
    for raw in receipt_set.get("receipts", []):
        receipt = dict(raw)
        passed = _passed_count("\n".join(map(str, receipt.get("output_tail", []))))
        receipt["passed_tests"] = passed
        receipt["status"] = (
            "passed"
            if receipt.get("exit_code") == 0
            and passed >= int(receipt.get("minimum_tests", 1))
            and not receipt.get("measurement_error")
            else "failed"
        )
        receipt.pop("receipt_id", None)
        receipt = {"receipt_id": _sha(receipt), **receipt}
        receipts.append(receipt)
    updated["receipts"] = receipts
    updated["summary"] = {
        "contracts_run": len(receipts),
        "passed": sum(row["status"] == "passed" for row in receipts),
        "failed": sum(row["status"] == "failed" for row in receipts),
        "tests_passed": sum(int(row["passed_tests"]) for row in receipts),
    }
    return updated


def replay_contract(
    contract: Mapping[str, Any],
    *,
    inventory: Mapping[str, Any],
    source_revision: str,
    working_tree_clean: bool,
) -> dict[str, Any]:
    command = [
        sys.executable,
        "-m",
        "pytest",
        *map(str, contract["pytest_targets"]),
        "-q",
    ]
    environment = os.environ.copy()
    environment.update(
        {
            "MOIRA_TEST_MODE": "1",
            "MOIRA_STRICT_KNOWN_ISSUES": "1",
            "MOIRA_NO_DOWNLOAD": "1",
        }
    )
    measurement_contracts = {
        SIDEREAL_CLAIM_ID: (
            ("sidereal_residual", SIDEREAL_SAMPLE_PROPERTY, sidereal_residual_measurement),
            ("sidereal_value_residual", SIDEREAL_VALUE_SAMPLE_PROPERTY, sidereal_value_residual_measurement),
            ("calendar_forward_residual", CALENDAR_FORWARD_SAMPLE_PROPERTY, calendar_forward_residual_measurement),
            ("calendar_inverse_residual", CALENDAR_INVERSE_SAMPLE_PROPERTY, calendar_inverse_residual_measurement),
            *((f"{surface}_residual", f"lightbox_{surface}", partial(time_scale_residual_measurement, surface=surface))
              for surface in TIME_SCALE_CASES),
        ),
        HORIZONTAL_CLAIM_ID: (
            ("horizontal_residual", HORIZONTAL_SAMPLE_PROPERTY, horizontal_residual_measurement),
            ("horizontal_value_residual", HORIZONTAL_VALUE_SAMPLE_PROPERTY, horizontal_value_residual_measurement),
            ("obliquity_residual", OBLIQUITY_SAMPLE_PROPERTY, obliquity_residual_measurement),
            ("ecliptic_residual", ECLIPTIC_SAMPLE_PROPERTY, ecliptic_residual_measurement),
        ),
    }
    measurement_contracts[STATION_CLAIM_ID] = tuple(
        (f"{surface}_residual", f"lightbox_{surface}", partial(station_residual_measurement, surface=surface))
        for surface in STATION_SURFACES
    )
    for surface, (_, claim_id) in HORIZON_EVENT_SURFACES.items():
        measurement_contracts[claim_id] = (
            (f"horizon_{surface}_residual", f"lightbox_horizon_{surface}", partial(horizon_event_measurement, surface=surface)),
        )
    measurement_contracts[PHENOMENA_CLAIM_ID] = tuple(
        (f"{surface}_residual", f"lightbox_{surface}", partial(phenomena_residual_measurement, surface=surface))
        for surface in PHENOMENA_MODES
    )
    measurement_contracts[CHART_WHEEL_CLAIM_ID] = (
        ("chart_wheel_packet_residual", "lightbox_chart_wheel_packet", chart_wheel_measurement),
    )
    for surfaces, summarize in (
        (CHART_BATCH_SURFACES, chart_batch_residual_measurement),
        (HOUSE_NODE_SURFACES, house_node_residual_measurement),
        (POSITION_SURFACES, position_residual_measurement),
        (SIDEREAL_SELECTION_SURFACES, sidereal_selection_measurement),
    ):
        for surface, (_, claim_id) in surfaces.items():
            measurement_contracts[claim_id] = (
                *measurement_contracts.get(claim_id, ()),
                (f"{surface}_residual", f"lightbox_{surface}", partial(summarize, surface=surface)),
            )
    measured_contract = measurement_contracts.get(contract["claim_id"], ())
    started = datetime.now(timezone.utc)
    measurements = {}
    measurement_error = None
    with ExitStack() as stack:
        report = None
        report_args: list[str] = []
        if measured_contract:
            report = Path(stack.enter_context(TemporaryDirectory())) / "pytest.xml"
            report_args = [f"--junitxml={report}", "-o", "junit_family=xunit1"]
        process = subprocess.run(
            [*command, *report_args],
            cwd=REPO_ROOT,
            env=environment,
            check=False,
            capture_output=True,
            text=True,
        )
        if report is not None and process.returncode == 0:
            try:
                measurements = {
                    field: summarize(_read_measurement_samples(report, property_name))
                    for field, property_name, summarize in measured_contract
                }
            except ReceiptReplayError as exc:
                measurement_error = str(exc)
    completed = datetime.now(timezone.utc)
    combined = process.stdout + ("\n" + process.stderr if process.stderr else "")
    passed = _passed_count(combined)
    minimum = int(contract["minimum_tests"])
    status = "passed" if process.returncode == 0 and passed >= minimum and not measurement_error else "failed"
    receipt_core = {
        "claim_id": contract["claim_id"],
        "surface_ids": list(contract["surface_ids"]),
        "evidence_classes": list(contract["evidence_classes"]),
        "claim_scope": contract["claim_scope"],
        "exclusions": list(contract["exclusions"]),
        "contract_sha256": _sha(contract),
        "engine_version": inventory["engine_version"],
        "inventory_fingerprint_sha256": inventory["structural_fingerprint_sha256"],
        "source_revision": source_revision,
        "working_tree_clean": working_tree_clean,
        "artifact_status": "exact_source_revision"
        if working_tree_clean
        else "local_unreleased_worktree",
        "executed_at_utc": completed.isoformat().replace("+00:00", "Z"),
        "duration_seconds": round((completed - started).total_seconds(), 3),
        "python_version": platform.python_version(),
        "network_policy": "MOIRA_NO_DOWNLOAD=1; harness default deny",
        "command": [
            "python",
            "-m",
            "pytest",
            *map(str, contract["pytest_targets"]),
            "-q",
        ],
        "exit_code": process.returncode,
        "passed_tests": passed,
        "minimum_tests": minimum,
        "status": status,
        "output_sha256": hashlib.sha256(combined.encode("utf-8")).hexdigest(),
        "output_tail": combined.splitlines()[-80:],
    }
    receipt_core.update(measurements)
    if measured_contract:
        receipt_core["command"].extend(["--junitxml=<temporary>/pytest.xml", "-o", "junit_family=xunit1"])
    if measurement_error is not None:
        receipt_core["measurement_error"] = measurement_error
    return {"receipt_id": _sha(receipt_core), **receipt_core}


def build_receipt_set(
    selected_claim_ids: set[str] | None = None,
    *,
    require_exact_source: bool = False,
) -> dict[str, Any]:
    contracts, inventory = load_contracts()
    source_revision, source_clean_at_start = _source_snapshot()
    if require_exact_source and not source_clean_at_start:
        raise ReceiptReplayError(
            "exact-source replay requires a clean worktree before execution"
        )
    available = {contract["claim_id"]: contract for contract in contracts["contracts"]}
    selected = set(available) if selected_claim_ids is None else selected_claim_ids
    unknown = selected - set(available)
    if unknown:
        raise ReceiptReplayError(f"unknown claim IDs: {sorted(unknown)}")
    receipts = [
        replay_contract(
            available[claim_id],
            inventory=inventory,
            source_revision=source_revision,
            working_tree_clean=source_clean_at_start,
        )
        for claim_id in sorted(selected)
    ]
    final_revision, source_clean_at_end = _source_snapshot()
    exact_source = (
        source_clean_at_start
        and source_clean_at_end
        and final_revision == source_revision
    )
    if require_exact_source and not exact_source:
        reasons: list[str] = []
        if final_revision != source_revision:
            reasons.append("HEAD changed during replay")
        if not source_clean_at_end:
            reasons.append("the worktree changed during replay")
        if not reasons:
            reasons.append("the source snapshot was not stable")
        raise ReceiptReplayError(
            "exact-source replay lost its source boundary: " + "; ".join(reasons)
        )
    artifact_status = (
        "exact_source_revision" if exact_source else "local_unreleased_worktree"
    )
    rebound_receipts: list[dict[str, Any]] = []
    for receipt in receipts:
        receipt_core = dict(receipt)
        receipt_core.pop("receipt_id", None)
        receipt_core["working_tree_clean"] = exact_source
        receipt_core["artifact_status"] = artifact_status
        rebound_receipts.append({"receipt_id": _sha(receipt_core), **receipt_core})
    receipts = rebound_receipts
    return {
        "schema_version": SCHEMA_VERSION,
        "contracts_path": CONTRACTS_PATH.relative_to(REPO_ROOT).as_posix(),
        "contracts_sha256": _sha(contracts),
        "engine_version": inventory["engine_version"],
        "inventory_fingerprint_sha256": inventory["structural_fingerprint_sha256"],
        "source_revision": source_revision,
        "working_tree_clean": exact_source,
        "artifact_status": artifact_status,
        "summary": {
            "contracts_run": len(receipts),
            "passed": sum(row["status"] == "passed" for row in receipts),
            "failed": sum(row["status"] == "failed" for row in receipts),
            "tests_passed": sum(int(row["passed_tests"]) for row in receipts),
        },
        "receipts": receipts,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--claim", action="append", default=[])
    parser.add_argument("--output", type=Path, default=DEFAULT_RECEIPT_PATH)
    parser.add_argument(
        "--migrate-legacy-inventory", type=Path,
        help="explicitly migrate retained v1 local receipts using their matching v1 inventory; never runs tests",
    )
    parser.add_argument(
        "--reclassify-existing",
        action="store_true",
        help="re-evaluate a saved receipt set without rerunning its retained pytest output",
    )
    parser.add_argument(
        "--require-exact-source",
        action="store_true",
        help=(
            "refuse to write receipts unless HEAD and the clean worktree remain "
            "unchanged for the entire replay"
        ),
    )
    args = parser.parse_args()
    try:
        if args.migrate_legacy_inventory and (args.reclassify_existing or args.require_exact_source or args.claim):
            raise ReceiptReplayError("legacy migration cannot be combined with replay or reclassification options")
        if args.reclassify_existing and args.require_exact_source:
            raise ReceiptReplayError(
                "--require-exact-source cannot be combined with --reclassify-existing"
            )
        output = args.output.resolve()
        receipt_set = (
            migrate_legacy_binding(_load(output), _load(args.migrate_legacy_inventory))
            if args.migrate_legacy_inventory
            else reclassify_existing(_load(output))
            if args.reclassify_existing
            else build_receipt_set(
                set(args.claim) or None,
                require_exact_source=args.require_exact_source,
            )
        )
        output.parent.mkdir(parents=True, exist_ok=True)
        temporary = output.with_suffix(output.suffix + ".tmp")
        temporary.write_text(
            json.dumps(receipt_set, indent=2, ensure_ascii=False, sort_keys=True)
            + "\n",
            encoding="utf-8",
            newline="\n",
        )
        temporary.replace(output)
        summary = receipt_set["summary"]
        action = "Migrated" if args.migrate_legacy_inventory else "Reclassified" if args.reclassify_existing else "Replayed"
        print(
            f"{action} {summary['contracts_run']} Light Box contract(s): "
            f"{summary['passed']} passed, {summary['failed']} failed."
        )
        return 0 if summary["failed"] == 0 else 1
    except (OSError, ReceiptReplayError, subprocess.SubprocessError) as exc:
        print(f"Light Box receipt replay failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

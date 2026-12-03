"""Independent Sidereal reference operands and reducers for the Light Box routes.

The named epoch coefficients freeze the configured conventions, which are
corroborated separately by the Astro.com swetest corpus. The historical
operands and frame models come from AYANAMSA_DOCTRINE_STANDARD.md and
its original-text research. Existing dedicated ERFA oracles supply the star
and Galactic geometry. The selected catalog/DE441 operands are shared.
"""

from dataclasses import dataclass
from functools import cache
import math

import erfa

from moira.galactic_ayanamsa import GalacticAyanamsa
from moira.sidereal import (
    GrahalaghavaAyanamsa,
    PolarStarAyanamsa,
    SuryaSiddhantaLibrationAyanamsa,
    SuryadevaTrepidationAyanamsa,
    UserDefinedAyanamsa,
)
from tests.integration.test_galactic_ayanamsa_erfa import CASES as GALACTIC_PRESETS
from tests.integration.test_galactic_ayanamsa_erfa import _reference_anchor
from tests.integration.test_stars_apparent_erfa import _erfa_apparent, _record
from tests.integration.test_stars_erfa_reference import _erfa_fixed_star_position, _registry_by_name


J2000 = 2451545.0
EPOCHS = (("j2000", 2451544.5, 1999), ("modern", 2461041.25, 2025))
NAMED_POLYNOMIALS = {
    "Lahiri": 23.857092317461543,
    "Fagan-Bradley": 24.740299956350434,
    "Krishnamurti": 23.76024001190599,
    "Raman": 22.410791011905985,
    "Yukteshwar": 22.478803011905985,
    "Djwhal Khul": 28.359678595239323,
    "De Luce": 27.815752761905987,
}
# Modern anchor star/target and the documented mean/fallback J2000 basis.
MODERN_ANCHORS = {
    "True Chitrapaksha": ("True Chitrapaksha (apparent)", "Spica", 180.0, 23.83996870635043, -0.0030344397134131097),
    "Aldebaran (15 Tau)": ("Aldebaran (15 Tau, apparent)", "Aldebaran", 45.0, 24.7589238730171, 0.0),
    "True Revati": ("True Revati (apparent)", "Revati", 359 + 5 / 6, 20.0452116230171, 0.0048149641721038725),
    "True Pushya": ("True Pushya (apparent)", "Asellus Australis", 106.0, 22.727067234128207, 0.0015419877388162119),
    "True Mula": ("True Mula (apparent)", "Shaula", 240.0, 24.579939992, -0.000290),
}
# Siddhāntic dhruvaka readings from Sūrya Siddhānta viii and Grahalāghava xi.
POLAR_TARGETS = {
    "ashvini": ("Sheratan", 8.0, 8.0),
    "pushya": ("Asellus Australis", 106.0, 106.0),
    "chitra": ("Spica", 180.0, 183.0),
    "mula": ("Shaula", 241.0, 242.0),
    "revati": ("Revati", 359 + 5 / 6, 0.0),
}
LIMITS_ARCSEC = {
    "named": 0.001, "star_mean": 0.001,
    "star_astrometric": 0.01, "star_apparent": 0.02,
    "polar_astrometric": 0.01, "polar_apparent": 0.02,
    "galactic": 0.001, "graha": 0.001, "libration": 0.001,
    "trepidation": 0.001, "user": 0.001,
}


@dataclass(frozen=True)
class Selection:
    case: str
    family: str
    system: object
    request: dict
    operands: tuple


def selections():
    """Describe all 52 finite catalog selections and three custom anchors."""
    items = [
        Selection(f"named-{system.lower().replace(' ', '-')}", "named", system, {"ayanamsa_system": system}, (anchor, 0.0))
        for system, anchor in NAMED_POLYNOMIALS.items()
    ]
    for system, (apparent, star, target, anchor, drift) in MODERN_ANCHORS.items():
        label = system.lower().replace(" (", " ").replace(")", "").replace(" ", "-")
        for name, product in ((system, "astrometric"), (apparent, "apparent")):
            items.append(Selection(f"star-{label}-{product}", f"star_{product}", name,
                                   {"ayanamsa_system": name}, (star, target, anchor, drift)))
    for convention in ("current", "elapsed"):
        for stepping in ("annual", "continuous"):
            request = {"family": "grahalaghava", "year_convention": convention, "stepping": stepping}
            items.append(Selection(f"graha-{convention}-{stepping}", "graha",
                                   GrahalaghavaAyanamsa(convention, stepping),
                                   {"ayanamsa_doctrine": request}, (convention, stepping)))
    for source_index, source in enumerate(("surya_siddhanta", "grahalaghava")):
        for nakshatra, (star, *targets) in POLAR_TARGETS.items():
            for product in ("astrometric", "apparent"):
                request = {"family": "polar_star", "source": source, "nakshatra": nakshatra, "star_product": product}
                items.append(Selection(f"polar-{source}-{nakshatra}-{product}", f"polar_{product}",
                                       PolarStarAyanamsa(source, nakshatra, product), {"ayanamsa_doctrine": request},
                                       (star, targets[source_index])))
    for cycles in (600, 30):
        items.append(Selection(f"libration-{cycles}", "libration", SuryaSiddhantaLibrationAyanamsa(cycles),
                               {"ayanamsa_doctrine": {"family": "surya_siddhanta_libration",
                                                     "cycles_per_mahayuga": cycles}}, (cycles,)))
    items.append(Selection("trepidation", "trepidation", SuryadevaTrepidationAyanamsa(),
                           {"ayanamsa_doctrine": {"family": "suryadeva_trepidation"}}, ()))
    for preset, projection, target, pole in GALACTIC_PRESETS:
        items.append(Selection(f"galactic-{preset}", "galactic", GalacticAyanamsa(preset),
                               {"ayanamsa_doctrine": {"family": "galactic_anchor", "preset": preset}},
                               (projection, target, pole)))
    for label, value, drift in (("standard", 24.0, 0.0), ("negative", -26.0, -0.25), ("wrap", 720.25, 0.25)):
        items.append(Selection(f"user-{label}", "user", UserDefinedAyanamsa(value, drift),
                               {"ayanamsa_doctrine": {"family": "user_defined", "reference_value_j2000": value,
                                                     "drift_per_century": drift}}, (value, drift)))
    return tuple(items)


SELECTIONS = selections()


def erfa_terms(jd_tt):
    tt = (J2000, jd_tt - J2000)
    pa = math.degrees(erfa.p06e(*tt)[12])
    dpsi, deps = map(math.degrees, erfa.nut06a(*tt))
    return pa, dpsi, deps, math.degrees(erfa.obl06(*tt))


@cache
def _catalog():
    return _registry_by_name()


@cache
def _star(reference, product, tt, reader):
    if product == "astrometric":
        return _erfa_fixed_star_position(_catalog()[reference], tt)
    # atciq gives the apparent GCRS direction. Independently rotate it to
    # the true ecliptic/equinox of date with PNM06A and true obliquity.
    vector = _erfa_apparent(_record(reference), tt, reader)
    parts = (J2000, tt - J2000)
    eps = erfa.obl06(*parts) + erfa.nut06a(*parts)[1]
    ecliptic = erfa.rx(eps, erfa.pnm06a(*parts))
    lon, lat = erfa.c2s(erfa.rxp(ecliptic, vector))
    return math.degrees(lon) % 360.0, math.degrees(lat)


def _graha_start(year, convention):
    number = year - (77 if convention == "current" else 78)
    value = (number - 444) / 60.0
    april = sum(erfa.cal2jd(year, 4, 25))
    mean_rate = 36000.76983 / 36525.0
    longitude = (280.46646 + mean_rate * (april - J2000)) % 360
    elapsed = (longitude - value) % 360.0
    return value, april - elapsed / mean_rate


def expected_ayanamsa(selection, jd_tt, graha_year, mode, reader):
    """Return a declared model's reference value and evidence class."""
    pa, dpsi, deps, eps = erfa_terms(jd_tt)
    nut = dpsi if mode == "true" else 0.0
    family = selection.family
    values = selection.operands
    if family in ("named", "user") or (family.startswith("star_") and mode == "mean"):
        anchor, drift = values[-2:]
        return anchor + pa + drift * (jd_tt - J2000) / 36525.0 + nut, (
            "star_mean" if family.startswith("star_") else family
        )
    if family.startswith("star_"):
        lon, _ = _star(values[0], family.removeprefix("star_"), jd_tt, reader)
        return (lon - values[1]) % 360.0, family
    if family.startswith("polar_"):
        lon, lat = _star(values[0], family.removeprefix("polar_"), jd_tt, reader)
        obliquity = math.radians(eps + (deps if mode == "true" else 0.0))
        ecliptic_lon = lon if mode == "true" else lon - dpsi
        equatorial = erfa.rxp(erfa.rx(-obliquity, erfa.ir()), erfa.s2c(*map(math.radians, (ecliptic_lon, lat))))
        ra, _ = erfa.c2s(equatorial)
        polar = math.degrees(math.atan2(math.sin(ra), math.cos(ra) * math.cos(obliquity)))
        return (polar - values[1]) % 360.0, family
    if family == "graha":
        convention, stepping = values
        value, start = _graha_start(graha_year, convention)
        _, end = _graha_start(graha_year + 1, convention)
        assert start <= jd_tt < end
        fraction = (jd_tt - start) / (end - start) if stepping == "continuous" else 0.0
        return value + fraction / 60.0 + nut, family
    if family == "galactic":
        projection, target, pole = values
        longitude, _ = _reference_anchor(jd_tt, mode, projection, pole)
        return longitude - target, family
    if family == "libration":
        phase = math.tau * ((jd_tt - 588465.5) * values[0] / 1_577_917_828 % 1)
        return -0.3 * math.degrees(math.asin(math.sin(phase))) + nut, family
    assert family == "trepidation"
    years = (jd_tt - 588465.5) / (1_577_917_500 / 4_320_000)
    phase = math.tau * ((years - 3600.0) / 5808.0 % 1)
    return 48.0 / math.pi * math.asin(math.sin(phase)) + nut, family

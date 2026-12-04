"""Freeze the offline asteroid station comparison using the installed kernels.

Run from the repository root with CSPICE, ERFA, and SciPy installed for
validation. Supply a DE441 SPK excerpt readable by CSPICE over the case
window. The exact-source tests consume the frozen output using the normal
Moira runtime and its own SPK reader.
"""

from argparse import ArgumentParser
import hashlib
import json
from math import atan2, degrees, remainder
from pathlib import Path

import erfa
import numpy as np
from scipy import __version__ as scipy_version
from scipy.optimize import brentq
import spiceypy as spice

from moira import Moira
from moira.asteroids import ASTEROID_NAIF
from moira.julian import tt_to_tdb


SECONDS_PER_DAY = 86400.0
J2000 = 2451545.0
START, END = 2460310.5, 2460676.5
TARGETS = ("Ceres", "Vesta", "Pallas", "Chiron", "Eros", "Sedna")
AU_KM = 149597870.7
C_KM_PER_SEC = 299792.458
DEFLECTORS = ((10, 1.0), (5, 0.0009547919), (6, 0.0002858857))


def tdb_seconds(tt):
    offset = tt - J2000
    return offset * SECONDS_PER_DAY + erfa.dtdb(J2000, offset, 0.0, 0.0, 0.0, 0.0)


def longitude(tt, target, obliquity=None):
    epoch_seconds = tdb_seconds(tt)
    position, _ = spice.spkpos(str(target), epoch_seconds, "J2000", "CN", "399")
    distance = np.linalg.norm(position)
    direction = position / distance
    for deflector, mass in DEFLECTORS:
        geocentric, _ = spice.spkpos(str(deflector), epoch_seconds, "J2000", "NONE", "399")
        observer_distance = np.linalg.norm(geocentric)
        to_target = direction * distance - geocentric
        direction = erfa.ld(mass, direction, to_target / np.linalg.norm(to_target),
                            -geocentric / observer_distance, observer_distance / AU_KM, 1e-8)
        if deflector == 10:
            sun_distance_au = observer_distance / AU_KM
    earth, _ = spice.spkez(399, epoch_seconds, "J2000", "NONE", 0)
    beta = earth[3:] / C_KM_PER_SEC
    position = erfa.ab(direction, beta, sun_distance_au, np.sqrt(1.0 - beta @ beta))
    epoch = (J2000, tt - J2000)
    if obliquity is None:
        obliquity = erfa.obl06(*epoch) + erfa.nut06a(*epoch)[1]
    x, y, _ = erfa.rx(obliquity, erfa.pnm06a(*epoch)) @ position
    return degrees(atan2(y, x)) % 360


def rate(tt, target):
    epoch = (J2000, tt - J2000)
    obliquity = erfa.obl06(*epoch) + erfa.nut06a(*epoch)[1]
    return remainder(longitude(tt + 0.5, target, obliquity) - longitude(tt - 0.5, target, obliquity), 360)


def solve(target):
    epochs = [float(tt) for tt in np.arange(START, END + 1)]
    rates = [rate(tt, target) for tt in epochs]
    return [(brentq(rate, a, b, args=(target,), xtol=1e-9), "direct" if y > 0 else "retrograde")
            for a, b, x, y in zip(epochs[:-1], epochs[1:], rates[:-1], rates[1:]) if x * y < 0]


def asteroid_reference(reader, body, planetary_excerpt):
    target = ASTEROID_NAIF[body]
    midpoint = tt_to_tdb((START + END) / 2)
    routed = reader.position_and_velocity_tdb_with_receipt(0, target, midpoint)
    leg, = (leg for leg in routed.legs if leg.target == target)
    source = leg.source
    if not source.manifest_sha256 or not source.catalog_version:
        raise ValueError(f"{body} requires an installed catalog release")
    if not (leg.coverage_start_tdb < START - 1.0 and leg.coverage_end_tdb > END + 1.0):
        raise ValueError(f"One SPK segment must cover the sampled window and rate offsets for {body}")

    # CSPICE opens only this shard, so it cannot choose a different target SPK.
    spice.kclear()
    spice.furnsh(str(planetary_excerpt))
    spice.furnsh(str(reader._readers[leg.pool_index]._path))
    stations = solve(target)
    epochs = (
        [tt + offset for tt, _ in stations for offset in (-1.0, 1.0)]
        if stations else [START + (END - START) * fraction for fraction in (0.25, 0.75)]
    )
    return {
        "source": {
            "target_naif": target,
            "label": source.label,
            "catalog_id": source.catalog_id,
            "catalog_version": source.catalog_version,
            "manifest_sha256": source.manifest_sha256,
            "sha256": source.sha256,
            "spk_type": leg.data_type,
        },
        "station_cases": [
            {"tt": tt, "longitude_deg": longitude(tt, target), "direction": 1 if direction == "direct" else -1}
            for tt, direction in stations
        ],
        "state_cases": [{"tt": tt, "speed_deg_per_day": rate(tt, target)} for tt in epochs],
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("planetary_excerpt", type=Path, help="CSPICE-readable DE441 excerpt for 2024")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with args.planetary_excerpt.open("rb") as excerpt:
        excerpt_sha256 = hashlib.file_digest(excerpt, "sha256").hexdigest()
    engine = Moira()
    reader = engine._reader_obj
    try:
        result = {
            "method": {
                "planetary_product": "DE441",
                "reference_excerpt_sha256": excerpt_sha256,
                "spiceypy_version": spice.__version__,
                "cspice_version": spice.tkvrsn("TOOLKIT"),
                "pyerfa_version": erfa.__version__,
                "scipy_version": scipy_version,
                "observer_naif": 399,
                "coordinates": "Apparent geocentric true ecliptic and equinox of date",
                "light_time": "CSPICE CN",
                "light_deflection": "ERFA ld, finite-distance Sun, Jupiter barycenter, Saturn barycenter",
                "aberration": "ERFA ab",
                "rate_half_span_tt_days": 0.5,
                "scan_step_tt_days": 1.0,
                "refinement": "SciPy Brent sign-change root",
            },
            "start_tt": START,
            "end_tt": END,
            "bodies": {body: asteroid_reference(reader, body, args.planetary_excerpt) for body in TARGETS},
        }
    finally:
        spice.kclear()
        if reader is not None:
            reader.close()
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
